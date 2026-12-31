import { useState } from 'react';
import { Loader2 } from 'lucide-react';
import {
  deleteDocument,
  fetchDocumentChunks,
  seedSampleDocuments,
  updateDocumentStatus,
  uploadDocument,
} from '../api';
import { LEGAL_DOMAINS, STATUS_BADGE_MAP } from '../constants/legalCatalog';
import { ChunkItem, DocumentInfo, TrangThaiHieuLuc } from '../types';
import { PageHeader } from './PageHeader';

interface DocumentsViewProps {
  documents: DocumentInfo[];
  onRefresh: () => Promise<void>;
  onGoToLibrary: () => void;
}

export function DocumentsView({
  documents,
  onRefresh,
  onGoToLibrary,
}: DocumentsViewProps) {
  const [showUpload, setShowUpload] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [soHieu, setSoHieu] = useState('');
  const [tenVanBan, setTenVanBan] = useState('');
  const [loaiVanBan, setLoaiVanBan] = useState('Nghị định');
  const [linhVuc, setLinhVuc] = useState('giao_thong');
  const [trangThai, setTrangThai] = useState<TrangThaiHieuLuc>('con_hieu_luc');
  const [sourceUrl, setSourceUrl] = useState('https://vbpl.vn');

  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const [previewDoc, setPreviewDoc] = useState<DocumentInfo | null>(null);
  const [chunkStrategy, setChunkStrategy] = useState<'structure' | 'fixed'>('structure');
  const [chunks, setChunks] = useState<ChunkItem[]>([]);
  const [loadingChunks, setLoadingChunks] = useState(false);

  async function handleSeedSample() {
    setBusy(true);
    setNotice('');
    setError('');
    try {
      const seeded = await seedSampleDocuments();
      await onRefresh();
      setNotice(`Đã nạp thành công ${seeded.length} văn bản mẫu (168/2024 & 100/2019).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi nạp dữ liệu mẫu.');
    } finally {
      setBusy(false);
    }
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !soHieu.trim() || !tenVanBan.trim()) {
      setError('Vui lòng chọn file và nhập đầy đủ Số hiệu, Tên văn bản.');
      return;
    }
    setBusy(true);
    setNotice('');
    setError('');
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('so_hieu', soHieu.trim());
      formData.append('ten_van_ban', tenVanBan.trim());
      formData.append('loai_van_ban', loaiVanBan.trim());
      formData.append('linh_vuc', linhVuc.trim());
      formData.append('trang_thai', trangThai);
      formData.append('source_url', sourceUrl.trim() || 'https://vbpl.vn');

      const doc = await uploadDocument(formData);
      await onRefresh();
      setNotice(
        `Đã nạp ${doc.so_hieu} (${doc.structure_chunk_count} structure chunks, ${doc.fixed_chunk_count} fixed chunks).`
      );
      setFile(null);
      setSoHieu('');
      setTenVanBan('');
      setShowUpload(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi tải văn bản lên.');
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleStatus(doc: DocumentInfo) {
    const nextStatus: TrangThaiHieuLuc =
      doc.trang_thai === 'con_hieu_luc' ? 'het_hieu_luc' : 'con_hieu_luc';
    setBusy(true);
    setError('');
    try {
      await updateDocumentStatus(doc.doc_id, nextStatus, doc.van_ban_thay_the);
      await onRefresh();
      setNotice(`Đã cập nhật ${doc.so_hieu} sang trạng thái ${nextStatus}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi cập nhật trạng thái.');
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(doc: DocumentInfo) {
    if (!window.confirm(`Xóa văn bản ${doc.so_hieu}?`)) return;
    setBusy(true);
    setError('');
    try {
      await deleteDocument(doc.doc_id);
      await onRefresh();
      if (previewDoc?.doc_id === doc.doc_id) {
        setPreviewDoc(null);
        setChunks([]);
      }
      setNotice(`Đã xóa ${doc.so_hieu}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi xóa văn bản.');
    } finally {
      setBusy(false);
    }
  }

  async function loadChunks(doc: DocumentInfo, strategy: 'structure' | 'fixed') {
    setPreviewDoc(doc);
    setChunkStrategy(strategy);
    setLoadingChunks(true);
    try {
      const data = await fetchDocumentChunks(doc.doc_id, strategy);
      setChunks(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được danh sách đoạn cắt.');
    } finally {
      setLoadingChunks(false);
    }
  }

  return (
    <div className="flex flex-col">
      <PageHeader
        eyebrow="QUẢN TRỊ · CỤM GIAO THÔNG ĐƯỜNG BỘ"
        title="Quản trị tài liệu"
        description="Tải lên văn bản, kiểm tra các đoạn đã cắt và cập nhật trạng thái hiệu lực."
        action={
          <button
            type="button"
            onClick={onGoToLibrary}
            className="rounded-[4px] border border-[#4a5877] bg-[#2a3a5c] px-4 py-2 text-[12px] font-semibold text-white transition hover:border-[#d9a441]"
          >
            ← Kho văn bản
          </button>
        }
      />

      <div className="mx-auto w-full max-w-[1440px] px-6 py-6 lg:px-16">
        <div className="rounded-[12px] border border-[#e4e1d8] bg-white px-6 py-5">
          {/* Top bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e4e1d8] pb-4">
            <p className="text-[12px] font-semibold text-[#19191c]">
              Tải lên văn bản (DOCX hoặc PDF dạng chữ) và nhập link nguồn vbpl.vn
            </p>
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={handleSeedSample}
                disabled={busy}
                className="rounded-[4px] border border-[#cbcabf] bg-white px-3.5 py-2 text-[12px] font-semibold text-[#1c2c4e] transition hover:border-[#1c2c4e] disabled:opacity-60"
              >
                Nạp bộ dữ liệu mẫu
              </button>
              <button
                type="button"
                onClick={() => setShowUpload((v) => !v)}
                className="rounded-[4px] bg-[#1c2c4e] px-4 py-2 text-[13px] font-semibold text-white transition hover:bg-[#253a66]"
              >
                {showUpload ? 'Đóng biểu mẫu' : 'Tải văn bản lên'}
              </button>
            </div>
          </div>

          {notice && (
            <div className="mt-3 rounded-[6px] border border-[#b7dec5] bg-[#e3f3e8] px-3.5 py-2 text-[12px] text-[#1f6b45]">
              {notice}
            </div>
          )}
          {error && (
            <div className="mt-3 rounded-[6px] border border-[#e4c8c6] bg-[#fdf3f2] px-3.5 py-2 text-[12px] text-[#922e2b]">
              {error}
            </div>
          )}

          {/* Upload form */}
          {showUpload && (
            <form
              onSubmit={handleUpload}
              className="mt-4 grid gap-3 rounded-[8px] border border-[#dcded4] bg-[#f7f8f3] p-4 md:grid-cols-3"
            >
              <input
                type="file"
                accept=".docx,.pdf,.txt,.md"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px]"
              />
              <input
                type="text"
                placeholder="Số hiệu (vd: 168/2024/NĐ-CP)"
                value={soHieu}
                onChange={(e) => setSoHieu(e.target.value)}
                className="rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px]"
              />
              <input
                type="text"
                placeholder="Tên văn bản"
                value={tenVanBan}
                onChange={(e) => setTenVanBan(e.target.value)}
                className="rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px]"
              />
              <select
                value={linhVuc}
                onChange={(e) => setLinhVuc(e.target.value)}
                className="rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px]"
              >
                {LEGAL_DOMAINS.map((d) => (
                  <option key={d.key} value={d.key}>
                    {d.name}
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Loại văn bản (Nghị định, Luật...)"
                value={loaiVanBan}
                onChange={(e) => setLoaiVanBan(e.target.value)}
                className="rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px]"
              />
              <select
                value={trangThai}
                onChange={(e) => setTrangThai(e.target.value as TrangThaiHieuLuc)}
                className="rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px]"
              >
                <option value="con_hieu_luc">Còn hiệu lực</option>
                <option value="het_hieu_luc">Hết hiệu lực</option>
                <option value="sua_doi">Đã sửa đổi</option>
              </select>
              <input
                type="url"
                placeholder="Link nguồn vbpl.vn"
                value={sourceUrl}
                onChange={(e) => setSourceUrl(e.target.value)}
                className="rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px] md:col-span-2"
              />
              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center justify-center gap-2 rounded-[4px] bg-[#1c2c4e] px-4 py-2 text-[12px] font-semibold text-white hover:bg-[#253a66] disabled:opacity-60"
              >
                {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Xác nhận nạp & lập chỉ mục
              </button>
            </form>
          )}

          {/* Documents table */}
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-[12px]">
              <thead>
                <tr className="border-b border-[#e4e1d8] text-[10px] font-bold uppercase text-[#656e78]">
                  <th className="py-2.5 pr-4">SỐ HIỆU</th>
                  <th className="py-2.5 pr-4">TÊN VĂN BẢN</th>
                  <th className="py-2.5 pr-4">HIỆU LỰC</th>
                  <th className="py-2.5 text-right">THAO TÁC</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#e4e1d8]">
                {documents.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="py-8 text-center text-[12px] text-[#69727c]">
                      Kho dữ liệu đang trống. Nhấn <strong>Nạp bộ dữ liệu mẫu</strong> hoặc{' '}
                      <strong>Tải văn bản lên</strong> để bắt đầu.
                    </td>
                  </tr>
                ) : (
                  documents.map((doc) => {
                    const badge =
                      STATUS_BADGE_MAP[doc.trang_thai] || STATUS_BADGE_MAP.con_hieu_luc;
                    return (
                      <tr key={doc.doc_id} className="hover:bg-[#f7f8f3]/60">
                        <td className="whitespace-nowrap py-3 pr-4 text-[11px] font-bold text-[#1c2c4e]">
                          {doc.so_hieu}
                        </td>
                        <td className="py-3 pr-4 font-semibold text-[#19191c]">
                          {doc.ten_van_ban}
                        </td>
                        <td className="whitespace-nowrap py-3 pr-4">
                          <span
                            className={`inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.bg} ${badge.text}`}
                          >
                            {badge.dot} {badge.label}
                          </span>
                        </td>
                        <td className="whitespace-nowrap py-3 text-right text-[11px] text-[#a9761f]">
                          <button
                            type="button"
                            onClick={() => void loadChunks(doc, 'structure')}
                            className="hover:underline"
                          >
                            Xem đoạn cắt
                          </button>
                          <span className="mx-1.5 text-[#cbcabf]">·</span>
                          <button
                            type="button"
                            onClick={() => void handleToggleStatus(doc)}
                            className="hover:underline"
                          >
                            Đổi hiệu lực
                          </button>
                          <span className="mx-1.5 text-[#cbcabf]">·</span>
                          <button
                            type="button"
                            onClick={() => void handleDelete(doc)}
                            className="text-[#922e2b] hover:underline"
                          >
                            Xóa
                          </button>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Chunk preview section */}
          <div className="mt-7 border-t border-[#e4e1d8] pt-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-[10px] font-bold uppercase tracking-[0.09em] text-[#656e78]">
                {previewDoc
                  ? `XEM TRƯỚC ĐOẠN ĐÃ CẮT · ${previewDoc.so_hieu} (${chunks.length} đoạn)`
                  : 'XEM TRƯỚC ĐOẠN ĐÃ CẮT (MẪU)'}
              </p>
              {previewDoc && (
                <div className="flex gap-1.5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => void loadChunks(previewDoc, 'structure')}
                    className={`rounded-[4px] border px-2.5 py-1 font-semibold ${
                      chunkStrategy === 'structure'
                        ? 'border-[#1c2c4e] bg-[#1c2c4e] text-white'
                        : 'border-[#cbcabf] text-[#535d69]'
                    }`}
                  >
                    Structure-aware
                  </button>
                  <button
                    type="button"
                    onClick={() => void loadChunks(previewDoc, 'fixed')}
                    className={`rounded-[4px] border px-2.5 py-1 font-semibold ${
                      chunkStrategy === 'fixed'
                        ? 'border-[#1c2c4e] bg-[#1c2c4e] text-white'
                        : 'border-[#cbcabf] text-[#535d69]'
                    }`}
                  >
                    Fixed-size
                  </button>
                </div>
              )}
            </div>

            {loadingChunks ? (
              <p className="mt-3 text-[12px] text-[#69727c]">Đang tải các đoạn cắt...</p>
            ) : previewDoc && chunks.length > 0 ? (
              <div className="mt-3 max-h-[320px] space-y-2.5 overflow-y-auto pr-1">
                {chunks.slice(0, 10).map((c) => (
                  <div
                    key={c.chunk_id}
                    className="rounded-[6px] border border-[#e4e1d8] bg-[#f7f8f3] p-3 text-[11px]"
                  >
                    <p className="font-bold text-[#1c2c4e]">
                      [{c.so_hieu}
                      {c.chuong ? ` · ${c.chuong}` : ''}
                      {c.dieu ? ` · ${c.dieu}` : ''}
                      {c.khoan ? ` · ${c.khoan}` : ''}]
                    </p>
                    <p className="mt-1 whitespace-pre-wrap leading-5 text-[#19191c]">
                      {c.content}
                    </p>
                    <p className="mt-1.5 text-[#69727c]">
                      Metadata: strategy = {c.strategy} · trang_thai = {c.trang_thai} ·
                      is_table = {String(c.is_table)} · source_url = {c.source_url}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <div className="mt-3 space-y-1.5 text-[11px]">
                <p className="font-bold text-[#1c2c4e]">
                  [Nghị định 168/2024 · Chương II · Điều 7 · Khoản …]
                </p>
                <p className="text-[#69727c]">
                  Nội dung nguyên văn của khoản sẽ hiển thị tại đây sau khi parse.
                </p>
                <p className="text-[#69727c]">
                  Metadata: linh_vuc = giao_thong · trang_thai = con_hieu_luc · is_table =
                  false · source_url = vbpl.vn
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
