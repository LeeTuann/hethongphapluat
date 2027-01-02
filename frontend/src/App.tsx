import { useEffect, useState } from 'react';
import { Moon, Sun } from 'lucide-react';
import canPhapLyIcon from './assets/can-phap-ly.svg';
import sachMoIcon from './assets/sach-mo.svg';
import { fetchDocuments, fetchHealth, fetchLegalDomains } from './api';
import { ChatView } from './components/ChatView';
import { CompareView } from './components/CompareView';
import { DocumentsView } from './components/DocumentsView';
import { EvalDashboardView } from './components/EvalDashboardView';
import { HomeView } from './components/HomeView';
import { HomeView, NavTab } from './components/HomeView';
import { LibraryView } from './components/LibraryView';
import { ScenarioView } from './components/ScenarioView';
import { SearchView } from './components/SearchView';
import { Citation, DocumentInfo, HealthInfo, LegalDomainInfo } from './types';

export type TabKey = 'home' | 'search' | 'analyze' | 'chat' | 'compare' | 'eval' | 'documents';

interface NavIntent {
interface SearchIntent {
  query?: string;
  domain?: string;
  onlyEffective?: boolean;
  autoRun?: boolean;
  seq: number;
}

interface ChatIntent {
  query?: string;
  domain?: string;
  citations?: Citation[];
  answer?: string;
  autoRun?: boolean;
  seq: number;
}

export default function App() {
  const [tab, setTab] = useState<NavTab>('home');
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [domains, setDomains] = useState<LegalDomainInfo[]>([]);
  const [apiError, setApiError] = useState('');
  const [searchIntent, setSearchIntent] = useState<SearchIntent>({ seq: 0 });
  const [chatIntent, setChatIntent] = useState<ChatIntent>({ seq: 0 });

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
    target: NavTab,
    opts?: {
      query?: string;
      domain?: string;
      onlyEffective?: boolean;
      autoRun?: boolean;
      citations?: Citation[];
      answer?: string;
    }
  ) {
    if (target === 'search' && opts) {
      setSearchIntent((prev) => ({
        query: opts.query,
        domain: opts.domain,
        onlyEffective: opts.onlyEffective,
        autoRun: opts.autoRun,
        seq: prev.seq + 1,
      }));
    } else if (target === 'chat' && opts) {
      setChatIntent((prev) => ({
        query: opts.query,
        domain: opts.domain,
        citations: opts.citations,
        answer: opts.answer,
        autoRun: opts.autoRun,
        seq: prev.seq + 1,
      }));
    }
    setTab(target);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  const navItems: Array<{ key: NavTab; label: string }> = [
    { key: 'home', label: 'Trang chủ' },
    { key: 'search', label: 'Tra cứu văn bản' },
    { key: 'scenario', label: 'Phân tích tình huống' },
    { key: 'chat', label: 'Hỏi đáp' },
    { key: 'compare', label: 'Đối chứng kỹ thuật' },
    { key: 'eval', label: 'Đánh giá' },
  ];

  const docCount = health?.document_count ?? documents.length;
  const chunkCount = health?.structure_chunk_count ?? 0;

  return (
    <div className="flex min-h-screen flex-col overflow-x-clip bg-paper text-ink transition-colors duration-150">
      {/* Top Figma sticky header */}
      <header className="sticky top-0 z-40 border-b border-line bg-surface">
        <div className="h-[3px] w-full bg-navy-btn" />
        <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between gap-2 px-3.5 sm:h-[64px] sm:gap-4 sm:px-6 lg:px-10 xl:px-12">
          {/* Brand */}
          <button
            type="button"
            onClick={() => navigateTo('home')}
            className="flex min-w-0 shrink-0 items-center gap-2.5 text-left transition hover:opacity-90 sm:gap-3"
          >
            <div className="flex size-8 shrink-0 items-center justify-center rounded-[4px] border-[1.5px] border-navy sm:size-[34px]">
              <img
                src={canPhapLyIcon}
                alt=""
                className="size-[18px] dark:brightness-0 dark:invert sm:size-5"
              />
            </div>
            <div>
              <p className="font-serif-legal text-lg font-bold leading-5 text-navy sm:text-[19px] sm:leading-6">
                Luật Việt
              </p>
              <p className="hidden text-[9px] font-semibold uppercase tracking-[0.12em] text-ink-muted sm:block">
                Cổng tra cứu pháp luật Việt Nam
              </p>
            </div>
          </button>

          <nav className="hidden h-full items-center gap-5 xl:flex xl:gap-6">
            {navItems.map(({ key, label }) => {
              const active = tab === key;
          {/* Desktop nav (xl+ so narrow laptops never clip right buttons) */}
          <nav className="hidden h-full items-center gap-5 xl:flex xl:gap-6">
            {navItems.map((item) => {
              const active = tab === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => navigateTo(item.key)}
                  className={`inline-flex h-full items-center whitespace-nowrap border-b-2 text-[13px] font-semibold transition ${
                    active
                      ? 'border-navy text-navy'
                      : 'border-transparent text-ink-2 hover:border-line-strong hover:text-navy'
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>

          {/* Top-right actions: Kho văn bản + Theme toggle */}
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              onClick={() => navigateTo('library')}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-[4px] border px-2.5 py-1.5 text-xs font-semibold transition sm:gap-2 sm:px-3 sm:text-[12.5px] ${
                tab === 'library' || tab === 'admin'
                  ? 'border-navy-btn bg-navy-btn text-white'
                  : 'border-line-strong bg-surface text-ink-2 hover:border-navy hover:text-navy'
              }`}
            >
              <img
                src={sachMoIcon}
                alt=""
                className={`size-3.5 ${
                  tab === 'library' || tab === 'admin'
                    ? 'brightness-0 invert'
                    : 'dark:brightness-0 dark:invert'
                }`}
              />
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
              className="inline-flex shrink-0 items-center gap-1.5 rounded-[4px] border border-line-strong bg-surface px-2 py-1.5 text-xs font-semibold text-ink-2 transition hover:border-navy hover:text-navy sm:px-2.5 sm:text-[12.5px]"
            >
              {theme === 'dark' ? (
                <>
                  <Sun className="size-3.5 text-brass" strokeWidth={1.9} />
                  <span className="hidden sm:inline">Sáng</span>
                </>
              ) : (
                <>
                  <Moon className="size-3.5" strokeWidth={1.9} />
                  <span className="hidden sm:inline">Tối</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Tablet & mobile scrollable nav */}
        <nav className="flex gap-4 overflow-x-auto border-t border-line px-3.5 sm:gap-6 sm:px-6 lg:px-10 xl:hidden">
          {navItems.map((item) => {
            const active = tab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => navigateTo(item.key)}
                className={`whitespace-nowrap border-b-2 py-2.5 text-[12.5px] font-semibold sm:text-[13px] ${
                  active ? 'border-navy text-navy' : 'border-transparent text-ink-2'
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>
      </header>

      {/* Non-blocking backend notice */}
      {apiError && (
        <div className="border-b border-burgundy/30 bg-surface-warm px-3.5 py-2 text-xs text-burgundy sm:px-6 lg:px-10 xl:px-12">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2">
            <span>{apiError}</span>
            <button
              type="button"
              onClick={() => void refreshAll()}
              className="font-semibold underline hover:text-navy"
            >
              Thử kết nối lại
            </button>
          </div>
        </div>
      )}

      {/* Main 8-screen content */}
      <main className="flex flex-1 flex-col">
        {tab === 'home' && (
          <HomeView
            documents={documents}
            domains={domains}
            chunkCount={chunkCount}
            onNavigate={navigateTo}
          />
        )}
        {tab === 'search' && (
          <SearchView
            documents={documents}
            domains={domains}
            intent={searchIntent}
            onAskQuestion={(q, domain) => navigateTo('chat', { query: q, domain, autoRun: true })}
          />
        )}
        {tab === 'scenario' && (
          <ScenarioView
            domains={domains}
            hasDocuments={documents.length > 0}
            onGoToDocuments={() => navigateTo('admin')}
            onViewCitationInChat={(q, domain, citations, answer) =>
              navigateTo('chat', { query: q, domain, citations, answer, autoRun: false })
            }
          />
        )}
        {tab === 'chat' && (
          <ChatView
            domains={domains}
            hasDocuments={documents.length > 0}
            intent={chatIntent}
            onGoToDocuments={() => navigateTo('admin')}
          />
        )}
        {tab === 'compare' && <CompareView domains={domains} />}
        {tab === 'eval' && <EvalDashboardView />}
        {tab === 'library' && (
          <LibraryView
            documents={documents}
            domains={domains}
            onGoToAdmin={() => navigateTo('admin')}
          />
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
        {tab === 'admin' && (
          <DocumentsView
            documents={documents}
            domains={domains}
            onRefresh={refreshAll}
            onGoToLibrary={() => navigateTo('library')}
          />
        )}
      </main>

      {/* Footer */}
      <footer className="mt-auto border-t border-line bg-surface">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 px-3.5 py-3.5 text-[11.5px] text-ink-muted sm:px-6 lg:px-10 xl:px-12">
          <p>
            Nội dung phục vụ tra cứu và đối chiếu căn cứ ban đầu, không thay thế ý kiến tư vấn pháp
            lý chính thức.
          </p>
          <p className="tabular-nums text-ink-2">
            Nguồn: Công báo Chính phủ · {domains.length || 6} lĩnh vực · {docCount} văn bản
            {chunkCount > 0 ? ` · ${chunkCount.toLocaleString('vi-VN')} điều khoản` : ''}
          </p>
        </div>
      </footer>
    </div>
  );
}
