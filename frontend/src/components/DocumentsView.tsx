import { FormEvent, useState } from 'react';
import { Database, Eye, Loader2, Trash2, UploadCloud } from 'lucide-react';
import {
  deleteDocument,
  fetchDocumentChunks,
  seedSampleDocuments,
  updateDocumentStatus,
  uploadDocument,
} from '../api';
import { ChunkItem, DocumentInfo, TrangThaiHieuLuc } from '../types';

interface DocumentsViewProps {
  documents: DocumentInfo[];
  onRefresh: () => Promise<void>;
}

export function DocumentsView({ documents, onRefresh }: DocumentsViewProps) {
  const [seeding, setSeeding] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const [file, setFile] = useState<File | null>(null);
  const [soHieu, setSoHieu] = useState('');
  const [tenVanBan, setTenVanBan] = useState('');
  const [loaiVanBan, setLoaiVanBan] = useState('Nghị định');
  const [linhVuc, setLinhVuc] = useState('giao_thong');
  const [trangThai, setTrangThai] = useState<TrangThaiHieuLuc>('con_hieu_luc');
  const [sourceUrl, setSourceUrl] = useState('https://vbpl.vn');

  const [inspectDoc, setInspectDoc] = useState<DocumentInfo | null>(null);
  const [inspectStrategy, setInspectStrategy] = useState<'structure' | 'fixed'>('structure');
  const [chunks, setChunks] = useState<ChunkItem[]>([]);

  async function handleSeed() {
    setSeeding(true);
    setError('');
    setMessage('');
    try {
      const seeded = await seedSampleDocuments();
      await onRefresh();
      setMessage(`Đã nạp thành công ${seeded.length} văn bản mẫu (168/2024 còn hiệu lực & 100/2019 hết hiệu lực).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi nạp dữ liệu mẫu.');
    } finally {
      setSeeding(false);
    }
  }

  async function handleUpload(e: FormEvent) {
    e.preventDefault();
    if (!file || !soHieu.trim() || !tenVanBan.trim()) {
      setError('Vui lòng chọn file và nhập đầy đủ Số hiệu, Tên văn bản.');
      return;
    }
    setUploading(true);
    setError('');
    setMessage('');
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('so_hieu', soHieu.trim());
      fd.append('ten_van_ban', tenVanBan.trim());
      fd.append('loai_van_ban', loaiVanBan);
      fd.append('linh_vuc', linhVuc);
      fd.append('trang_thai', trangThai);
      fd.append('source_url', sourceUrl.trim() || 'https://vbpl.vn');
      const doc = await uploadDocument(fd);
      await onRefresh();
      setFile(null);
      setSoHieu('');
      setTenVanBan('');
      setMessage(`Đã nạp "${doc.so_hieu}" (${doc.structure_chunk_count} structure chunks / ${doc.fixed_chunk_count} fixed chunks).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi tải văn bản lên.');
    } finally {
      setUploading(false);
    }
  }

  async function handleToggleStatus(doc: DocumentInfo) {
    const next: TrangThaiHieuLuc =
      doc.trang_thai === 'con_hieu_luc' ? 'het_hieu_luc' : 'con_hieu_luc';
    try {
      await updateDocumentStatus(doc.doc_id, next);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi cập nhật trạng thái.');
    }
  }

  async function handleDelete(doc: DocumentInfo) {
    try {
      await deleteDocument(doc.doc_id);
      if (inspectDoc?.doc_id === doc.doc_id) {
        setInspectDoc(null);
        setChunks([]);
      }
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi xóa văn bản.');
    }
  }

  async function openInspect(doc: DocumentInfo, strategy: 'structure' | 'fixed') {
    setInspectDoc(doc);
    setInspectStrategy(strategy);
    const list = await fetchDocumentChunks(doc.doc_id, strategy);
    setChunks(list);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">
            Quản trị Kho văn bản Pháp luật & Trạng thái hiệu lực
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Hỗ trợ tải file <code>.docx</code>, <code>.pdf</code> (text-based), <code>.txt</code>,{' '}
            <code>.md</code> và tự động cắt song song cả 2 chiến lược <em>structure</em> / <em>fixed</em>.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleSeed()}
          disabled={seeding}
          className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
        >
          {seeding ? <Loader2 className="h-4 w-4 animate-spin" /> : <Database className="h-4 w-4" />}
          Nạp bộ dữ liệu mẫu
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          {message}
        </div>
      )}

      {/* Form upload */}
      <form
        onSubmit={(e) => void handleUpload(e)}
        className="grid grid-cols-1 gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-2 lg:grid-cols-3"
      >
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Số hiệu văn bản *</label>
          <input
            type="text"
            value={soHieu}
            onChange={(e) => setSoHieu(e.target.value)}
            placeholder="VD: 36/2024/QH15"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
          />
        </div>
        <div className="lg:col-span-2">
          <label className="mb-1 block text-xs font-medium text-slate-700">Tên văn bản *</label>
          <input
            type="text"
            value={tenVanBan}
            onChange={(e) => setTenVanBan(e.target.value)}
            placeholder="VD: Luật Trật tự, an toàn giao thông đường bộ 2024"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Loại văn bản</label>
          <select
            value={loaiVanBan}
            onChange={(e) => setLoaiVanBan(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="Luật">Luật / Bộ luật</option>
            <option value="Nghị định">Nghị định</option>
            <option value="Thông tư">Thông tư</option>
            <option value="Quyết định">Quyết định</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Trạng thái hiệu lực</label>
          <select
            value={trangThai}
            onChange={(e) => setTrangThai(e.target.value as TrangThaiHieuLuc)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="con_hieu_luc">Còn hiệu lực</option>
            <option value="het_hieu_luc">Hết hiệu lực</option>
            <option value="sua_doi">Đã sửa đổi / bổ sung</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Lĩnh vực</label>
          <input
            type="text"
            value={linhVuc}
            onChange={(e) => setLinhVuc(e.target.value)}
            placeholder="giao_thong / lao_dong"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div className="md:col-span-2">
          <label className="mb-1 block text-xs font-medium text-slate-700">Link nguồn chính thống</label>
          <input
            type="url"
            value={sourceUrl}
            onChange={(e) => setSourceUrl(e.target.value)}
            placeholder="https://vbpl.vn/..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Chọn file văn bản *</label>
          <input
            type="file"
            accept=".txt,.md,.docx,.pdf"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="w-full text-xs text-slate-600 file:mr-2 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-blue-700 hover:file:bg-blue-100"
          />
        </div>
        <div className="flex items-end md:col-span-2 lg:col-span-3">
          <button
            type="submit"
            disabled={uploading}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {uploading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <UploadCloud className="h-4 w-4" />
            )}
            Upload & Đánh chỉ mục (Hybrid + Naive)
          </button>
        </div>
      </form>

      {/* Bảng danh sách văn bản */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Số hiệu</th>
                <th className="px-4 py-3">Tên văn bản</th>
                <th className="px-4 py-3">Chunks (Struct / Fixed)</th>
                <th className="px-4 py-3">Trạng thái</th>
                <th className="px-4 py-3 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {documents.map((doc) => (
                <tr key={doc.doc_id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-semibold text-slate-900">{doc.so_hieu}</td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-800">{doc.ten_van_ban}</div>
                    <div className="text-xs text-slate-500">
                      {doc.loai_van_ban} · {doc.filename}
                      {doc.van_ban_thay_the ? ` · Thay thế bởi: ${doc.van_ban_thay_the}` : ''}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-700">
                    <span className="font-semibold text-blue-700">{doc.structure_chunk_count}</span>{' '}
                    / {doc.fixed_chunk_count}
                  </td>
                  <td className="px-4 py-3">
                    <button
                      type="button"
                      onClick={() => void handleToggleStatus(doc)}
                      title="Bấm để chuyển đổi Còn hiệu lực / Hết hiệu lực"
                      className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                        doc.trang_thai === 'con_hieu_luc'
                          ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200'
                          : 'bg-rose-100 text-rose-800 hover:bg-rose-200'
                      }`}
                    >
                      {doc.trang_thai === 'con_hieu_luc' ? 'Còn hiệu lực' : 'Hết hiệu lực'}
                    </button>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => void openInspect(doc, 'structure')}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Eye className="h-3.5 w-3.5" /> Xem chunks
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDelete(doc)}
                        className="inline-flex items-center rounded-lg border border-rose-200 px-2 py-1 text-xs text-rose-700 hover:bg-rose-50"
                        title="Xóa văn bản"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {documents.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-sm text-slate-400">
                    Chưa có văn bản nào. Nhấn &ldquo;Nạp bộ dữ liệu mẫu&rdquo; hoặc tải file lên.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Preview chunks */}
      {inspectDoc && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Xem trước Chunks — {inspectDoc.so_hieu}
              </h3>
              <p className="text-xs text-slate-500">Đang hiển thị {chunks.length} đoạn</p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => void openInspect(inspectDoc, 'structure')}
                className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                  inspectStrategy === 'structure'
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-700'
                }`}
              >
                Structure-aware
              </button>
              <button
                type="button"
                onClick={() => void openInspect(inspectDoc, 'fixed')}
                className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                  inspectStrategy === 'fixed'
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-700'
                }`}
              >
                Fixed-size (Naive)
              </button>
            </div>
          </div>
          <div className="mt-4 max-h-96 space-y-3 overflow-y-auto pr-1">
            {chunks.map((c) => (
              <div
                key={c.chunk_id}
                className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
              >
                <div className="mb-1 flex flex-wrap items-center gap-2 text-slate-600">
                  <span className="font-mono font-semibold">#{c.chunk_index}</span>
                  {c.dieu && <span className="rounded bg-blue-100 px-1.5 py-0.5 text-blue-800">{c.dieu}</span>}
                  {c.khoan && <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-indigo-800">{c.khoan}</span>}
                  {c.is_table && (
                    <span className="rounded bg-amber-100 px-1.5 py-0.5 text-amber-800">Bảng biểu</span>
                  )}
                </div>
                <pre className="whitespace-pre-wrap font-sans leading-relaxed text-slate-800">
                  {c.content}
                </pre>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
