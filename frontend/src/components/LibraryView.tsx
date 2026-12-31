import { useState } from 'react';
import kinhLupIcon from '../assets/kinh-lup.svg';
import { getDomainLabel, LEGAL_DOMAINS, STATUS_BADGE_MAP } from '../constants/legalCatalog';
import { DocumentInfo, TrangThaiHieuLuc } from '../types';
import { PageHeader } from './PageHeader';

interface LibraryViewProps {
  documents: DocumentInfo[];
  onGoToAdmin: () => void;
}

const SAMPLE_LIBRARY_DOCS = [
  {
    doc_id: 'lib-1',
    so_hieu: '238/2026/NĐ-CP',
    ten_van_ban: 'Nghị định sửa đổi quy định xử phạt VPHC giao thông đường bộ',
    linh_vuc: 'giao_thong',
    loai_van_ban: 'Nghị định',
    trang_thai: 'con_hieu_luc' as TrangThaiHieuLuc,
  },
  {
    doc_id: 'lib-2',
    so_hieu: '168/2024/NĐ-CP',
    ten_van_ban: 'Nghị định xử phạt VPHC về trật tự, an toàn giao thông đường bộ',
    linh_vuc: 'giao_thong',
    loai_van_ban: 'Nghị định',
    trang_thai: 'con_hieu_luc' as TrangThaiHieuLuc,
  },
  {
    doc_id: 'lib-3',
    so_hieu: '18/VBHN-VPQH',
    ten_van_ban: 'Bộ luật Lao động (Văn bản hợp nhất 2026)',
    linh_vuc: 'kinh_te_lao_dong',
    loai_van_ban: 'Bộ luật',
    trang_thai: 'con_hieu_luc' as TrangThaiHieuLuc,
  },
  {
    doc_id: 'lib-4',
    so_hieu: '171/2026/VBHN-LQ-VPQH',
    ten_van_ban: 'Luật Xử lý vi phạm hành chính (Văn bản hợp nhất)',
    linh_vuc: 'hanh_chinh',
    loai_van_ban: 'Luật',
    trang_thai: 'con_hieu_luc' as TrangThaiHieuLuc,
  },
  {
    doc_id: 'lib-5',
    so_hieu: '100/2019/NĐ-CP',
    ten_van_ban: 'Nghị định 100/2019/NĐ-CP',
    linh_vuc: 'giao_thong',
    loai_van_ban: 'Nghị định',
    trang_thai: 'het_hieu_luc' as TrangThaiHieuLuc,
  },
];

export function LibraryView({ documents, onGoToAdmin }: LibraryViewProps) {
  const [search, setSearch] = useState('');
  const [selectedDomain, setSelectedDomain] = useState('all');
  const [effectFilter, setEffectFilter] = useState<'con_hieu_luc' | 'bao_gom_sua_doi' | 'all'>(
    'all'
  );
  const [docType, setDocType] = useState('all');

  const sourceList = documents.length > 0 ? documents : SAMPLE_LIBRARY_DOCS;
  const totalCount = documents.length > 0 ? documents.length : 21;

  const filtered = sourceList.filter((doc) => {
    if (selectedDomain !== 'all' && doc.linh_vuc !== selectedDomain) return false;
    if (docType !== 'all' && doc.loai_van_ban !== docType) return false;
    if (effectFilter === 'con_hieu_luc' && doc.trang_thai !== 'con_hieu_luc') return false;
    if (effectFilter === 'bao_gom_sua_doi' && doc.trang_thai === 'het_hieu_luc') return false;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return (
        doc.so_hieu.toLowerCase().includes(q) ||
        doc.ten_van_ban.toLowerCase().includes(q)
      );
    }
    return true;
  });

  const docTypes = Array.from(new Set(sourceList.map((d) => d.loai_van_ban).filter(Boolean)));

  return (
    <div className="flex flex-col">
      <PageHeader
        eyebrow="KHO VĂN BẢN · CƠ SỞ DỮ LIỆU"
        title="Kho văn bản pháp luật"
        description={`${totalCount} văn bản thuộc 6 lĩnh vực, kèm tình trạng hiệu lực và nguồn công bố.`}
        action={
          <button
            type="button"
            onClick={onGoToAdmin}
            className="rounded-[4px] border border-[#d9a441] bg-[#2a3a5c] px-4 py-2 text-[12px] font-semibold text-white transition hover:bg-[#d9a441] hover:text-[#1b2a4a]"
          >
            Quản trị tài liệu →
          </button>
        }
      />

      <div className="mx-auto w-full max-w-[1440px] px-6 py-6 lg:px-16">
        <div className="flex items-center gap-2.5 rounded-[4px] border border-[#cbcabf] bg-white py-1.5 pl-4 pr-1.5">
          <img src={kinhLupIcon} alt="" className="h-4 w-4 shrink-0" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Lọc theo số hiệu hoặc tên văn bản..."
            className="min-w-0 flex-1 bg-transparent py-1.5 text-[14px] text-[#19191c] placeholder-[#69727c] focus:outline-none"
          />
          <button
            type="button"
            className="rounded-[4px] bg-[#1c2c4e] px-[19px] py-[9px] text-[13px] font-semibold text-white"
          >
            Tìm kiếm
          </button>
        </div>

        <div className="mt-5 grid gap-6 lg:grid-cols-[252px_1fr]">
          {/* Sidebar */}
          <aside className="h-fit rounded-[12px] border border-[#e4e1d8] bg-white p-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#69727c]">
              LĨNH VỰC PHÁP LUẬT
            </p>
            <div className="mt-2.5 space-y-1">
              <button
                type="button"
                onClick={() => setSelectedDomain('all')}
                className={`flex w-full items-center justify-between rounded-[4px] px-2 py-1 text-left text-[12px] ${
                  selectedDomain === 'all'
                    ? 'bg-[#edf0f5] font-semibold text-[#1c2c4e]'
                    : 'text-[#535d69] hover:bg-[#f7f8f3]'
                }`}
              >
                <span>Tất cả lĩnh vực</span>
                <span className="text-[11px] text-[#69727c]">{totalCount}</span>
              </button>
              {LEGAL_DOMAINS.map((dom) => {
                const count =
                  documents.length > 0
                    ? documents.filter((d) => d.linh_vuc === dom.key).length
                    : dom.sampleCount;
                const active = selectedDomain === dom.key;
                return (
                  <button
                    key={dom.key}
                    type="button"
                    onClick={() => setSelectedDomain(dom.key)}
                    className={`flex w-full items-center justify-between rounded-[4px] px-2 py-1 text-left text-[12px] ${
                      active
                        ? 'bg-[#edf0f5] font-semibold text-[#1c2c4e]'
                        : 'text-[#535d69] hover:bg-[#f7f8f3]'
                    }`}
                  >
                    <span>{dom.name}</span>
                    <span className="text-[11px] text-[#69727c]">{count}</span>
                  </button>
                );
              })}
            </div>

            <div className="mt-5">
              <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#69727c]">
                TÌNH TRẠNG HIỆU LỰC
              </p>
              <div className="mt-2 space-y-2 text-[12px]">
                {[
                  { value: 'con_hieu_luc', label: 'Chỉ văn bản còn hiệu lực' },
                  { value: 'bao_gom_sua_doi', label: 'Bao gồm văn bản đã sửa đổi' },
                  { value: 'all', label: 'Tất cả (kể cả hết hiệu lực)' },
                ].map((opt) => {
                  const active = effectFilter === opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() =>
                        setEffectFilter(
                          opt.value as 'con_hieu_luc' | 'bao_gom_sua_doi' | 'all'
                        )
                      }
                      className={`flex w-full items-center gap-2 text-left ${
                        active ? 'font-semibold text-[#1c2c4e]' : 'text-[#535d69]'
                      }`}
                    >
                      <span>{active ? '◉' : '○'}</span>
                      <span>{opt.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="mt-5">
              <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#69727c]">
                LOẠI VĂN BẢN
              </p>
              <select
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
                className="mt-2 w-full rounded-[4px] border border-[#cbcabf] bg-white px-2.5 py-2 text-[12px] text-[#19191c] focus:border-[#1c2c4e] focus:outline-none"
              >
                <option value="all">Tất cả loại văn bản</option>
                {docTypes.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={() => {
                setSearch('');
                setSelectedDomain('all');
                setEffectFilter('all');
                setDocType('all');
              }}
              className="mt-5 text-[12px] text-[#69727c] underline hover:text-[#1c2c4e]"
            >
              Xóa toàn bộ bộ lọc
            </button>
          </aside>

          {/* Document table */}
          <div className="rounded-[12px] border border-[#e4e1d8] bg-white px-6 py-4">
            <p className="text-[11px] text-[#69727c]">
              Đang hiển thị {filtered.length} văn bản
              {documents.length === 0 ? ' tiêu biểu trên tổng số 21' : ''}
            </p>

            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-[12px]">
                <thead>
                  <tr className="border-b border-[#e4e1d8] text-[10px] font-bold uppercase text-[#656e78]">
                    <th className="py-2.5 pr-4">SỐ HIỆU</th>
                    <th className="py-2.5 pr-4">TÊN VĂN BẢN</th>
                    <th className="py-2.5 pr-4">LĨNH VỰC</th>
                    <th className="py-2.5 text-right">HIỆU LỰC</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e4e1d8]">
                  {filtered.map((doc) => {
                    const badge =
                      STATUS_BADGE_MAP[doc.trang_thai] || STATUS_BADGE_MAP.con_hieu_luc;
                    return (
                      <tr key={doc.doc_id} className="hover:bg-[#f7f8f3]/60">
                        <td className="whitespace-nowrap py-3 pr-4 text-[11px] font-bold text-[#1c2c4e]">
                          {doc.so_hieu}
                        </td>
                        <td className="py-3 pr-4 font-semibold text-[#19191c]">
                          {doc.ten_van_ban}
                        </td>
                        <td className="whitespace-nowrap py-3 pr-4 text-[11px] text-[#69727c]">
                          {getDomainLabel(doc.linh_vuc)}
                        </td>
                        <td className="whitespace-nowrap py-3 text-right">
                          <span
                            className={`inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.bg} ${badge.text}`}
                          >
                            {badge.dot} {badge.label}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
