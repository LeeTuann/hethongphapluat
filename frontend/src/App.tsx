import { useEffect, useState } from 'react';
import { ArrowLeftRight, FileText, MessageSquareText, Scale } from 'lucide-react';
import { fetchDocuments, fetchHealth, fetchLegalDomains } from './api';
import { ChatView } from './components/ChatView';
import { CompareView } from './components/CompareView';
import { DocumentsView } from './components/DocumentsView';
import { DocumentInfo, HealthInfo, LegalDomainInfo } from './types';

type TabKey = 'chat' | 'compare' | 'documents';

export default function App() {
  const [tab, setTab] = useState<TabKey>('chat');
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [domains, setDomains] = useState<LegalDomainInfo[]>([]);
  const [apiError, setApiError] = useState('');

  async function refreshAll() {
    try {
      const [h, docs, doms] = await Promise.all([
        fetchHealth(),
        fetchDocuments(),
        fetchLegalDomains(),
      ]);
      setHealth(h);
      setDocuments(docs);
      setDomains(doms);
      setApiError('');
    } catch {
      setApiError(
        'Chưa kết nối được Backend FastAPI tại http://127.0.0.1:8000. Hãy khởi động backend trước.'
      );
    }
  }

  useEffect(() => {
    void refreshAll();
  }, []);

  const navItems: Array<{ key: TabKey; label: string; icon: typeof MessageSquareText }> = [
    { key: 'chat', label: 'Tra cứu và Tình huống', icon: MessageSquareText },
    { key: 'compare', label: 'So sánh Naive vs Hybrid', icon: ArrowLeftRight },
    { key: 'documents', label: 'Quản trị Văn bản', icon: FileText },
  ];

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm">
              <Scale className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold text-slate-900 sm:text-lg">
                Tra cứu và Hỏi đáp Pháp luật Việt Nam (Hybrid RAG)
              </h1>
              <p className="text-xs text-slate-500">
                Structure-aware Chunking · BM25 + Vector (RRF) · Reranker · Query Decomposition
              </p>
            </div>
          </div>

          {health && (
            <div className="flex flex-wrap gap-2 text-[11px] text-slate-600">
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1">
                DB: <strong>{health.vector_backend}</strong>
              </span>
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1">
                Embed: <strong>{health.embedding_provider}</strong>
              </span>
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1">
                LLM: <strong>{health.llm_provider}</strong>
              </span>
              <span className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-1 text-blue-800">
                {health.document_count} văn bản ({health.structure_chunk_count} chunks)
              </span>
            </div>
          )}
        </div>

        <nav className="mx-auto flex max-w-7xl gap-2 overflow-x-auto px-4 sm:px-6">
          {navItems.map(({ key, label, icon: Icon }) => {
            const active = tab === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`inline-flex items-center gap-2 whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-medium transition ${
                  active
                    ? 'border-blue-600 text-blue-700'
                    : 'border-transparent text-slate-600 hover:border-slate-300 hover:text-slate-900'
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            );
          })}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {apiError && (
          <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            {apiError}
          </div>
        )}

        {tab === 'chat' && (
          <ChatView
            domains={domains}
            hasDocuments={documents.length > 0}
            onGoToDocuments={() => setTab('documents')}
          />
        )}
        {tab === 'compare' && <CompareView domains={domains} />}
        {tab === 'documents' && (
          <DocumentsView documents={documents} domains={domains} onRefresh={refreshAll} />
        )}
      </main>
    </div>
  );
}
