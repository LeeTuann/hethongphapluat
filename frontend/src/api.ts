import {
  ChatResponse,
  ChunkItem,
  CompareResponse,
  DocumentImportUrlPayload,
  DocumentInfo,
  EvalResultsResponse,
  HealthInfo,
  LegalDomainInfo,
  OfficialCatalogItem,
  SearchMode,
  SyncRunInfo,
  SyncStatusResponse,
  SearchResponse,
  TrangThaiHieuLuc,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '');

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

const ADMIN_KEY_STORAGE = 'vn_legal_admin_key';

export function getStoredAdminKey(): string {
  try {
    return sessionStorage.getItem(ADMIN_KEY_STORAGE) ?? '';
  } catch {
    return '';
  }
}

export function setStoredAdminKey(key: string): void {
  try {
    if (key.trim()) {
      sessionStorage.setItem(ADMIN_KEY_STORAGE, key.trim());
    } else {
      sessionStorage.removeItem(ADMIN_KEY_STORAGE);
    }
  } catch {
    // ignore storage errors
  }
}

function buildAdminHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra ?? {}) };
  const adminKey = getStoredAdminKey().trim();
  if (adminKey) {
    headers['X-Admin-Key'] = adminKey;
  }
  return headers;
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      if (err?.detail) message = String(err.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthInfo> {
  return handleJson(await fetch(apiUrl('/api/health')));
}

export async function fetchLegalDomains(): Promise<LegalDomainInfo[]> {
  return handleJson(await fetch(apiUrl('/api/documents/domains')));
}

export async function fetchOfficialCatalog(linhVuc = ''): Promise<OfficialCatalogItem[]> {
  const qs = linhVuc ? `?linh_vuc=${encodeURIComponent(linhVuc)}` : '';
  return handleJson(await fetch(apiUrl(`/api/documents/catalog${qs}`)));
}

export async function fetchDocuments(linhVuc = ''): Promise<DocumentInfo[]> {
  const qs = linhVuc ? `?linh_vuc=${encodeURIComponent(linhVuc)}` : '';
  return handleJson(await fetch(apiUrl(`/api/documents${qs}`)));
}

export async function seedSampleDocuments(): Promise<DocumentInfo[]> {
  return handleJson(
    await fetch(apiUrl('/api/documents/seed-sample'), {
      method: 'POST',
      headers: buildAdminHeaders(),
    })
  );
}

export async function seedOfficialCorpus(): Promise<DocumentInfo[]> {
  return handleJson(
    await fetch(apiUrl('/api/documents/seed-corpus'), {
      method: 'POST',
      headers: buildAdminHeaders(),
    })
  );
}

export async function importDocumentFromUrl(
  payload: DocumentImportUrlPayload
): Promise<DocumentInfo> {
  return handleJson(
    await fetch(apiUrl('/api/documents/import-url'), {
      method: 'POST',
      headers: buildAdminHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload),
    })
  );
}

export async function uploadDocument(formData: FormData): Promise<DocumentInfo> {
  return handleJson(
    await fetch(apiUrl('/api/documents/upload'), {
      method: 'POST',
      headers: buildAdminHeaders(),
      body: formData,
    })
  );
}

export async function updateDocumentStatus(
  docId: string,
  trang_thai: TrangThaiHieuLuc,
  van_ban_thay_the = ''
): Promise<DocumentInfo> {
  return handleJson(
    await fetch(apiUrl(`/api/documents/${docId}/status`), {
      method: 'PATCH',
      headers: buildAdminHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ trang_thai, van_ban_thay_the }),
    })
  );
}

export async function deleteDocument(docId: string): Promise<void> {
  await handleJson(
    await fetch(apiUrl(`/api/documents/${docId}`), {
      method: 'DELETE',
      headers: buildAdminHeaders(),
    })
  );
}

export async function fetchDocumentChunks(
  docId: string,
  strategy: 'structure' | 'fixed'
): Promise<ChunkItem[]> {
  return handleJson(await fetch(apiUrl(`/api/documents/${docId}/chunks?strategy=${strategy}`)));
}

const TIMEOUT_ERROR_MESSAGE =
  'Yêu cầu quá thời gian chờ phản hồi từ máy chủ. Vui lòng thử lại hoặc tạm tắt chế độ mở rộng tra cứu trực tuyến.';

async function fetchWithTimeout(
  input: string,
  init: RequestInit,
  timeoutMs: number,
  externalSignal?: AbortSignal
): Promise<Response> {
  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => controller.abort(externalSignal?.reason);
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort(externalSignal.reason);
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  const timer = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    return await fetch(input, { ...init, signal: controller.signal });
  } catch (err) {
    if (timedOut) {
      throw new Error(TIMEOUT_ERROR_MESSAGE);
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }
}

export async function searchClauses(
  params: {
    query: string;
    linh_vuc?: string;
    loai_van_ban?: string;
    only_effective: boolean;
    top_k?: number;
  },
  signal?: AbortSignal
): Promise<SearchResponse> {
  return handleJson(
    await fetchWithTimeout(
      apiUrl('/api/search'),
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      },
      15000,
      signal
    )
  );
}

export async function sendChat(
  params: {
    query: string;
    mode: SearchMode;
    linh_vuc?: string;
    only_effective: boolean;
    enable_crag: boolean;
    top_k: number;
  },
  signal?: AbortSignal
): Promise<ChatResponse> {
  return handleJson(
    await fetchWithTimeout(
      apiUrl('/api/chat'),
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      },
      params.enable_crag ? 45000 : 35000,
      signal
    )
  );
}

export async function runCompare(
  params: {
    query: string;
    linh_vuc?: string;
    only_effective: boolean;
    top_k: number;
  },
  signal?: AbortSignal
): Promise<CompareResponse> {
  return handleJson(
    await fetchWithTimeout(
      apiUrl('/api/compare'),
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      },
      50000,
      signal
    )
  );
}

export async function fetchEvalResults(signal?: AbortSignal): Promise<EvalResultsResponse> {
  return handleJson(await fetchWithTimeout('/api/eval/results', { method: 'GET' }, 15000, signal));
}

export async function fetchSyncStatus(signal?: AbortSignal): Promise<SyncStatusResponse> {
  return handleJson(
    await fetchWithTimeout('/api/documents/sync-status', { method: 'GET' }, 15000, signal)
  );
}

export async function triggerOfficialSync(checkPortal = true): Promise<SyncRunInfo> {
  const qs = checkPortal ? '?check_portal=true' : '?check_portal=false';
  return handleJson(
    await fetchWithTimeout(
      `/api/documents/sync${qs}`,
      { method: 'POST', headers: buildAdminHeaders() },
      240000
    )
  return handleJson(
    await fetchWithTimeout(apiUrl('/api/eval/results'), { method: 'GET' }, 15000, signal)
  );
}