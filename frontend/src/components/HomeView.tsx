import { useState } from 'react';
import kinhLupIcon from '../assets/kinh-lup.svg';
import checkboxCheckedIcon from '../assets/checkbox-checked.svg';
import checkboxUncheckedIcon from '../assets/checkbox-unchecked.svg';
import {
  getDomainLabel,
  LEGAL_DOMAINS,
  SAMPLE_PREVIEW_DOCS,
  STATUS_BADGE_MAP,
} from '../constants/legalCatalog';
import { DocumentInfo } from '../types';

export type NavTab =
  | 'home'
  | 'search'
  | 'scenario'
  | 'chat'
  | 'compare'
  | 'library'
  | 'admin';

interface HomeViewProps {
  documents: DocumentInfo[];
  chunkCount: number;
  onNavigate: (tab: NavTab, options?: { query?: string; domain?: string; onlyEffective?: boolean }) => void;
}

const POPULAR_QUERIES = [
  'Nghị định 168/2024',
  'Hợp đồng lao động',
  'Tách thửa đất',
  'Thời hiệu khởi kiện',
];

export function HomeView({ documents, chunkCount, onNavigate }: HomeViewProps) {
  const [query, setQuery] = useState('');
  const [onlyEffective, setOnlyEffective] = useState(true);

  const previewDocs = documents.length > 0 ? documents.slice(0, 3) : SAMPLE_PREVIEW_DOCS;
  const totalDocsDisplay = documents.length > 0 ? documents.length : 21;
  const totalClausesDisplay =
    chunkCount > 0 ? chunkCount.toLocaleString('vi-VN') : '9.885';

  function handleSearch(e?: React.FormEvent) {
    e?.preventDefault();
    onNavigate('search', { query: query.trim(), onlyEffective });
  }

  return (
    <div className="flex flex-col">
      {/* Hero section */}
      <section className="bg-[#1b2a4a] text-white">
        <div className="mx-auto grid max-w-[1440px] gap-10 px-6 py-10 lg:grid-cols-[1fr_542px] lg:gap-14 lg:px-16">
          {/* Left hero search */}
          <div className="flex flex-col justify-center gap-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#d9a441]">
              CƠ SỞ DỮ LIỆU PHÁP LUẬT VIỆT NAM · CẬP NHẬT 2025-2026
            </p>
            <h1 className="font-serif-legal text-[34px] font-bold leading-[42px] text-white sm:text-[42px] sm:leading-[51px]">
              Tra cứu quy định pháp luật
              <br />
              từ nguồn có thể đối chiếu
            </h1>
            <p className="max-w-[680px] text-[14px] leading-[23px] text-[#d5dae5]">
              Tìm kiếm theo số hiệu, điều khoản hoặc diễn đạt đời thường. Mỗi nhận định đều
              dẫn chiếu trực tiếp đến Điều, Khoản gốc và tình trạng hiệu lực hiện hành.
            </p>

            <form
              onSubmit={handleSearch}
              className="mt-1 flex flex-wrap items-center gap-2.5 rounded-[8px] border border-[#dcded4] bg-white px-2.5 py-1.5 sm:flex-nowrap"
            >
              <img src={kinhLupIcon} alt="" className="ml-1 h-4 w-4 shrink-0" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Nhập số hiệu (168/2024/NĐ-CP), từ khóa hoặc tình huống cần tra..."
                className="min-w-0 flex-1 bg-transparent py-2 text-[13px] text-[#19191c] placeholder-[#69727c] focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setOnlyEffective((v) => !v)}
                className="flex shrink-0 items-center gap-1.5 px-1.5 py-1 text-[11px] text-[#535d69] hover:text-[#1c2c4e]"
              >
                <img
                  src={onlyEffective ? checkboxCheckedIcon : checkboxUncheckedIcon}
                  alt=""
                  className="h-3.5 w-3.5"
                />
                <span>Chỉ còn hiệu lực</span>
              </button>
              <button
                type="submit"
                className="shrink-0 rounded-[4px] bg-[#1c2c4e] px-[19px] py-[9px] text-[13px] font-semibold text-white transition hover:bg-[#253a66]"
              >
                Tra cứu
              </button>
            </form>

            <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px]">
              <span className="text-[#aab3c5]">Tra cứu nhiều:</span>
              {POPULAR_QUERIES.map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => onNavigate('search', { query: item, onlyEffective })}
                  className="rounded-[5px] border border-[#4a5877] bg-[#2a3a5c] px-2.5 py-1 text-[11px] text-white transition hover:border-[#d9a441] hover:text-[#d9a441]"
                >
                  {item}
                </button>
              ))}
            </div>
          </div>

          {/* Right recent documents card */}
          <div className="rounded-[12px] bg-white px-[22px] py-4 text-[#19191c] shadow-sm">
            <div className="flex items-center justify-between pb-3">
              <h2 className="font-serif-legal text-[16px] font-bold text-[#1c2c4e]">
                Văn bản mới trong kho
              </h2>
              <button
                type="button"
                onClick={() => onNavigate('library')}
                className="text-[11px] font-semibold text-[#a9761f] hover:underline"
              >
                Xem tất cả {totalDocsDisplay} văn bản
              </button>
            </div>

            <div className="divide-y divide-[#dcded4] border-t border-[#dcded4]">
              {previewDocs.map((doc) => {
                const badge =
                  STATUS_BADGE_MAP[doc.trang_thai] || STATUS_BADGE_MAP.con_hieu_luc;
                return (
                  <button
                    key={doc.doc_id}
                    type="button"
                    onClick={() => onNavigate('library')}
                    className="flex w-full flex-col gap-1 py-3 text-left transition hover:bg-[#f7f8f3]/70"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-bold text-[#1c2c4e]">
                        {doc.so_hieu}
                      </span>
                      <span
                        className={`inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.bg} ${badge.text}`}
                      >
                        <span>{badge.dot}</span>
                        <span>{badge.label}</span>
                      </span>
                    </div>
                    <p className="line-clamp-1 text-[12px] font-semibold text-[#19191c]">
                      {doc.ten_van_ban}
                    </p>
                    <p className="text-[11px] text-[#69727c]">
                      Lĩnh vực: {getDomainLabel(doc.linh_vuc)}
                      {doc.ngay_hieu_luc ? ` · Hiệu lực: ${doc.ngay_hieu_luc}` : ''}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* 6 legal domains */}
      <section className="mx-auto w-full max-w-[1440px] px-6 py-6 lg:px-16">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#c9c8be] pb-3">
          <h2 className="font-serif-legal text-[20px] font-bold text-[#19191c]">
            Danh mục 6 lĩnh vực pháp luật
          </h2>
          <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#69727c]">
            {totalDocsDisplay} VĂN BẢN · {totalClausesDisplay} ĐIỀU KHOẢN
          </p>
        </div>

        <div className="mt-3.5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-6">
          {LEGAL_DOMAINS.map((domain) => {
            const realCount = documents.filter((d) => d.linh_vuc === domain.key).length;
            const displayCount = documents.length > 0 ? realCount : domain.sampleCount;
            return (
              <button
                key={domain.key}
                type="button"
                onClick={() => onNavigate('search', { domain: domain.key })}
                className="flex min-h-[104px] flex-col justify-between rounded-[8px] border border-[#e4e1d8] bg-white px-4 py-3 text-left transition hover:border-[#1c2c4e] hover:shadow-sm"
              >
                <div className="flex w-full items-center justify-between">
                  <span className="font-serif-legal text-[12px] font-bold text-[#a9761f]">
                    {domain.code}
                  </span>
                  <span className="text-[10px] text-[#69727c]">{displayCount} văn bản</span>
                </div>
                <div className="mt-1.5">
                  <p className="text-[12px] font-bold text-[#1c2c4e]">{domain.name}</p>
                  <p className="mt-1 text-[11px] leading-4 text-[#535d69]">
                    {domain.description}
                  </p>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* 3 ways to use */}
      <section className="mx-auto w-full max-w-[1440px] px-6 pb-8 lg:px-16">
        <div className="grid gap-6 md:grid-cols-3">
          <div className="flex flex-col justify-between rounded-[8px] border border-[#e4e1d8] bg-white p-5">
            <div>
              <h3 className="font-serif-legal text-[16px] font-bold text-[#19191c]">
                Tra cứu văn bản và điều khoản
              </h3>
              <p className="mt-2 text-[12px] leading-[19px] text-[#535d69]">
                Tìm chính xác theo số hiệu hoặc nội dung cần quan tâm; lọc nhanh theo lĩnh
                vực, loại văn bản và tình trạng hiệu lực.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('search')}
              className="mt-4 w-fit text-[12px] font-semibold text-[#a9761f] hover:underline"
            >
              Mở mục Tra cứu →
            </button>
          </div>

          <div className="flex flex-col justify-between rounded-[8px] border border-[#e4e1d8] bg-white p-5">
            <div>
              <h3 className="font-serif-legal text-[16px] font-bold text-[#19191c]">
                Phân tích tình huống nhiều hành vi
              </h3>
              <p className="mt-2 text-[12px] leading-[19px] text-[#535d69]">
                Mô tả vụ việc thực tế để bóc tách từng vấn đề pháp lý, đối chiếu khung xử lý
                và lập danh mục văn bản viện dẫn.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('scenario')}
              className="mt-4 w-fit text-[12px] font-semibold text-[#a9761f] hover:underline"
            >
              Lập phiếu phân tích →
            </button>
          </div>

          <div className="flex flex-col justify-between rounded-[8px] border border-[#e4e1d8] bg-white p-5">
            <div>
              <h3 className="font-serif-legal text-[16px] font-bold text-[#19191c]">
                Hỏi đáp kèm nguyên văn gốc
              </h3>
              <p className="mt-2 text-[12px] leading-[19px] text-[#535d69]">
                Đọc lời giải thích ngắn gọn bên cạnh trang nguyên văn điều luật, có đánh dấu
                đoạn then chốt và liên kết Công báo Chính phủ.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('chat')}
              className="mt-4 w-fit text-[12px] font-semibold text-[#a9761f] hover:underline"
            >
              Đặt câu hỏi tra cứu →
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
