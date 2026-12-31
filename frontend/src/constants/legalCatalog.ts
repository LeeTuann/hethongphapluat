import { TrangThaiHieuLuc } from '../types';

export const STATUS_BADGE_MAP: Record<
  TrangThaiHieuLuc,
  { label: string; dotCls: string; badgeCls: string; textCls: string }
> = {
  con_hieu_luc: {
    label: 'Còn hiệu lực',
    dotCls: 'bg-moss',
    badgeCls: 'bg-moss/15 text-moss',
    textCls: 'text-moss',
  },
  sua_doi: {
    label: 'Đã sửa đổi',
    dotCls: 'bg-brass',
    badgeCls: 'bg-brass/15 text-brass',
    textCls: 'text-brass',
  },
  het_hieu_luc: {
    label: 'Hết hiệu lực',
    dotCls: 'bg-burgundy',
    badgeCls: 'bg-burgundy/15 text-burgundy',
    textCls: 'text-burgundy',
  },
};

export function getStatusBadge(status: string) {
  return STATUS_BADGE_MAP[status as TrangThaiHieuLuc] ?? STATUS_BADGE_MAP.con_hieu_luc;
}
