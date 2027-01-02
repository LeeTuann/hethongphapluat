import { FormEvent, useEffect, useRef, useState } from 'react';
import { ExternalLink, Eye, KeyRound, Loader2, RefreshCw, Trash2, UploadCloud } from 'lucide-react';
import { ArrowLeft, ExternalLink, Eye, KeyRound, Loader2, Trash2, UploadCloud } from 'lucide-react';
import { PageHeader } from './PageHeader';
import {
  deleteDocument,
  fetchDocumentChunks,
  fetchOfficialCatalog,
  fetchSyncStatus,
  getStoredAdminKey,
  importDocumentFromUrl,
  seedOfficialCorpus,
  seedSampleDocuments,
  setStoredAdminKey,
  triggerOfficialSync,
  updateDocumentStatus,
  uploadDocument,
} from '../api';
import {
  ChunkItem,
  DocumentInfo,
  LegalDomainInfo,
  OfficialCatalogItem,
  SyncStatusResponse,
  TrangThaiHieuLuc,
} from '../types';

const DEFAULT_DOMAIN_ID = 'giao_thong';

interface DocumentsViewProps {
  documents: DocumentInfo[];
  domains: LegalDomainInfo[];
  onRefresh: () => Promise<void>;
  onGoToLibrary?: () => void;
}

function StatusButton({
  status,
  onClick,
}: {
  status: TrangThaiHieuLuc;
  onClick: () => void;
}) {
  const colorCls =
    status === 'con_hieu_luc'
      ? 'text-moss'
      : status === 'sua_doi'
        ? 'text-brass'
        : 'text-burgundy';
  const dotCls =
    status === 'con_hieu_luc'
      ? 'bg-moss'
      : status === 'sua_doi'
        ? 'bg-brass'
        : 'bg-burgundy';
  const label =
    status === 'con_hieu_luc'
      ? 'Còn hiệu lực'
      : status === 'sua_doi'
        ? 'Đã sửa đổi'
        : 'Hết hiệu lực';

  return (
    <button
      type="button"
      onClick={onClick}
      title="Bấm để chuyển đổi Còn hiệu lực / Hết hiệu lực"
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded border border-transparent px-2 py-0.5 text-xs font-semibold transition hover:border-line-strong hover:bg-paper ${colorCls}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dotCls}`} />
      {label}
    </button>
  );
}

export function DocumentsView({ documents, domains, onRefresh, onGoToLibrary }: DocumentsViewProps) {
  const [seeding, setSeeding] = useState(false);
  const [seedingCorpus, setSeedingCorpus] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [syncStatus, setSyncStatus] = useState<SyncStatusResponse | null>(null);
  const [batchProgress, setBatchProgress] = useState('');
  const [importingUrl, setImportingUrl] = useState(false);
  const [loadingCatalogId, setLoadingCatalogId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const cancelBatchRef = useRef(false);

  const [adminKey, setAdminKey] = useState(() => getStoredAdminKey());
  const [activeDomainFilter, setActiveDomainFilter] = useState('');
  const [allCatalog, setAllCatalog] = useState<OfficialCatalogItem[]>([]);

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

  async function refreshCatalog(): Promise<OfficialCatalogItem[]> {
    try {
      const items = await fetchOfficialCatalog('');
      setAllCatalog(items);
      return items;
    } catch {
      // ignore background catalog errors when backend offline
      return allCatalog;
    }
  }

  async function refreshSyncStatus(): Promise<void> {
    try {
      const status = await fetchSyncStatus();
      setSyncStatus(status);
    } catch {
      // ignore when backend does not expose sync endpoint yet
    }
  }

  useEffect(() => {
    void refreshCatalog();
    void refreshSyncStatus();
  }, [documents.length]);

  const catalog = activeDomainFilter
    ? allCatalog.filter((c) => c.domain_id === activeDomainFilter)
    : allCatalog;
  const missingCatalogItems = allCatalog.filter((item) => !item.already_loaded);
  const loadedSoHieuSet = new Set(documents.map((d) => d.so_hieu.trim().toUpperCase()));
  const missingOfflineBase =
    !loadedSoHieuSet.has('168/2024/NĐ-CP') || !loadedSoHieuSet.has('100/2019/NĐ-CP');
  const allLoaded =
    allCatalog.length > 0 && missingCatalogItems.length === 0 && !missingOfflineBase;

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

  async function handleSyncOfficial() {
    setSyncing(true);
    setError('');
    setMessage('');
    try {
      const run = await triggerOfficialSync(true);
      await onRefresh();
      await refreshCatalog();
      await refreshSyncStatus();
      setMessage(`Đồng bộ Công báo Chính phủ hoàn tất: ${run.summary}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi đồng bộ Công báo Chính phủ.');
    } finally {
      setSyncing(false);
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

  async function handleSeedAllDomains() {
    cancelBatchRef.current = false;
    setSeedingCorpus(true);
    setBatchProgress('');
    setError('');
    setMessage('');

    let succeededCount = 0;
    const failedList: string[] = [];
    let cancelled = false;

    try {
      let latestCatalog = allCatalog;
      if (missingOfflineBase) {
        setBatchProgress('Đang nạp cụm văn bản nền tảng có sẵn (offline)...');
        await seedOfficialCorpus();
        await onRefresh();
        latestCatalog = await refreshCatalog();
      } else if (latestCatalog.length === 0) {
        latestCatalog = await refreshCatalog();
      }

      const remaining = latestCatalog.filter((item) => !item.already_loaded);
      for (let idx = 0; idx < remaining.length; idx += 1) {
        if (cancelBatchRef.current) {
          cancelled = true;
          break;
        }
        const item = remaining[idx];
        const domName = domainNameById.get(item.domain_id) ?? item.domain_id;
        setBatchProgress(
          `Đang tải và nạp (${idx + 1}/${remaining.length}): ${item.so_hieu} · ${domName}...`
        );
        try {
          await importDocumentFromUrl({
            url: item.url,
            so_hieu: item.so_hieu,
            ten_van_ban: item.ten_van_ban,
            loai_van_ban: item.loai_van_ban,
            linh_vuc: item.domain_id,
            ngay_ban_hanh: item.ngay_ban_hanh,
            ngay_hieu_luc: item.ngay_hieu_luc,
            trang_thai: item.trang_thai,
            replace_existing: false,
          });
          succeededCount += 1;
        } catch {
          failedList.push(item.so_hieu);
        }
        await onRefresh();
        await refreshCatalog();
      }

      if (failedList.length > 0) {
        setError(
          `Một số văn bản chưa tải được từ cổng Công báo (${failedList.length}): ${failedList.join(', ')}. Bạn có thể bấm lại hoặc tải riêng từng mục bên dưới.`
        );
      }

      if (cancelled) {
        setMessage(
          `Đã dừng nạp hàng loạt. Đã nạp bổ sung ${succeededCount} văn bản trong lượt này.`
        );
      } else if (remaining.length === 0 && !missingOfflineBase) {
        setMessage(
          `Kho đã có đầy đủ ${allCatalog.length}/${allCatalog.length} văn bản trong danh mục chính thống của cả 6 lĩnh vực.`
        );
      } else {
        setMessage(
          `Hoàn tất nạp danh mục 6 lĩnh vực: đã bổ sung ${succeededCount}/${remaining.length} văn bản còn thiếu${
            missingOfflineBase ? ' (kèm cụm nền tảng offline)' : ''
          }.`
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi nạp toàn bộ danh mục 6 lĩnh vực.');
    } finally {
      setBatchProgress('');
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
        `Đã tải từ Công báo Chính phủ và nạp “${doc.so_hieu}” vào lĩnh vực ${
          domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc
        } (${doc.structure_chunk_count} điều khoản / ${doc.fixed_chunk_count} đoạn cố định).`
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
        `Đã tải từ cổng chính thống và nạp “${doc.so_hieu}” (${doc.structure_chunk_count} điều khoản / ${doc.fixed_chunk_count} đoạn cố định).`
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
        `Đã nạp “${doc.so_hieu}” (${doc.structure_chunk_count} điều khoản / ${doc.fixed_chunk_count} đoạn cố định).`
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

  const inputCls =
    'w-full rounded border border-line-strong bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-navy focus:outline-none';

  return (
    <div className="flex flex-1 flex-col">
      <PageHeader
        eyebrow="MỤC 07 · QUẢN TRỊ KHO DỮ LIỆU"
        title="Quản trị văn bản pháp luật"
        description="Nạp toàn bộ 6 lĩnh vực từ Công báo Chính phủ, dán URL chính thống hoặc tải file .docx, .pdf, .txt, .md kèm thông tin hiệu lực."
        action={
          onGoToLibrary && (
            <button
              type="button"
              onClick={onGoToLibrary}
              className="inline-flex items-center gap-2 rounded-[4px] border border-white/30 bg-white/10 px-4 py-2 text-xs font-semibold text-white transition hover:border-gold hover:bg-white/15 hover:text-gold"
            >
              <ArrowLeft className="size-3.5" /> Về Kho văn bản
            </button>
          )
        }
      />

      <div className="mx-auto w-full max-w-[1440px] flex-1 space-y-6 px-3.5 py-5 sm:px-6 sm:py-6 lg:px-10 xl:px-12">

      {/* Toolbar */}
      <section className="space-y-3 rounded-[5px] border border-line bg-surface p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
            <KeyRound className="h-4 w-4 text-ink-muted" />
            <label className="text-xs font-semibold text-ink">X-Admin-Key (tùy chọn):</label>
            <input
              type="password"
              value={adminKey}
              onChange={(e) => handleAdminKeyChange(e.target.value)}
              placeholder="Chỉ cần khi backend bật ADMIN_API_KEY"
              className="w-full rounded border border-line-strong bg-surface-input px-2.5 py-1.5 text-xs text-ink focus:border-navy focus:bg-surface focus:outline-none sm:w-64"
            />
            <span className="text-[11px] text-ink-muted">Lưu tạm trong sessionStorage</span>
          </div>

          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:flex-wrap sm:items-center sm:gap-2.5">
            <button
              type="button"
              onClick={() => void handleSyncOfficial()}
              disabled={syncing || seeding || seedingCorpus}
              className="inline-flex items-center justify-center gap-2 rounded border border-navy/40 bg-surface-tint px-3.5 py-2 text-xs font-semibold text-navy transition hover:border-navy disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
              {syncing ? 'Đang đồng bộ...' : 'Đồng bộ Công báo ngay'}
            </button>
            <button
              type="button"
              onClick={() => void handleSeed()}
              disabled={seeding || seedingCorpus}
              className="inline-flex items-center justify-center gap-2 rounded border border-line-strong bg-surface px-3.5 py-2 text-xs font-semibold text-ink transition hover:border-navy hover:text-navy disabled:opacity-50"
            >
              {seeding && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Nạp mẫu kiểm thử (2 trích đoạn)
            </button>
            {allLoaded && !seedingCorpus ? (
              <button
                type="button"
                disabled
                className="inline-flex items-center justify-center gap-2 rounded border border-moss/40 bg-surface px-4 py-2 text-xs font-semibold text-moss"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-moss" />
                Đã đủ 6 lĩnh vực ({allCatalog.length}/{allCatalog.length} danh mục)
              </button>
            ) : (
              <button
                type="button"
                onClick={() => void handleSeedAllDomains()}
                disabled={seeding || seedingCorpus}
                className="inline-flex items-center justify-center gap-2 rounded bg-navy-btn px-4 py-2 text-xs font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-50"
              >
                {seedingCorpus && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                {allCatalog.length > 0 && missingCatalogItems.length > 0
                  ? `Nạp toàn bộ 6 lĩnh vực (${missingCatalogItems.length} VB còn thiếu)`
                  : 'Nạp toàn bộ 6 lĩnh vực'}
              </button>
            )}
            {seedingCorpus && (
              <button
                type="button"
                onClick={() => {
                  cancelBatchRef.current = true;
                }}
                className="inline-flex items-center justify-center rounded border border-line-strong bg-surface px-3.5 py-2 text-xs font-semibold text-ink-2 transition hover:border-burgundy hover:text-burgundy"
              >
                Dừng nạp
              </button>
            )}
          </div>
        </div>
        {syncStatus && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2.5 text-[11.5px] text-ink-muted">
            <span className="inline-flex items-center gap-2">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  syncStatus.enabled ? 'bg-moss' : 'bg-line-strong'
                }`}
              />
              {syncStatus.enabled
                ? `Tự động quét Công báo: BẬT (mỗi ${syncStatus.interval_hours} giờ, tối đa ${syncStatus.max_new_docs} VB mới/lượt)`
                : 'Tự động quét Công báo: TẮT (bật bằng AUTO_SYNC_ENABLED=true trong .env)'}
            </span>
            {syncStatus.last_run && (
              <span className="tabular-nums text-ink-2">
                Lần gần nhất: {new Date(syncStatus.last_run.checked_at).toLocaleString('vi-VN')} ·{' '}
                {syncStatus.last_run.summary}
              </span>
            )}
          </div>
        )}
        {batchProgress && (
          <div className="flex items-center gap-2 border-t border-line pt-2.5 text-xs text-ink-2">
            <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-navy" />
            <span>{batchProgress}</span>
          </div>
        )}
      </section>

      {error && (
        <div className="border-l-[3px] border-burgundy bg-surface px-4 py-3 text-sm text-burgundy">
          {error}
        </div>
      )}
      {message && (
        <div className="border-l-[3px] border-moss bg-surface px-4 py-3 text-sm text-moss">
          {message}
        </div>
      )}

      {/* 6 domain filter cards */}
      {domains.length > 0 && (
        <section className="space-y-3">
          <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line-strong pb-2">
            <h2 className="font-serif text-[19px] font-bold text-ink">
              6 lĩnh vực pháp luật (bấm để lọc kho và danh mục nạp)
            </h2>
            <button
              type="button"
              onClick={() => handleSelectDomain('')}
              className={`text-xs font-semibold ${
                activeDomainFilter === ''
                  ? 'border-b-[1.5px] border-navy pb-0.5 text-navy'
                  : 'text-ink-muted hover:text-navy'
              }`}
            >
              Tất cả ({documents.length} VB)
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2.5 sm:gap-3 lg:grid-cols-3">
            {domains.map((dom, idx) => {
              const active = activeDomainFilter === dom.domain_id;
              return (
                <button
                  key={dom.domain_id}
                  type="button"
                  onClick={() => handleSelectDomain(active ? '' : dom.domain_id)}
                  className={`flex flex-col rounded border p-3 text-left transition sm:p-3.5 ${
                    active
                      ? 'border-navy bg-navy-soft/60'
                      : 'border-line bg-surface hover:border-navy'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-serif text-xs font-bold text-brass">
                      {String(idx + 1).padStart(2, '0')}
                    </span>
                    <span className="tabular-nums text-[11.5px] text-ink-muted">
                      {dom.document_count} VB · {dom.chunk_count.toLocaleString('vi-VN')} đoạn
                    </span>
                  </div>
                  <div className="mt-1 text-sm font-bold text-navy">{dom.name}</div>
                  <div className="mt-0.5 text-xs text-ink-2">{dom.representative_laws}</div>
                </button>
              );
            })}
          </div>
        </section>
      )}

      {/* Official catalog */}
      <section className="overflow-hidden rounded-[3px] border border-line border-t-[3px] border-t-navy bg-surface">
        <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line px-5 py-3.5">
          <h2 className="font-serif text-[18px] font-bold text-ink">
            Danh mục văn bản chính thống từ Công báo Chính phủ
          </h2>
          <span className="tabular-nums text-xs text-ink-muted">
            Hiển thị {catalog.length} văn bản
            {activeDomainFilter
              ? ` · ${domainNameById.get(activeDomainFilter) ?? activeDomainFilter}`
              : ' · tất cả 6 lĩnh vực'}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full border-collapse text-xs">
            <thead>
              <tr className="border-b border-line-strong bg-surface-alt text-left text-[10.5px] font-bold uppercase tracking-[0.06em] text-ink-muted">
                <th className="px-4 py-2.5">Số hiệu</th>
                <th className="px-4 py-2.5">Tên văn bản</th>
                <th className="px-4 py-2.5">Lĩnh vực</th>
                <th className="px-4 py-2.5 text-right">Trạng thái nạp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {catalog.map((item) => {
                const isBusy = loadingCatalogId === item.catalog_id;
                return (
                  <tr key={item.catalog_id} className="hover:bg-paper/60">
                    <td className="whitespace-nowrap px-4 py-2.5 tabular-nums font-bold text-navy">
                      {item.so_hieu}
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-ink">{item.ten_van_ban}</div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-ink-muted">
                        <span>{item.loai_van_ban}</span>
                        <span>· Hiệu lực: {item.ngay_hieu_luc}</span>
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-0.5 font-medium text-navy hover:text-brass"
                        >
                          Nguồn CP <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-ink-2">
                      {domainNameById.get(item.domain_id) ?? item.domain_id}
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-right">
                      {item.already_loaded ? (
                        <span className="inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-moss">
                          <span className="h-1.5 w-1.5 rounded-full bg-moss" />
                          Đã có trong kho
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => void handleImportCatalogItem(item)}
                          disabled={loadingCatalogId !== null}
                          className="inline-flex items-center gap-1.5 rounded bg-navy-btn px-3 py-1.5 text-[11.5px] font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-50"
                        >
                          {isBusy && <Loader2 className="h-3 w-3 animate-spin" />}
                          {isBusy ? 'Đang tải...' : 'Tải và nạp'}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* URL import + File upload */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <form
          onSubmit={(e) => void handleImportUrl(e)}
          className="space-y-3.5 rounded-[5px] border border-line bg-surface p-5"
        >
          <h3 className="border-b border-line pb-2 font-serif text-[17px] font-bold text-ink">
            Nhập từ URL cổng pháp luật chính thống
          </h3>
          <div>
            <label className="mb-1 block text-xs font-semibold text-ink">
              URL chính thống (congbao.chinhphu.vn / chinhphu.vn / vbpl.vn / quochoi.vn) *
            </label>
            <input
              type="url"
              value={importUrl}
              onChange={(e) => setImportUrl(e.target.value)}
              placeholder="https://congbao.chinhphu.vn/van-ban/..."
              className={inputCls}
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink">
                Số hiệu (tùy chọn)
              </label>
              <input
                type="text"
                value={urlSoHieu}
                onChange={(e) => setUrlSoHieu(e.target.value)}
                placeholder="Tự nhận diện"
                className={inputCls}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink">Lĩnh vực</label>
              <select
                value={urlLinhVuc}
                onChange={(e) => setUrlLinhVuc(e.target.value)}
                className={inputCls}
              >
                {domains.map((d) => (
                  <option key={d.domain_id} value={d.domain_id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-ink">
                Tên văn bản (tùy chọn)
              </label>
              <input
                type="text"
                value={urlTenVanBan}
                onChange={(e) => setUrlTenVanBan(e.target.value)}
                placeholder="Tự động trích xuất tiêu đề"
                className={inputCls}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink">Loại văn bản</label>
              <select
                value={urlLoaiVanBan}
                onChange={(e) => setUrlLoaiVanBan(e.target.value)}
                className={inputCls}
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
              <label className="mb-1 block text-xs font-semibold text-ink">
                Trạng thái hiệu lực
              </label>
              <select
                value={urlTrangThai}
                onChange={(e) => setUrlTrangThai(e.target.value as TrangThaiHieuLuc)}
                className={inputCls}
              >
                <option value="con_hieu_luc">Còn hiệu lực</option>
                <option value="het_hieu_luc">Hết hiệu lực</option>
                <option value="sua_doi">Đã sửa đổi / bổ sung</option>
              </select>
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <label className="flex cursor-pointer items-center gap-2 text-xs text-ink-2">
              <input
                type="checkbox"
                checked={urlReplaceExisting}
                onChange={(e) => setUrlReplaceExisting(e.target.checked)}
                className="accent-navy"
              />
              Ghi đè nếu số hiệu đã tồn tại
            </label>
            <button
              type="submit"
              disabled={importingUrl}
              className="inline-flex items-center gap-2 rounded bg-navy-btn px-4 py-2 text-xs font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-50"
            >
              {importingUrl && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Tải từ URL
            </button>
          </div>
        </form>

        <form
          onSubmit={(e) => void handleUpload(e)}
          className="space-y-3.5 rounded-[5px] border border-line bg-surface p-5"
        >
          <h3 className="border-b border-line pb-2 font-serif text-[17px] font-bold text-ink">
            Tải file văn bản từ máy tính
          </h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink">Số hiệu văn bản *</label>
              <input
                type="text"
                value={soHieu}
                onChange={(e) => setSoHieu(e.target.value)}
                placeholder="VD: 91/2015/QH13"
                className={inputCls}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink">Lĩnh vực</label>
              <select
                value={linhVuc}
                onChange={(e) => setLinhVuc(e.target.value)}
                className={inputCls}
              >
                {domains.map((d) => (
                  <option key={d.domain_id} value={d.domain_id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-ink">Tên văn bản *</label>
              <input
                type="text"
                value={tenVanBan}
                onChange={(e) => setTenVanBan(e.target.value)}
                placeholder="VD: Bộ luật Dân sự 2015"
                className={inputCls}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink">Loại văn bản</label>
              <select
                value={loaiVanBan}
                onChange={(e) => setLoaiVanBan(e.target.value)}
                className={inputCls}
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
              <label className="mb-1 block text-xs font-semibold text-ink">
                Trạng thái hiệu lực
              </label>
              <select
                value={trangThai}
                onChange={(e) => setTrangThai(e.target.value as TrangThaiHieuLuc)}
                className={inputCls}
              >
                <option value="con_hieu_luc">Còn hiệu lực</option>
                <option value="het_hieu_luc">Hết hiệu lực</option>
                <option value="sua_doi">Đã sửa đổi / bổ sung</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-ink">
                Link nguồn chính thống
              </label>
              <input
                type="url"
                value={sourceUrl}
                onChange={(e) => setSourceUrl(e.target.value)}
                placeholder="https://congbao.chinhphu.vn/..."
                className={inputCls}
              />
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <input
              type="file"
              accept=".txt,.md,.docx,.pdf"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="text-xs text-ink-2 file:mr-2.5 file:rounded file:border file:border-line-strong file:bg-paper file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-navy hover:file:border-navy"
            />
            <button
              type="submit"
              disabled={uploading}
              className="inline-flex items-center gap-2 rounded bg-navy-btn px-4 py-2 text-xs font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-50"
            >
              {uploading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <UploadCloud className="h-3.5 w-3.5" />
              )}
              Tải lên và đánh chỉ mục
            </button>
          </div>
        </form>
      </div>

      {/* Document inventory table */}
      <section className="overflow-hidden rounded-[3px] border border-line border-t-[3px] border-t-navy bg-surface">
        <div className="flex items-baseline justify-between border-b border-line px-5 py-3.5">
          <h2 className="font-serif text-[18px] font-bold text-ink">
            Văn bản đang lưu trữ ({filteredDocuments.length})
          </h2>
          <span className="text-xs text-ink-muted">
            Bấm trực tiếp trạng thái để chuyển đổi Còn hiệu lực / Hết hiệu lực
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full border-collapse text-sm">
            <thead>
              <tr className="border-b border-line-strong bg-surface-alt text-left text-[10.5px] font-bold uppercase tracking-[0.06em] text-ink-muted">
                <th className="px-4 py-2.5">Số hiệu</th>
                <th className="px-4 py-2.5">Tên văn bản</th>
                <th className="px-4 py-2.5">Lĩnh vực</th>
                <th className="px-4 py-2.5">Phân đoạn</th>
                <th className="px-4 py-2.5">Hiệu lực</th>
                <th className="px-4 py-2.5 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {filteredDocuments.map((doc) => (
                <tr key={doc.doc_id} className="hover:bg-paper/60">
                  <td className="whitespace-nowrap px-4 py-3 tabular-nums font-bold text-navy">
                    {doc.so_hieu}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-ink">{doc.ten_van_ban}</div>
                    <div className="text-xs text-ink-muted">
                      {doc.loai_van_ban} · {doc.filename}
                      {doc.van_ban_thay_the ? ` · Thay thế bởi: ${doc.van_ban_thay_the}` : ''}
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs text-ink-2">
                    {domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 tabular-nums text-xs text-ink-2">
                    <strong className="text-navy">{doc.structure_chunk_count}</strong> /{' '}
                    {doc.fixed_chunk_count}
                  </td>
                  <td className="px-4 py-3">
                    <StatusButton
                      status={doc.trang_thai}
                      onClick={() => void handleToggleStatus(doc)}
                    />
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => void openInspect(doc, 'structure')}
                        className="inline-flex items-center gap-1 rounded border border-line-strong px-2.5 py-1 text-xs font-medium text-ink-2 hover:border-navy hover:text-navy"
                      >
                        <Eye className="h-3.5 w-3.5" /> Xem đoạn
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDelete(doc)}
                        className="inline-flex items-center rounded border border-line px-2 py-1 text-xs text-burgundy hover:border-burgundy"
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
                  <td colSpan={6} className="px-4 py-10 text-center text-sm text-ink-muted">
                    {activeDomainFilter
                      ? 'Chưa có văn bản nào thuộc lĩnh vực này. Bấm “Tải và nạp” trong danh mục Công báo ở trên.'
                      : 'Chưa có văn bản nào. Nhấn “Nạp mẫu nhanh” hoặc chọn văn bản trong danh mục Công báo.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Chunk preview */}
      {inspectDoc && (
        <section className="rounded-[5px] border border-line border-t-[3px] border-t-navy bg-surface p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
            <div>
              <h3 className="font-serif text-[18px] font-bold text-ink">
                Xem trước phân đoạn: {inspectDoc.so_hieu}
              </h3>
              <p className="text-xs text-ink-muted">
                {inspectLoading
                  ? 'Đang tải danh sách đoạn...'
                  : `Đang hiển thị ${Math.min(chunkLimit, chunks.length)} / ${chunks.length} đoạn`}
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => void openInspect(inspectDoc, 'structure')}
                className={`rounded px-3 py-1.5 text-xs font-semibold ${
                  inspectStrategy === 'structure'
                    ? 'bg-navy-btn text-white'
                    : 'border border-line-strong bg-surface text-ink-2'
                }`}
              >
                Structure-aware
              </button>
              <button
                type="button"
                onClick={() => void openInspect(inspectDoc, 'fixed')}
                className={`rounded px-3 py-1.5 text-xs font-semibold ${
                  inspectStrategy === 'fixed'
                    ? 'bg-navy-btn text-white'
                    : 'border border-line-strong bg-surface text-ink-2'
                }`}
              >
                Fixed-size (Naive)
              </button>
            </div>
          </div>

          <div className="mt-4 max-h-96 space-y-3 overflow-y-auto pr-1">
            {inspectLoading ? (
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-ink-muted">
                <Loader2 className="h-4 w-4 animate-spin" /> Đang tải dữ liệu...
              </div>
            ) : (
              <>
                {chunks.slice(0, chunkLimit).map((c) => (
                  <div
                    key={c.chunk_id}
                    className="rounded-[3px] border border-line border-l-2 border-l-navy bg-paper/70 p-3 text-xs"
                  >
                    <div className="mb-1 flex flex-wrap items-center gap-2 text-ink-muted">
                      <span className="font-mono font-bold text-navy">#{c.chunk_index}</span>
                      {c.dieu && <span className="font-semibold text-ink">{c.dieu}</span>}
                      {c.khoan && <span>· {c.khoan}</span>}
                      {c.is_table && <span className="font-semibold text-brass">· Bảng biểu</span>}
                    </div>
                    <pre className="whitespace-pre-wrap font-serif text-[13.5px] leading-relaxed text-ink">
                      {c.content}
                    </pre>
                  </div>
                ))}
                {chunks.length > chunkLimit && (
                  <div className="flex justify-center pt-1">
                    <button
                      type="button"
                      onClick={() => setChunkLimit((prev) => prev + 50)}
                      className="rounded border border-line-strong bg-surface px-4 py-1.5 text-xs font-semibold text-navy hover:border-navy"
                    >
                      Xem thêm 50 đoạn (còn {chunks.length - chunkLimit} đoạn)
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        </section>
      )}
      </div>
    </div>
  );
}
