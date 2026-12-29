import { FormEvent, useEffect, useState } from 'react';
import {
  BookOpen,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  Eye,
  Globe,
  KeyRound,
  Layers,
  Loader2,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import {
  deleteDocument,
  fetchDocumentChunks,
  fetchOfficialCatalog,
  getStoredAdminKey,
  importDocumentFromUrl,
  seedOfficialCorpus,
  seedSampleDocuments,
  setStoredAdminKey,
  updateDocumentStatus,
  uploadDocument,
} from '../api';
import {
  ChunkItem,
  DocumentInfo,
  LegalDomainInfo,
  OfficialCatalogItem,
  TrangThaiHieuLuc,
} from '../types';

const DEFAULT_DOMAIN_ID = 'tai_nguyen_giao_thong';

interface DocumentsViewProps {
  documents: DocumentInfo[];
  domains: LegalDomainInfo[];
  onRefresh: () => Promise<void>;
}

export function DocumentsView({ documents, domains, onRefresh }: DocumentsViewProps) {
  const [seeding, setSeeding] = useState(false);
  const [seedingCorpus, setSeedingCorpus] = useState(false);
  const [importingUrl, setImportingUrl] = useState(false);
  const [loadingCatalogId, setLoadingCatalogId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const [adminKey, setAdminKey] = useState(() => getStoredAdminKey());
  const [activeDomainFilter, setActiveDomainFilter] = useState('');
  const [catalog, setCatalog] = useState<OfficialCatalogItem[]>([]);

  const [importUrl, setImportUrl] = useState('');
  const [urlSoHieu, setUrlSoHieu] = useState('');
  const [urlTenVanBan, setUrlTenVanBan] = useState('');
  const [urlLoaiVanBan, setUrlLoaiVanBan] = useState('');
  const [urlLinhVuc, setUrlLinhVuc] = useState(DEFAULT_DOMAIN_ID);
  const [urlTrangThai, setUrlTrangThai] = useState<TrangThaiHieuLuc>('con_hieu_luc');
  const [urlReplaceExisting, setUrlReplaceExisting] = useState(true);

  const [file, setFile] = useState<File | null>(null);
  const [soHieu, setSoHieu] = useState('');
  const [tenVanBan, setTenVanBan] = useState('');
  const [loaiVanBan, setLoaiVanBan] = useState('Luật');
  const [linhVuc, setLinhVuc] = useState(DEFAULT_DOMAIN_ID);
  const [trangThai, setTrangThai] = useState<TrangThaiHieuLuc>('con_hieu_luc');
  const [sourceUrl, setSourceUrl] = useState('https://congbao.chinhphu.vn');

  const [inspectDoc, setInspectDoc] = useState<DocumentInfo | null>(null);
  const [inspectStrategy, setInspectStrategy] = useState<'structure' | 'fixed'>('structure');
  const [chunks, setChunks] = useState<ChunkItem[]>([]);
  const [inspectLoading, setInspectLoading] = useState(false);
  const [chunkLimit, setChunkLimit] = useState(50);

  const domainNameById = new Map(domains.map((d) => [d.domain_id, d.name]));

  async function refreshCatalog(domainId = activeDomainFilter) {
    try {
      const items = await fetchOfficialCatalog(domainId);
      setCatalog(items);
    } catch {
      // ignore background catalog errors when backend offline
    }
  }

  useEffect(() => {
    void refreshCatalog(activeDomainFilter);
  }, [activeDomainFilter, documents.length]);

  const filteredDocuments = activeDomainFilter
    ? documents.filter((d) => d.linh_vuc === activeDomainFilter)
    : documents;

  function handleAdminKeyChange(value: string) {
    setAdminKey(value);
    setStoredAdminKey(value);
  }

  function handleSelectDomain(domainId: string) {
    setActiveDomainFilter(domainId);
    if (domainId) {
      setUrlLinhVuc(domainId);
      setLinhVuc(domainId);
    }
  }

  async function handleSeed() {
    setSeeding(true);
    setError('');
    setMessage('');
    try {
      const seeded = await seedSampleDocuments();
      await onRefresh();
      await refreshCatalog();
      setMessage(
        `Đã nạp thành công ${seeded.length} văn bản mẫu (168/2024 còn hiệu lực và 100/2019 hết hiệu lực).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi nạp dữ liệu mẫu.');
    } finally {
      setSeeding(false);
    }
  }

  async function handleSeedCorpus() {
    setSeedingCorpus(true);
    setError('');
    setMessage('');
    try {
      const seeded = await seedOfficialCorpus();
      await onRefresh();
      await refreshCatalog();
      setMessage(
        `Đã nạp thành công ${seeded.length} văn bản toàn văn nhóm Tài nguyên và Giao thông từ Công báo Chính phủ (36/2024, 168/2024, 238/2026, 151/2024 và 100/2019 hết hiệu lực).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi nạp bộ văn bản pháp luật thực tế.');
    } finally {
      setSeedingCorpus(false);
    }
  }

  async function handleImportCatalogItem(item: OfficialCatalogItem) {
    setLoadingCatalogId(item.catalog_id);
    setError('');
    setMessage('');
    try {
      const doc = await importDocumentFromUrl({
        url: item.url,
        so_hieu: item.so_hieu,
        ten_van_ban: item.ten_van_ban,
        loai_van_ban: item.loai_van_ban,
        linh_vuc: item.domain_id,
        ngay_ban_hanh: item.ngay_ban_hanh,
        ngay_hieu_luc: item.ngay_hieu_luc,
        trang_thai: item.trang_thai,
        replace_existing: true,
      });
      await onRefresh();
      await refreshCatalog();
      setMessage(
        `Đã tải từ Công báo Chính phủ và nạp “${doc.so_hieu}” vào nhóm ${
          domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc
        } (${doc.structure_chunk_count} structure chunks / ${doc.fixed_chunk_count} fixed chunks).`
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `Lỗi tải văn bản ${item.so_hieu} từ Công báo Chính phủ.`
      );
    } finally {
      setLoadingCatalogId(null);
    }
  }

  async function handleImportUrl(e: FormEvent) {
    e.preventDefault();
    if (!importUrl.trim()) {
      setError('Vui lòng dán URL văn bản từ cổng pháp luật chính thống.');
      return;
    }
    setImportingUrl(true);
    setError('');
    setMessage('');
    try {
      const doc = await importDocumentFromUrl({
        url: importUrl.trim(),
        so_hieu: urlSoHieu.trim(),
        ten_van_ban: urlTenVanBan.trim(),
        loai_van_ban: urlLoaiVanBan.trim(),
        linh_vuc: urlLinhVuc || DEFAULT_DOMAIN_ID,
        trang_thai: urlTrangThai,
        replace_existing: urlReplaceExisting,
      });
      await onRefresh();
      await refreshCatalog();
      setImportUrl('');
      setUrlSoHieu('');
      setUrlTenVanBan('');
      setUrlLoaiVanBan('');
      setMessage(
        `Đã tải từ cổng chính thống và nạp “${doc.so_hieu}” (${doc.structure_chunk_count} structure chunks / ${doc.fixed_chunk_count} fixed chunks).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi tải văn bản từ URL.');
    } finally {
      setImportingUrl(false);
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
      fd.append('linh_vuc', linhVuc || DEFAULT_DOMAIN_ID);
      fd.append('trang_thai', trangThai);
      fd.append('source_url', sourceUrl.trim() || 'https://congbao.chinhphu.vn');
      const doc = await uploadDocument(fd);
      await onRefresh();
      await refreshCatalog();
      setFile(null);
      setSoHieu('');
      setTenVanBan('');
      setMessage(
        `Đã nạp “${doc.so_hieu}” (${doc.structure_chunk_count} structure chunks / ${doc.fixed_chunk_count} fixed chunks).`
      );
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
      await updateDocumentStatus(doc.doc_id, next, doc.van_ban_thay_the);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi cập nhật trạng thái.');
    }
  }

  async function handleDelete(doc: DocumentInfo) {
    if (!window.confirm(`Xác nhận xóa văn bản “${doc.so_hieu}” khỏi kho dữ liệu?`)) {
      return;
    }
    try {
      await deleteDocument(doc.doc_id);
      if (inspectDoc?.doc_id === doc.doc_id) {
        setInspectDoc(null);
        setChunks([]);
      }
      await onRefresh();
      await refreshCatalog();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi xóa văn bản.');
    }
  }

  async function openInspect(doc: DocumentInfo, strategy: 'structure' | 'fixed') {
    setInspectDoc(doc);
    setInspectStrategy(strategy);
    setInspectLoading(true);
    setChunkLimit(50);
    setError('');
    try {
      const list = await fetchDocumentChunks(doc.doc_id, strategy);
      setChunks(list);
    } catch (err) {
      setChunks([]);
      setError(err instanceof Error ? err.message : 'Lỗi tải danh sách chunks.');
    } finally {
      setInspectLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Thanh công cụ chính */}
      <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Quản trị Kho văn bản Pháp luật đa lĩnh vực (6 Nhóm luật Demo)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Hỗ trợ nạp 1-click từ Công báo Chính phủ cho cả 6 nhóm luật, dán URL chính thống (
              <code>congbao.chinhphu.vn</code>, <code>chinhphu.vn</code>, <code>vbpl.vn</code>) hoặc
              tải file <code>.docx</code>, <code>.pdf</code>, <code>.txt</code>, <code>.md</code>.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void handleSeed()}
              disabled={seeding || seedingCorpus}
              className="inline-flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100 disabled:opacity-50"
            >
              {seeding ? <Loader2 className="h-4 w-4 animate-spin" /> : <Database className="h-4 w-4" />}
              Nạp mẫu nhanh (2 trích đoạn)
            </button>
            <button
              type="button"
              onClick={() => void handleSeedCorpus()}
              disabled={seeding || seedingCorpus}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              {seedingCorpus ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <BookOpen className="h-4 w-4" />
              )}
              Nạp sẵn cụm Giao thông (5 VB Công báo CP)
            </button>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
          <KeyRound className="h-3.5 w-3.5 text-slate-400" />
          <label className="text-xs font-medium text-slate-600">X-Admin-Key (tùy chọn):</label>
          <input
            type="password"
            value={adminKey}
            onChange={(e) => handleAdminKeyChange(e.target.value)}
            placeholder="Chỉ cần nhập nếu backend bật ADMIN_API_KEY"
            className="w-72 max-w-full rounded-lg border border-slate-300 px-2.5 py-1 text-xs focus:border-blue-500 focus:outline-none"
          />
          <span className="text-[11px] text-slate-400">
            Lưu tạm trong phiên trình duyệt (sessionStorage)
          </span>
        </div>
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

      {/* Bảng thẻ 6 Nhóm pháp luật Việt Nam */}
      {domains.length > 0 && (
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-blue-600" />
              <h3 className="text-sm font-semibold text-slate-900">
                6 Nhóm pháp luật Việt Nam (bấm để lọc kho và danh mục nạp)
              </h3>
            </div>
            <button
              type="button"
              onClick={() => handleSelectDomain('')}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                activeDomainFilter === ''
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              Tất cả ({documents.length} VB)
            </button>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {domains.map((dom) => {
              const active = activeDomainFilter === dom.domain_id;
              return (
                <button
                  key={dom.domain_id}
                  type="button"
                  onClick={() => handleSelectDomain(active ? '' : dom.domain_id)}
                  className={`flex flex-col rounded-xl border p-3 text-left transition ${
                    active
                      ? 'border-blue-500 bg-blue-50 ring-1 ring-blue-300'
                      : 'border-slate-200 bg-slate-50/70 hover:border-blue-300 hover:bg-white'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900">{dom.name}</span>
                    <span
                      className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        dom.document_count > 0
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-slate-200 text-slate-600'
                      }`}
                    >
                      {dom.document_count} VB
                    </span>
                  </div>
                  <div className="mt-1 text-[11px] font-medium text-blue-700">
                    {dom.representative_laws}
                  </div>
                  <div className="mt-1 line-clamp-2 text-[11px] text-slate-500">
                    {dom.description}
                  </div>
                  {dom.chunk_count > 0 && (
                    <div className="mt-2 text-[10px] text-slate-500">
                      {dom.chunk_count} structure chunks
                    </div>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Kho văn bản chính thống theo 6 nhóm luật (1-click tải từ Công báo Chính phủ) */}
      <div className="space-y-3 rounded-2xl border border-indigo-200 bg-indigo-50/30 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-indigo-700" />
            <h3 className="text-sm font-semibold text-slate-900">
              Kho văn bản chính thống từ Công báo Chính phủ (1-click tải và đánh chỉ mục)
            </h3>
          </div>
          <span className="text-[11px] text-slate-500">
            Đang hiển thị {catalog.length} văn bản
            {activeDomainFilter
              ? ` · nhóm ${domainNameById.get(activeDomainFilter) ?? activeDomainFilter}`
              : ' · tất cả 6 nhóm luật'}
          </span>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-3 py-2.5">Số hiệu</th>
                <th className="px-3 py-2.5">Tên văn bản</th>
                <th className="px-3 py-2.5">Nhóm luật</th>
                <th className="px-3 py-2.5 text-right">Hành động</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {catalog.map((item) => {
                const isBusy = loadingCatalogId === item.catalog_id;
                return (
                  <tr key={item.catalog_id} className="hover:bg-slate-50">
                    <td className="whitespace-nowrap px-3 py-2.5 font-semibold text-slate-900">
                      {item.so_hieu}
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="font-medium text-slate-800">{item.ten_van_ban}</div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                        <span>{item.loai_van_ban}</span>
                        <span>· Hiệu lực: {item.ngay_hieu_luc}</span>
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-0.5 text-blue-600 hover:underline"
                        >
                          Nguồn CP <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5">
                      <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-800">
                        {domainNameById.get(item.domain_id) ?? item.domain_id}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 text-right">
                      {item.already_loaded ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-1 text-[11px] font-semibold text-emerald-800">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Đã có trong kho
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => void handleImportCatalogItem(item)}
                          disabled={loadingCatalogId !== null}
                          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                        >
                          {isBusy ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Download className="h-3.5 w-3.5" />
                          )}
                          {isBusy ? 'Đang tải...' : 'Tải và Nạp ngay'}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Nhập trực tiếp từ URL cổng pháp luật chính thống */}
      <form
        onSubmit={(e) => void handleImportUrl(e)}
        className="space-y-4 rounded-2xl border border-blue-200 bg-blue-50/40 p-5 shadow-sm"
      >
        <div className="flex items-center gap-2">
          <Globe className="h-4 w-4 text-blue-700" />
          <h3 className="text-sm font-semibold text-slate-900">
            Nhập trực tiếp từ URL cổng pháp luật chính thống khác
          </h3>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          <div className="lg:col-span-3">
            <label className="mb-1 block text-xs font-medium text-slate-700">
              URL văn bản chính thống (congbao.chinhphu.vn / chinhphu.vn / vanban.chinhphu.vn /
              vbpl.vn / quochoi.vn) *
            </label>
            <input
              type="url"
              value={importUrl}
              onChange={(e) => setImportUrl(e.target.value)}
              placeholder="https://congbao.chinhphu.vn/van-ban/..."
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Số hiệu (để trống để tự nhận diện)
            </label>
            <input
              type="text"
              value={urlSoHieu}
              onChange={(e) => setUrlSoHieu(e.target.value)}
              placeholder="Tự động từ trang nguồn"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <div className="lg:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Tên văn bản (để trống để tự nhận diện)
            </label>
            <input
              type="text"
              value={urlTenVanBan}
              onChange={(e) => setUrlTenVanBan(e.target.value)}
              placeholder="Tự động trích xuất tiêu đề / trích yếu"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Nhóm luật</label>
            <select
              value={urlLinhVuc}
              onChange={(e) => setUrlLinhVuc(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {domains.map((d) => (
                <option key={d.domain_id} value={d.domain_id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Loại văn bản</label>
            <select
              value={urlLoaiVanBan}
              onChange={(e) => setUrlLoaiVanBan(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Tự động nhận diện</option>
              <option value="Văn bản hợp nhất">Văn bản hợp nhất</option>
              <option value="Hiến pháp">Hiến pháp</option>
              <option value="Bộ luật">Bộ luật</option>
              <option value="Luật">Luật</option>
              <option value="Nghị định">Nghị định</option>
              <option value="Thông tư">Thông tư</option>
              <option value="Quyết định">Quyết định</option>
              <option value="Nghị quyết">Nghị quyết</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Trạng thái hiệu lực
            </label>
            <select
              value={urlTrangThai}
              onChange={(e) => setUrlTrangThai(e.target.value as TrangThaiHieuLuc)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="con_hieu_luc">Còn hiệu lực</option>
              <option value="het_hieu_luc">Hết hiệu lực</option>
              <option value="sua_doi">Đã sửa đổi / bổ sung</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-4">
            <button
              type="submit"
              disabled={importingUrl}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-700 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
            >
              {importingUrl ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Globe className="h-4 w-4" />
              )}
              Tải từ URL và Đánh chỉ mục
            </button>
            <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={urlReplaceExisting}
                onChange={(e) => setUrlReplaceExisting(e.target.checked)}
                className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              Ghi đè nếu số hiệu đã tồn tại
            </label>
          </div>
          <span className="text-[11px] text-slate-500">
            Hệ thống chặn URL ngoài tên miền chính thống Nhà nước (chống SSRF và bảo vệ bản quyền).
          </span>
        </div>
      </form>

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
            placeholder="VD: 91/2015/QH13"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
          />
        </div>
        <div className="lg:col-span-2">
          <label className="mb-1 block text-xs font-medium text-slate-700">Tên văn bản *</label>
          <input
            type="text"
            value={tenVanBan}
            onChange={(e) => setTenVanBan(e.target.value)}
            placeholder="VD: Bộ luật Dân sự 2015"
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
            <option value="Văn bản hợp nhất">Văn bản hợp nhất</option>
            <option value="Hiến pháp">Hiến pháp</option>
            <option value="Bộ luật">Bộ luật</option>
            <option value="Luật">Luật</option>
            <option value="Nghị định">Nghị định</option>
            <option value="Thông tư">Thông tư</option>
            <option value="Quyết định">Quyết định</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Trạng thái hiệu lực
          </label>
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
          <label className="mb-1 block text-xs font-medium text-slate-700">Nhóm luật</label>
          <select
            value={linhVuc}
            onChange={(e) => setLinhVuc(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {domains.map((d) => (
              <option key={d.domain_id} value={d.domain_id}>
                {d.name}
              </option>
            ))}
          </select>
        </div>
        <div className="md:col-span-2">
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Link nguồn chính thống
          </label>
          <input
            type="url"
            value={sourceUrl}
            onChange={(e) => setSourceUrl(e.target.value)}
            placeholder="https://congbao.chinhphu.vn/..."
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
            Upload và Đánh chỉ mục (Hybrid + Naive)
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
                <th className="px-4 py-3">Nhóm luật</th>
                <th className="px-4 py-3">Chunks (Struct / Fixed)</th>
                <th className="px-4 py-3">Trạng thái</th>
                <th className="px-4 py-3 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredDocuments.map((doc) => (
                <tr key={doc.doc_id} className="hover:bg-slate-50">
                  <td className="whitespace-nowrap px-4 py-3 font-semibold text-slate-900">
                    {doc.so_hieu}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-800">{doc.ten_van_ban}</div>
                    <div className="text-xs text-slate-500">
                      {doc.loai_van_ban} · {doc.filename}
                      {doc.van_ban_thay_the ? ` · Thay thế bởi: ${doc.van_ban_thay_the}` : ''}
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-medium text-blue-800">
                      {domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc}
                    </span>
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
                          : doc.trang_thai === 'sua_doi'
                            ? 'bg-amber-100 text-amber-800 hover:bg-amber-200'
                            : 'bg-rose-100 text-rose-800 hover:bg-rose-200'
                      }`}
                    >
                      {doc.trang_thai === 'con_hieu_luc'
                        ? 'Còn hiệu lực'
                        : doc.trang_thai === 'sua_doi'
                          ? 'Đã sửa đổi'
                          : 'Hết hiệu lực'}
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
              {filteredDocuments.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-sm text-slate-400">
                    {activeDomainFilter
                      ? 'Chưa có văn bản nào thuộc nhóm luật này. Bấm “Tải và Nạp ngay” trong kho Công báo ở trên!'
                      : 'Chưa có văn bản nào. Nhấn “Nạp mẫu nhanh” hoặc chọn văn bản trong kho Công báo.'}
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
                Xem trước Chunks: {inspectDoc.so_hieu}
              </h3>
              <p className="text-xs text-slate-500">
                {inspectLoading
                  ? 'Đang tải danh sách đoạn...'
                  : `Đang hiển thị ${Math.min(chunkLimit, chunks.length)} / ${chunks.length} đoạn`}
              </p>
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
            {inspectLoading ? (
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin" /> Đang tải dữ liệu chunks...
              </div>
            ) : (
              <>
                {chunks.slice(0, chunkLimit).map((c) => (
                  <div
                    key={c.chunk_id}
                    className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                  >
                    <div className="mb-1 flex flex-wrap items-center gap-2 text-slate-600">
                      <span className="font-mono font-semibold">#{c.chunk_index}</span>
                      {c.dieu && (
                        <span className="rounded bg-blue-100 px-1.5 py-0.5 text-blue-800">
                          {c.dieu}
                        </span>
                      )}
                      {c.khoan && (
                        <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-indigo-800">
                          {c.khoan}
                        </span>
                      )}
                      {c.is_table && (
                        <span className="rounded bg-amber-100 px-1.5 py-0.5 text-amber-800">
                          Bảng biểu
                        </span>
                      )}
                    </div>
                    <pre className="whitespace-pre-wrap font-sans leading-relaxed text-slate-800">
                      {c.content}
                    </pre>
                  </div>
                ))}
                {chunks.length > chunkLimit && (
                  <div className="flex justify-center pt-1">
                    <button
                      type="button"
                      onClick={() => setChunkLimit((prev) => prev + 50)}
                      className="rounded-lg border border-slate-300 bg-white px-4 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      Xem thêm 50 đoạn (còn {chunks.length - chunkLimit} đoạn)
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
