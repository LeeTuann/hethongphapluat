import {
  ChatResponse,
  ChunkItem,
  CompareResponse,
  DocumentInfo,
  HealthInfo,
  SearchMode,
  TrangThaiHieuLuc,
} from './types';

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
  return handleJson(await fetch('/api/health'));
}

export async function fetchDocuments(): Promise<DocumentInfo[]> {
  return handleJson(await fetch('/api/documents'));
}

export async function seedSampleDocuments(): Promise<DocumentInfo[]> {
  return handleJson(await fetch('/api/documents/seed-sample', { method: 'POST' }));
}

export async function uploadDocument(formData: FormData): Promise<DocumentInfo> {
  return handleJson(
    await fetch('/api/documents/upload', {
      method: 'POST',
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
    await fetch(`/api/documents/${docId}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ trang_thai, van_ban_thay_the }),
    })
  );
}

export async function deleteDocument(docId: string): Promise<void> {
  await handleJson(await fetch(`/api/documents/${docId}`, { method: 'DELETE' }));
}

export async function fetchDocumentChunks(
  docId: string,
  strategy: 'structure' | 'fixed'
): Promise<ChunkItem[]> {
  return handleJson(await fetch(`/api/documents/${docId}/chunks?strategy=${strategy}`));
}

export async function sendChat(params: {
  query: string;
  mode: SearchMode;
  only_effective: boolean;
  enable_crag: boolean;
  top_k: number;
}): Promise<ChatResponse> {
  return handleJson(
    await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    })
  );
}

export async function runCompare(params: {
  query: string;
  only_effective: boolean;
  top_k: number;
}): Promise<CompareResponse> {
  return handleJson(
    await fetch('/api/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    })
  );
}
