import { useState } from 'react';
import { Loader2 } from 'lucide-react';
import checkboxCheckedIcon from '../assets/checkbox-checked.svg';
import checkboxUncheckedIcon from '../assets/checkbox-unchecked.svg';
import { sendChat } from '../api';
import { LEGAL_DOMAINS, STATUS_BADGE_MAP } from '../constants/legalCatalog';
import { ChatResponse, Citation, TrangThaiHieuLuc } from '../types';
import { PageHeader } from './PageHeader';

interface ScenarioViewProps {
  onViewCitationInChat: (query: string, citations: Citation[], answer: string) => void;
}

const SCENARIO_PRESETS = [
  {
    id: '01',
    label: '01. Xe máy vượt đèn đỏ, quên bằng lái, nồng độ cồn',
    text: 'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?',
  },
  {
    id: '02',
    label: '02. Đơn phương chấm dứt HĐLĐ báo trước 3 ngày',
    text: 'Công ty đơn phương chấm dứt hợp đồng lao động không xác định thời hạn và chỉ báo trước 3 ngày thì có đúng quy định không?',
  },
  {
    id: '03',
    label: '03. Tách thửa và chuyển nhượng quyền sử dụng đất',
    text: 'Gia đình tôi muốn tách thửa đất ở nông thôn để chuyển nhượng một phần cho con thì cần điều kiện và thủ tục gì?',
  },
];

export function ScenarioView({ onViewCitationInChat }: ScenarioViewProps) {
  const [domain, setDomain] = useState('all');
  const [scenario, setScenario] = useState(SCENARIO_PRESETS[0].text);
  const [onlyEffective, setOnlyEffective] = useState(true);
  const [enableCrag, setEnableCrag] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ChatResponse | null>(null);
  const [selectedPreset, setSelectedPreset] = useState('01');

  async function handleAnalyze(e?: React.FormEvent) {
    e?.preventDefault();
    const q = scenario.trim();
    if (!q) return;
    setLoading(true);
    setError('');
    try {
      const res = await sendChat({
        query: q,
        mode: 'hybrid',
        only_effective: onlyEffective,
        enable_crag: enableCrag,
        top_k: 6,
      });
      setResult(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Không thể phân tích tình huống lúc này.'
      );
    } finally {
      setLoading(false);
    }
  }

  const subIssues =
    result?.sub_queries && result.sub_queries.length > 0
      ? result.sub_queries
      : [
          'Không chấp hành hiệu lệnh của đèn tín hiệu giao thông khi điều khiển xe mô tô.',
          'Không mang theo giấy phép lái xe khi tham gia giao thông.',
          'Điều khiển xe có nồng độ cồn 0,3 mg/lít khí thở và quy định tạm giữ phương tiện.',
        ];

  return (
    <div className="flex flex-col">
      <PageHeader
        eyebrow="MỤC 02 · PHÂN TÍCH TÌNH HUỐNG"
        title="Phiếu đối chiếu căn cứ pháp lý"
        description="Mô tả sự việc thực tế để tách các vấn đề pháp lý phát sinh và tra cứu quy định tương ứng đang có hiệu lực."
      />

      <div className="mx-auto w-full max-w-[1440px] px-6 py-6 lg:px-16">
        <div className="grid gap-7 lg:grid-cols-[430px_1fr]">
          {/* Left form card */}
          <form
            onSubmit={handleAnalyze}
            className="flex flex-col gap-3.5 rounded-[12px] border border-[#e4e1d8] bg-white px-6 py-5"
          >
            <h2 className="font-serif-legal text-[17px] font-bold text-[#1c2c4e]">
              Nội dung sự việc
            </h2>
            <div className="h-px w-full bg-[#dddfd6]" />

            <div className="space-y-1.5">
              <label className="block text-[11px] font-semibold text-[#19191c]">
                Lĩnh vực ưu tiên
              </label>
              <select
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                className="w-full rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px] text-[#19191c] focus:border-[#1c2c4e] focus:outline-none"
              >
                <option value="all">Tất cả 6 lĩnh vực (tự xác định)</option>
                {LEGAL_DOMAINS.map((d) => (
                  <option key={d.key} value={d.key}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="block text-[11px] font-semibold text-[#19191c]">
                Mô tả tình huống
              </label>
              <textarea
                rows={5}
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
                placeholder="Mô tả chi tiết hành vi, thời điểm, loại phương tiện hoặc hợp đồng..."
                className="w-full resize-none rounded-[4px] border border-[#cbcac0] bg-[#fafafa] px-3.5 py-3 text-[13px] leading-[21px] text-[#19191c] focus:border-[#1c2c4e] focus:bg-white focus:outline-none"
              />
              <p className="text-[11px] text-[#656e78]">
                Vui lòng không nhập họ tên thật, số CCCD hoặc thông tin định danh cá nhân.
              </p>
            </div>

            <div className="space-y-2 pt-1 text-[12px] text-[#4d5764]">
              <button
                type="button"
                onClick={() => setOnlyEffective((v) => !v)}
                className="flex items-center gap-2 text-left"
              >
                <img
                  src={onlyEffective ? checkboxCheckedIcon : checkboxUncheckedIcon}
                  alt=""
                  className="h-3.5 w-3.5"
                />
                <span>Chỉ đối chiếu văn bản còn hiệu lực</span>
              </button>
              <button
                type="button"
                onClick={() => setEnableCrag((v) => !v)}
                className="flex items-center gap-2 text-left"
              >
                <img
                  src={enableCrag ? checkboxCheckedIcon : checkboxUncheckedIcon}
                  alt=""
                  className="h-3.5 w-3.5"
                />
                <span>Mở rộng tra cứu cổng thông tin khi kho thiếu căn cứ</span>
              </button>
            </div>

            <button
              type="submit"
              disabled={loading || !scenario.trim()}
              className="mt-1 inline-flex w-full items-center justify-center gap-2 rounded-[4px] bg-[#1c2c4e] px-4 py-2.5 text-[13px] font-semibold text-white transition hover:bg-[#253a66] disabled:opacity-60"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              Lập phiếu phân tích
            </button>

            {error && <p className="text-[12px] text-[#922e2b]">{error}</p>}

            <div className="h-px w-full bg-[#dddfd6]" />

            <div className="space-y-1.5">
              <p className="text-[10px] font-bold uppercase tracking-[0.09em] text-[#656e78]">
                TÌNH HUỐNG THAM KHẢO:
              </p>
              {SCENARIO_PRESETS.map((preset) => {
                const active = selectedPreset === preset.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => {
                      setSelectedPreset(preset.id);
                      setScenario(preset.text);
                    }}
                    className={`block w-full text-left text-[11px] leading-4 text-[#1c2c4e] hover:underline ${
                      active ? 'font-bold underline' : ''
                    }`}
                  >
                    {preset.label}
                  </button>
                );
              })}
            </div>
          </form>

          {/* Right result sheet */}
          <div className="overflow-hidden rounded-[12px] border border-[#e4e1d8] bg-white">
            <div className="h-[3px] w-full bg-[#1c2c4e]" />
            <div className="space-y-3 px-7 py-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#dddfd6] pb-3">
                <p className="text-[10px] font-bold uppercase tracking-[0.09em] text-[#656e78]">
                  KẾT QUẢ ĐỐI CHIẾU · {String(subIssues.length).padStart(2, '0')} VẤN ĐỀ PHÁP LÝ
                  {!result && ' (MẪU)'}
                </p>
                <span className="text-[11px] font-bold text-[#21684f]">
                  {result?.refused
                    ? '● THIẾU CĂN CỨ TRONG KHO'
                    : result?.citations?.[0]
                      ? `● CĂN CỨ HIỆN HÀNH (${result.citations[0].so_hieu})`
                      : '● CĂN CỨ HIỆN HÀNH (168/2024/NĐ-CP)'}
                </span>
              </div>

              {/* Section I */}
              <div className="space-y-2">
                <h3 className="font-serif-legal text-[14px] font-bold text-[#1c2c4e]">
                  I. Các vấn đề được tách ra từ tình huống
                </h3>
                <div className="space-y-1 border-l-2 border-[#cbcac0] pl-4 text-[12px] leading-[18px] text-[#4d5764]">
                  {subIssues.map((issue, i) => (
                    <p key={i}>{issue}</p>
                  ))}
                </div>
              </div>

              {/* Section II */}
              <div className="space-y-2 pt-1">
                <h3 className="font-serif-legal text-[14px] font-bold text-[#1c2c4e]">
                  II. Quy định và khung xử lý tham chiếu
                </h3>
                {result ? (
                  <div className="whitespace-pre-wrap rounded-[6px] bg-[#fafafa] p-3.5 text-[12.5px] leading-[21px] text-[#19191c]">
                    {result.answer}
                  </div>
                ) : (
                  <div className="divide-y divide-[#dddfd6] text-[12px]">
                    <div className="grid gap-2 py-2.5 sm:grid-cols-[18px_220px_1fr]">
                      <span className="font-serif-legal font-bold text-[#80571e]">1.</span>
                      <span className="font-semibold text-[#19191c]">Vượt đèn đỏ</span>
                      <span className="leading-[21px] text-[#19191c]">
                        Phạt tiền từ <strong>4.000.000 đến 6.000.000 đồng</strong> đối với
                        người điều khiển xe mô tô và trừ <strong>04 điểm</strong> giấy phép
                        lái xe. [1]
                      </span>
                    </div>
                    <div className="grid gap-2 py-2.5 sm:grid-cols-[18px_220px_1fr]">
                      <span className="font-serif-legal font-bold text-[#80571e]">2.</span>
                      <span className="font-semibold text-[#19191c]">Quên mang bằng lái</span>
                      <span className="leading-[21px] text-[#19191c]">
                        Phạt tiền từ <strong>200.000 đến 300.000 đồng</strong>. Trường hợp
                        không có giấy phép lái xe sẽ áp dụng khung phạt khác. [2]
                      </span>
                    </div>
                    <div className="grid gap-2 py-2.5 sm:grid-cols-[18px_220px_1fr]">
                      <span className="font-serif-legal font-bold text-[#80571e]">3.</span>
                      <span className="font-semibold text-[#19191c]">
                        Nồng độ cồn 0,3 mg/lít và tạm giữ xe
                      </span>
                      <span className="leading-[21px] text-[#19191c]">
                        Phạt tiền từ <strong>6.000.000 đến 8.000.000 đồng</strong>, trừ{' '}
                        <strong>10 điểm</strong> giấy phép lái xe; có thể áp dụng tạm giữ
                        phương tiện tối đa 07 ngày làm việc. [1] [3]
                      </span>
                    </div>
                  </div>
                )}
              </div>

              {/* Section III */}
              <div className="space-y-2 pt-1">
                <h3 className="font-serif-legal text-[14px] font-bold text-[#1c2c4e]">
                  III. Danh mục văn bản viện dẫn
                </h3>
                <div className="overflow-x-auto border-t-2 border-[#1c2c4e]">
                  <table className="w-full text-left text-[11px]">
                    <thead>
                      <tr className="border-b border-[#dddfd6] text-[10px] font-bold uppercase text-[#656e78]">
                        <th className="px-2.5 py-2">STT</th>
                        <th className="px-2.5 py-2">SỐ HIỆU</th>
                        <th className="px-2.5 py-2">VỊ TRÍ ĐIỀU KHOẢN</th>
                        <th className="px-2.5 py-2">HIỆU LỰC</th>
                        <th className="px-2.5 py-2 text-right">ĐỐI CHIẾU</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#dddfd6]">
                      {(result
                        ? result.citations
                        : [
                            {
                              index: 1,
                              so_hieu: '168/2024/NĐ-CP',
                              dieu: 'Điều 7',
                              khoan: 'Khoản 7, 9, 13',
                              trang_thai: 'con_hieu_luc',
                            },
                            {
                              index: 2,
                              so_hieu: '168/2024/NĐ-CP',
                              dieu: 'Điều 18',
                              khoan: 'Khoản 2',
                              trang_thai: 'con_hieu_luc',
                            },
                            {
                              index: 3,
                              so_hieu: '168/2024/NĐ-CP',
                              dieu: 'Điều 48',
                              khoan: 'Tạm giữ phương tiện',
                              trang_thai: 'con_hieu_luc',
                            },
                          ]
                      ).map((cit, idx) => {
                        const badge =
                          STATUS_BADGE_MAP[cit.trang_thai as TrangThaiHieuLuc] ||
                          STATUS_BADGE_MAP.con_hieu_luc;
                        return (
                          <tr key={idx}>
                            <td className="px-2.5 py-2 text-[#4d5764]">[{cit.index}]</td>
                            <td className="px-2.5 py-2 font-bold text-[#1c2c4e]">
                              {cit.so_hieu}
                            </td>
                            <td className="px-2.5 py-2 text-[#4d5764]">
                              {cit.dieu}
                              {cit.khoan ? ` (${cit.khoan})` : ''}
                            </td>
                            <td className="px-2.5 py-2">
                              <span
                                className={`inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 font-semibold ${badge.bg} ${badge.text}`}
                              >
                                {badge.dot} {badge.label}
                              </span>
                            </td>
                            <td className="px-2.5 py-2 text-right">
                              <button
                                type="button"
                                onClick={() => {
                                  if (result) {
                                    onViewCitationInChat(
                                      scenario,
                                      result.citations,
                                      result.answer
                                    );
                                  }
                                }}
                                className="font-semibold text-[#a9761f] hover:underline"
                              >
                                Xem nguyên văn
                              </button>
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

        {/* Bottom note */}
        <div className="mt-4 flex items-stretch bg-[#f4f1e8]">
          <div className="w-[3px] shrink-0 bg-[#80571e]" />
          <p className="px-3.5 py-2.5 text-[11px] leading-4 text-[#4d5764]">
            {result?.disclaimer ||
              'Lưu ý: Hệ thống đã tự động loại trừ Nghị định 100/2019/NĐ-CP (hết hiệu lực). Người tra cứu nên đọc nguyên văn điều khoản và các tình tiết cụ thể trong biên bản vi phạm trước khi áp dụng.'}
          </p>
        </div>
      </div>
    </div>
  );
}
