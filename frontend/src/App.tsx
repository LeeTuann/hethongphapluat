import { useEffect, useState } from 'react';
import { BookOpen, Moon, Scale, Sun } from 'lucide-react';
import { fetchDocuments, fetchHealth, fetchLegalDomains } from './api';
import { AnalyzeView } from './components/AnalyzeView';
import { ChatView } from './components/ChatView';
import { CompareView } from './components/CompareView';
import { DocumentsView } from './components/DocumentsView';
import { EvalDashboardView } from './components/EvalDashboardView';
import { HomeView } from './components/HomeView';
import { SearchView } from './components/SearchView';
import { DocumentInfo, HealthInfo, LegalDomainInfo } from './types';

export type TabKey = 'home' | 'search' | 'analyze' | 'chat' | 'compare' | 'eval' | 'documents';

interface NavIntent {
  query?: string;
  domain?: string;
  onlyEffective?: boolean;
  autoRun?: boolean;
  seq: number;
}

export default function App() {
  const [tab, setTab] = useState<TabKey>('home');
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [domains, setDomains] = useState<LegalDomainInfo[]>([]);
  const [apiError, setApiError] = useState('');
  const [navIntent, setNavIntent] = useState<NavIntent>({ seq: 0 });
  const [theme, setTheme] = useState<'light' | 'dark'>(() =>
    typeof document !== 'undefined' && document.documentElement.classList.contains('dark')
      ? 'dark'
      : 'light'
  );

  function toggleTheme() {
    const next = theme === 'dark' ? 'light' : 'dark';
    setTheme(next);
    document.documentElement.classList.toggle('dark', next === 'dark');
    try {
      localStorage.setItem('luatviet_theme', next);
    } catch {
      // ignore storage errors
    }
  }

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
        'Chưa kết nối được dịch vụ Backend tại http://127.0.0.1:8000. Vui lòng khởi động máy chủ trước khi tra cứu.'
      );
    }
  }

  useEffect(() => {
    void refreshAll();
  }, []);

  function navigateTo(
    target: TabKey,
    opts?: { query?: string; domain?: string; onlyEffective?: boolean; autoRun?: boolean }
  ) {
    if (opts) {
      setNavIntent((prev) => ({
        query: opts.query,
        domain: opts.domain,
        onlyEffective: opts.onlyEffective,
        autoRun: opts.autoRun,
        seq: prev.seq + 1,
      }));
    }
    setTab(target);
  }

  const navItems: Array<{ key: TabKey; label: string }> = [
    { key: 'home', label: 'Trang chủ' },
    { key: 'search', label: 'Tra cứu văn bản' },
    { key: 'analyze', label: 'Phân tích tình huống' },
    { key: 'chat', label: 'Hỏi đáp' },
    { key: 'compare', label: 'Đối chứng kỹ thuật' },
    { key: 'eval', label: 'Đánh giá' },
  ];

  const docCount = health?.document_count ?? documents.length;
  const chunkCount = health?.structure_chunk_count ?? 0;

  return (
    <div className="flex min-h-screen flex-col overflow-x-clip bg-paper text-ink transition-colors duration-150">
      <div className="h-[3px] w-full shrink-0 bg-navy-btn" />

      <header className="sticky top-0 z-30 border-b border-line bg-surface">
        <div className="mx-auto flex h-14 max-w-[1360px] items-center justify-between gap-2 px-3.5 sm:h-16 sm:gap-4 sm:px-6 lg:px-10 xl:px-12">
          <button
            type="button"
            onClick={() => setTab('home')}
            className="flex min-w-0 shrink-0 items-center gap-2.5 text-left transition hover:opacity-90 sm:gap-3"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded border border-navy text-navy sm:h-9 sm:w-9">
              <Scale className="h-4 w-4 sm:h-5 sm:w-5" strokeWidth={1.7} />
            </div>
            <div>
              <div className="font-serif text-lg font-bold leading-none tracking-tight text-navy sm:text-xl">
                Luật Việt
              </div>
              <div className="mt-0.5 hidden text-[9.5px] font-semibold uppercase tracking-[0.11em] text-ink-muted sm:block">
                Cổng tra cứu pháp luật Việt Nam
              </div>
            </div>
          </button>

          <nav className="hidden h-full items-center gap-5 xl:flex xl:gap-6">
            {navItems.map(({ key, label }) => {
              const active = tab === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTab(key)}
                  className={`inline-flex h-full items-center whitespace-nowrap border-b-2 text-[13.5px] transition ${
                    active
                      ? 'border-navy font-semibold text-navy'
                      : 'border-transparent font-medium text-ink-2 hover:border-line-strong hover:text-navy'
                  }`}
                >
                  {label}
                </button>
              );
            })}
          </nav>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              onClick={() => setTab('documents')}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded border px-2.5 py-1.5 text-xs font-medium transition sm:gap-2 sm:px-3 sm:text-[12.5px] ${
                tab === 'documents'
                  ? 'border-navy-btn bg-navy-btn text-white'
                  : 'border-line-strong bg-surface text-ink-2 hover:border-navy hover:text-navy'
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" strokeWidth={1.8} />
              <span className="whitespace-nowrap">
                <span className="hidden sm:inline">Kho văn bản</span>
                <span className="sm:hidden">Kho</span>{' '}
                <strong className="tabular-nums">({docCount})</strong>
              </span>
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label={
                theme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'
              }
              title={theme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
              className="inline-flex shrink-0 items-center gap-1.5 rounded border border-line-strong bg-surface px-2 py-1.5 text-xs font-medium text-ink-2 transition hover:border-navy hover:text-navy sm:px-2.5 sm:text-[12.5px]"
            >
              {theme === 'dark' ? (
                <>
                  <Sun className="h-3.5 w-3.5 text-brass" strokeWidth={1.9} />
                  <span className="hidden sm:inline">Sáng</span>
                </>
              ) : (
                <>
                  <Moon className="h-3.5 w-3.5" strokeWidth={1.9} />
                  <span className="hidden sm:inline">Tối</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Tablet & mobile navigation */}
        <nav className="flex gap-4 overflow-x-auto border-t border-line px-3.5 sm:gap-6 sm:px-6 lg:px-10 xl:hidden">
          {navItems.map(({ key, label }) => {
            const active = tab === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`whitespace-nowrap border-b-2 py-2.5 text-[12.5px] sm:text-[13px] ${
                  active
                    ? 'border-navy font-semibold text-navy'
                    : 'border-transparent font-medium text-ink-2'
                }`}
              >
                {label}
              </button>
            );
          })}
        </nav>
      </header>

      {apiError && (
        <div className="mx-auto mt-4 w-full max-w-[1360px] px-3.5 sm:px-6 lg:px-10 xl:px-12">
          <div className="border-l-[3px] border-burgundy bg-surface px-4 py-3 text-sm text-burgundy shadow-sm">
            {apiError}
          </div>
        </div>
      )}

      <div className="flex flex-1 flex-col">
        {tab === 'home' && (
          <HomeView
            documents={documents}
            domains={domains}
            structureChunkCount={chunkCount}
            onSearch={(query, onlyEffective) =>
              navigateTo('search', { query, onlyEffective, autoRun: true })
            }
            onOpenDomain={(domainId) =>
              navigateTo('search', { domain: domainId, query: '', autoRun: false })
            }
            onNavigate={(target) => navigateTo(target)}
          />
        )}

        {tab === 'search' && (
          <main className="mx-auto w-full max-w-[1360px] flex-1 px-3.5 py-5 sm:px-6 sm:py-7 lg:px-10 xl:px-12">
            <SearchView
              documents={documents}
              domains={domains}
              intent={navIntent}
              onAskQuestion={(query, domain) =>
                navigateTo('chat', { query, domain, autoRun: true })
              }
            />
          </main>
        )}

        {tab === 'analyze' && (
          <main className="mx-auto w-full max-w-[1360px] flex-1 px-3.5 py-5 sm:px-6 sm:py-7 lg:px-10 xl:px-12">
            <AnalyzeView domains={domains} hasDocuments={documents.length > 0} onGoToDocuments={() => setTab('documents')} />
          </main>
        )}

        {tab === 'chat' && (
          <main className="mx-auto w-full max-w-[1360px] flex-1 px-3.5 py-5 sm:px-6 sm:py-7 lg:px-10 xl:px-12">
            <ChatView
              domains={domains}
              hasDocuments={documents.length > 0}
              intent={navIntent}
              onGoToDocuments={() => setTab('documents')}
            />
          </main>
        )}

        {tab === 'compare' && (
          <main className="mx-auto w-full max-w-[1360px] flex-1 px-3.5 py-5 sm:px-6 sm:py-7 lg:px-10 xl:px-12">
            <CompareView domains={domains} />
          </main>
        )}

        {tab === 'eval' && (
          <main className="mx-auto w-full max-w-[1360px] flex-1 px-3.5 py-5 sm:px-6 sm:py-7 lg:px-10 xl:px-12">
            <EvalDashboardView />
          </main>
        )}

        {tab === 'documents' && (
          <main className="mx-auto w-full max-w-[1360px] flex-1 px-3.5 py-5 sm:px-6 sm:py-7 lg:px-10 xl:px-12">
            <DocumentsView documents={documents} domains={domains} onRefresh={refreshAll} />
          </main>
        )}
      </div>

      <footer className="mt-auto border-t border-line bg-surface">
        <div className="mx-auto flex max-w-[1360px] flex-wrap items-center justify-between gap-2 px-3.5 py-3 text-xs text-ink-muted sm:px-6 lg:px-10 xl:px-12">
          <span>
            Nội dung phục vụ tra cứu và đối chiếu căn cứ ban đầu, không thay thế ý kiến tư vấn pháp
            lý chính thức.
          </span>
          <span className="tabular-nums text-ink-2">
            Nguồn: Công báo Chính phủ · {domains.length || 6} lĩnh vực · {docCount} văn bản
            {chunkCount > 0 ? ` · ${chunkCount.toLocaleString('vi-VN')} điều khoản` : ''}
          </span>
        </div>
      </footer>
    </div>
  );
}
