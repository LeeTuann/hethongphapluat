import { useEffect, useState } from 'react';
import canPhapLyIcon from './assets/can-phap-ly.svg';
import sachMoIcon from './assets/sach-mo.svg';
import { fetchDocuments, fetchHealth } from './api';
import { ChatView } from './components/ChatView';
import { CompareView } from './components/CompareView';
import { DocumentsView } from './components/DocumentsView';
import { HomeView, NavTab } from './components/HomeView';
import { LibraryView } from './components/LibraryView';
import { ScenarioView } from './components/ScenarioView';
import { SearchView } from './components/SearchView';
import { Citation, DocumentInfo, HealthInfo } from './types';

export default function App() {
  const [tab, setTab] = useState<NavTab>('home');
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [apiError, setApiError] = useState('');

  // Cross-screen navigation state
  const [searchSeed, setSearchSeed] = useState<{
    query: string;
    domain: string;
    onlyEffective: boolean;
  }>({ query: '', domain: 'all', onlyEffective: true });

  const [chatSeed, setChatSeed] = useState<{
    query: string;
    citations?: Citation[];
    answer?: string;
  } | null>(null);

  async function refreshAll() {
    try {
      const [h, docs] = await Promise.all([fetchHealth(), fetchDocuments()]);
      setHealth(h);
      setDocuments(docs);
      setApiError('');
    } catch {
      setApiError(
        'Chưa kết nối được Backend FastAPI tại http://127.0.0.1:8000. Giao diện đang hiển thị dữ liệu minh họa.'
      );
    }
  }

  useEffect(() => {
    void refreshAll();
  }, []);

  function handleNavigate(
    nextTab: NavTab,
    options?: { query?: string; domain?: string; onlyEffective?: boolean }
  ) {
    if (nextTab === 'search' && options) {
      setSearchSeed({
        query: options.query ?? '',
        domain: options.domain ?? 'all',
        onlyEffective: options.onlyEffective ?? true,
      });
    }
    setTab(nextTab);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  const navItems: Array<{ key: NavTab; label: string }> = [
    { key: 'home', label: 'Trang chủ' },
    { key: 'search', label: 'Tra cứu văn bản' },
    { key: 'scenario', label: 'Phân tích tình huống' },
    { key: 'chat', label: 'Hỏi đáp' },
    { key: 'compare', label: 'Đối chứng kỹ thuật' },
  ];

  const docCountDisplay = documents.length > 0 ? documents.length : 21;
  const chunkCountDisplay =
    health && health.structure_chunk_count > 0
      ? health.structure_chunk_count.toLocaleString('vi-VN')
      : '9.885';

  return (
    <div className="flex min-h-screen flex-col bg-[#f7f8f3] text-[#19191c]">
      {/* Top navigation */}
      <header className="sticky top-0 z-40 bg-white">
        <div className="h-[3px] w-full bg-[#1c2c4e]" />
        <div className="mx-auto flex h-[65px] max-w-[1440px] items-center justify-between gap-4 px-6 lg:px-16">
          {/* Brand */}
          <button
            type="button"
            onClick={() => handleNavigate('home')}
            className="flex items-center gap-3 text-left"
          >
            <div className="flex size-[34px] shrink-0 items-center justify-center rounded-[4px] border-[1.5px] border-[#1c2c4e]">
              <img src={canPhapLyIcon} alt="" className="size-5" />
            </div>
            <div>
              <p className="font-serif-legal text-[19px] font-bold leading-6 text-[#1c2c4e]">
                Luật Việt
              </p>
              <p className="text-[9px] font-semibold uppercase tracking-[0.12em] text-[#626975]">
                CỔNG TRA CỨU PHÁP LUẬT VIỆT NAM
              </p>
            </div>
          </button>

          {/* Center nav */}
          <nav className="hidden h-full items-center gap-[26px] md:flex">
            {navItems.map((item) => {
              const active = tab === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => handleNavigate(item.key)}
                  className={`flex h-full flex-col justify-between pt-[22px] text-[13px] font-semibold whitespace-nowrap transition ${
                    active ? 'text-[#1c2c4e]' : 'text-[#373e49] hover:text-[#1c2c4e]'
                  }`}
                >
                  <span>{item.label}</span>
                  <span
                    className={`h-[2px] w-full ${
                      active ? 'bg-[#1c2c4e]' : 'bg-transparent'
                    }`}
                  />
                </button>
              );
            })}
          </nav>

          {/* Right action: Kho văn bản */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => handleNavigate('library')}
              className={`inline-flex items-center gap-2 rounded-[4px] px-3 py-1.5 text-[12px] font-semibold transition ${
                tab === 'library' || tab === 'admin'
                  ? 'border-[1.5px] border-[#1c2c4e] bg-[#f7f8f3] text-[#1c2c4e]'
                  : 'border border-[#cbcabf] bg-white text-[#373e49] hover:border-[#1c2c4e]'
              }`}
            >
              <img src={sachMoIcon} alt="" className="size-3.5" />
              <span>Kho văn bản</span>
              <span className="text-[#1c2c4e]">({docCountDisplay})</span>
            </button>
          </div>
        </div>

        {/* Mobile nav */}
        <div className="flex gap-4 overflow-x-auto border-t border-[#e1e2da] px-6 py-2 md:hidden">
          {navItems.map((item) => {
            const active = tab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => handleNavigate(item.key)}
                className={`whitespace-nowrap text-[12px] font-semibold ${
                  active ? 'text-[#1c2c4e] underline' : 'text-[#535d69]'
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>
        <div className="h-px w-full bg-[#e1e2da]" />
      </header>

      {/* Non-blocking backend notice */}
      {apiError && (
        <div className="border-b border-[#e4c8c6] bg-[#fdf8f0] px-6 py-2 text-[11px] text-[#80571e] lg:px-16">
          <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-2">
            <span>{apiError}</span>
            <button
              type="button"
              onClick={() => void refreshAll()}
              className="font-semibold underline hover:text-[#1c2c4e]"
            >
              Thử kết nối lại
            </button>
          </div>
        </div>
      )}

      {/* Main content */}
      <main className="flex-1">
        {tab === 'home' && (
          <HomeView
            documents={documents}
            chunkCount={health?.structure_chunk_count ?? 0}
            onNavigate={handleNavigate}
          />
        )}
        {tab === 'search' && (
          <SearchView
            documents={documents}
            initialQuery={searchSeed.query}
            initialDomain={searchSeed.domain}
            initialOnlyEffective={searchSeed.onlyEffective}
            onOpenInChat={(q) => {
              setChatSeed({ query: q });
              setTab('chat');
            }}
          />
        )}
        {tab === 'scenario' && (
          <ScenarioView
            onViewCitationInChat={(q, citations, answer) => {
              setChatSeed({ query: q, citations, answer });
              setTab('chat');
            }}
          />
        )}
        {tab === 'chat' && (
          <ChatView
            hasDocuments={documents.length > 0}
            seed={chatSeed}
            onGoToDocuments={() => handleNavigate('admin')}
          />
        )}
        {tab === 'compare' && <CompareView />}
        {tab === 'library' && (
          <LibraryView
            documents={documents}
            onGoToAdmin={() => handleNavigate('admin')}
          />
        )}
        {tab === 'admin' && (
          <DocumentsView
            documents={documents}
            onRefresh={refreshAll}
            onGoToLibrary={() => handleNavigate('library')}
          />
        )}
      </main>

      {/* Footer */}
      <footer className="bg-white">
        <div className="h-px w-full bg-[#e1e2da]" />
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 px-6 py-3.5 text-[11px] text-[#626975] lg:px-16">
          <p>
            Nội dung phục vụ tra cứu và đối chiếu căn cứ ban đầu, không thay thế ý kiến tư vấn
            pháp lý chính thức.
          </p>
          <p>
            Nguồn: Công báo Chính phủ · 6 lĩnh vực · {docCountDisplay} văn bản ·{' '}
            {chunkCountDisplay} điều khoản
          </p>
        </div>
      </footer>
    </div>
  );
}
