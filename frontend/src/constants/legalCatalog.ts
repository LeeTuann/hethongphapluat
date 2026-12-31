import { DocumentInfo, TrangThaiHieuLuc } from '../types';

export interface LegalDomainItem {
  code: string;
  key: string;
  name: string;
  description: string;
  sampleCount: number;
}

export const LEGAL_DOMAINS: LegalDomainItem[] = [
  {
    code: '01',
    key: 'dan_su',
    name: 'Dân sự',
    description: 'Dân sự, Hôn nhân và Gia đình',
    sampleCount: 2,
  },
  {
    code: '02',
    key: 'hinh_su',
    name: 'Hình sự',
    description: 'Tội phạm, hình phạt, trách nhiệm hình sự',
    sampleCount: 1,
  },
  {
    code: '03',
    key: 'hanh_chinh',
    name: 'Hành chính',
    description: 'Xử lý VPHC, Tố tụng HC, Xuất nhập cảnh',
    sampleCount: 4,
  },
  {
    code: '04',
    key: 'kinh_te_lao_dong',
    name: 'Kinh tế và Lao động',
    description: 'Doanh nghiệp, Thương mại, Thuế, Lao động',
    sampleCount: 5,
  },
  {
    code: '05',
    key: 'dat_dai_moi_truong',
    name: 'Đất đai và Môi trường',
    description: 'Đất đai, Tài nguyên, Bảo vệ môi trường',
    sampleCount: 2,
  },
  {
    code: '06',
    key: 'giao_thong',
    name: 'Giao thông vận tải',
    description: 'Đường bộ, ATGT, vận tải',
    sampleCount: 7,
  },
];

export const DOMAIN_LABEL_MAP: Record<string, string> = {
  dan_su: 'Dân sự',
  hinh_su: 'Hình sự',
  hanh_chinh: 'Hành chính',
  kinh_te_lao_dong: 'Kinh tế và Lao động',
  lao_dong: 'Kinh tế và Lao động',
  dat_dai_moi_truong: 'Đất đai và Môi trường',
  dat_dai: 'Đất đai và Môi trường',
  giao_thong: 'Giao thông vận tải',
};

export function getDomainLabel(key: string): string {
  return DOMAIN_LABEL_MAP[key] || key || 'Khác';
}

export const STATUS_BADGE_MAP: Record<
  TrangThaiHieuLuc,
  { label: string; dot: string; bg: string; text: string }
> = {
  con_hieu_luc: {
    label: 'Còn hiệu lực',
    dot: '●',
    bg: 'bg-[#e3f3e8]',
    text: 'text-[#1f6b45]',
  },
  sua_doi: {
    label: 'Đã sửa đổi',
    dot: '◐',
    bg: 'bg-[#fef3c7]',
    text: 'text-[#92400e]',
  },
  het_hieu_luc: {
    label: 'Hết hiệu lực',
    dot: '○',
    bg: 'bg-[#f1f2ee]',
    text: 'text-[#69727c]',
  },
};

export const SAMPLE_PREVIEW_DOCS: Pick<
  DocumentInfo,
  'doc_id' | 'so_hieu' | 'ten_van_ban' | 'linh_vuc' | 'loai_van_ban' | 'ngay_hieu_luc' | 'trang_thai' | 'source_url'
>[] = [
  {
    doc_id: 'sample-238-2026',
    so_hieu: '238/2026/NĐ-CP',
    ten_van_ban: 'Nghị định sửa đổi quy định xử phạt VPHC giao thông đường bộ',
    linh_vuc: 'giao_thong',
    loai_van_ban: 'Nghị định',
    ngay_hieu_luc: '2026',
    trang_thai: 'con_hieu_luc',
    source_url: 'https://vbpl.vn',
  },
  {
    doc_id: 'sample-18-vbhn',
    so_hieu: '18/VBHN-VPQH',
    ten_van_ban: 'Bộ luật Lao động (Văn bản hợp nhất 2026)',
    linh_vuc: 'kinh_te_lao_dong',
    loai_van_ban: 'Bộ luật',
    ngay_hieu_luc: '2026',
    trang_thai: 'con_hieu_luc',
    source_url: 'https://vbpl.vn',
  },
  {
    doc_id: 'sample-171-vbhn',
    so_hieu: '171/2026/VBHN-LQ-VPQH',
    ten_van_ban: 'Luật Xử lý vi phạm hành chính (Văn bản hợp nhất)',
    linh_vuc: 'hanh_chinh',
    loai_van_ban: 'Luật',
    ngay_hieu_luc: '2026',
    trang_thai: 'con_hieu_luc',
    source_url: 'https://vbpl.vn',
  },
];
