from dataclasses import dataclass

from app.schemas import TrangThaiHieuLuc


@dataclass(frozen=True)
class LegalDomainSpec:
    domain_id: str
    name: str
    representative_laws: str
    description: str
    sort_order: int


@dataclass(frozen=True)
class OfficialCatalogSpec:
    catalog_id: str
    domain_id: str
    so_hieu: str
    ten_van_ban: str
    loai_van_ban: str
    ngay_ban_hanh: str
    ngay_hieu_luc: str
    trang_thai: TrangThaiHieuLuc
    url: str
    in_local_corpus: bool = False


LEGAL_DOMAINS: tuple[LegalDomainSpec, ...] = (
    LegalDomainSpec(
        domain_id="dan_su",
        name="Dân sự",
        representative_laws="Dân sự, Hôn nhân và Gia đình",
        description="Quy định về quyền sở hữu, hợp đồng, thừa kế, bồi thường thiệt hại, kết hôn và ly hôn.",
        sort_order=1,
    ),
    LegalDomainSpec(
        domain_id="hinh_su",
        name="Hình sự",
        representative_laws="Tội phạm, hình phạt, trách nhiệm hình sự",
        description="Quy định về tội phạm, hình phạt và trách nhiệm hình sự đối với hành vi nguy hiểm cho xã hội.",
        sort_order=2,
    ),
    LegalDomainSpec(
        domain_id="hanh_chinh",
        name="Hành chính",
        representative_laws="Xử lý VPHC, Tố tụng hành chính, Xuất nhập cảnh, Điều ước quốc tế",
        description="Quản lý hành chính nhà nước, xử lý vi phạm hành chính, khiếu kiện hành chính, xuất nhập cảnh và điều ước quốc tế.",
        sort_order=3,
    ),
    LegalDomainSpec(
        domain_id="kinh_te_lao_dong",
        name="Kinh tế và Lao động",
        representative_laws="Doanh nghiệp, Thương mại, Thuế, Đầu tư, Lao động",
        description="Điều chỉnh hoạt động doanh nghiệp, đầu tư, thương mại, thuế và quan hệ lao động.",
        sort_order=4,
    ),
    LegalDomainSpec(
        domain_id="dat_dai_moi_truong",
        name="Đất đai và Môi trường",
        representative_laws="Đất đai, Tài nguyên, Bảo vệ môi trường",
        description="Quản lý, sử dụng đất đai, tài nguyên thiên nhiên và bảo vệ môi trường.",
        sort_order=5,
    ),
    LegalDomainSpec(
        domain_id="giao_thong",
        name="Giao thông vận tải",
        representative_laws="Giao thông đường bộ, An toàn giao thông, Vận tải",
        description="Quản lý kết cấu hạ tầng đường bộ, trật tự an toàn giao thông và xử phạt vi phạm giao thông.",
        sort_order=6,
    ),
)

DOMAIN_ID_SET: frozenset[str] = frozenset(d.domain_id for d in LEGAL_DOMAINS)
DOMAIN_MAP: dict[str, LegalDomainSpec] = {d.domain_id: d for d in LEGAL_DOMAINS}
DEFAULT_DOMAIN_ID = "giao_thong"

LEGACY_DOMAIN_ALIASES: dict[str, str] = {
    # Nhóm 1: Dân sự
    "dan_su_gia_dinh": "dan_su",
    "hon_nhan": "dan_su",
    "gia_dinh": "dan_su",
    "hon_nhan_gia_dinh": "dan_su",
    # Nhóm 2: Hình sự
    "luat_hinh_su": "hinh_su",
    "bo_luat_hinh_su": "hinh_su",
    # Nhóm 3: Hành chính (bao gồm xuất nhập cảnh & điều ước quốc tế)
    "luat_hanh_chinh": "hanh_chinh",
    "nen_tang_nha_nuoc": "hanh_chinh",
    "nen_tang": "hanh_chinh",
    "nha_nuoc": "hanh_chinh",
    "hien_phap": "hanh_chinh",
    "to_tung": "hanh_chinh",
    "to_tung_hanh_chinh": "hanh_chinh",
    "xuat_nhap_canh": "hanh_chinh",
    "quoc_te": "hanh_chinh",
    "cong_phap_quoc_te": "hanh_chinh",
    "tu_phap_quoc_te": "hanh_chinh",
    "dieu_uoc_quoc_te": "hanh_chinh",
    # Nhóm 4: Kinh tế và Lao động
    "thuong_mai_kinh_te": "kinh_te_lao_dong",
    "kinh_te": "kinh_te_lao_dong",
    "thuong_mai": "kinh_te_lao_dong",
    "lao_dong": "kinh_te_lao_dong",
    "doanh_nghiep": "kinh_te_lao_dong",
    "dau_tu": "kinh_te_lao_dong",
    "thue": "kinh_te_lao_dong",
    # Nhóm 5: Đất đai và Môi trường
    "dat_dai": "dat_dai_moi_truong",
    "moi_truong": "dat_dai_moi_truong",
    "tai_nguyen": "dat_dai_moi_truong",
    # Nhóm 6: Giao thông vận tải
    "tai_nguyen_giao_thong": "giao_thong",
    "giao_thong_van_tai": "giao_thong",
    "duong_bo": "giao_thong",
    "atgt": "giao_thong",
}


def normalize_domain_id(raw: str | None) -> str:
    """Chuẩn hóa mã lĩnh vực về đúng 1 trong 6 nhóm pháp luật chuẩn cho bản demo."""
    key = (raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    if not key:
        return DEFAULT_DOMAIN_ID
    if key in DOMAIN_ID_SET:
        return key
    if key in LEGACY_DOMAIN_ALIASES:
        return LEGACY_DOMAIN_ALIASES[key]
    return DEFAULT_DOMAIN_ID


def get_domain_name(domain_id: str) -> str:
    spec = DOMAIN_MAP.get(normalize_domain_id(domain_id))
    return spec.name if spec else domain_id


OFFICIAL_LAW_CATALOG: tuple[OfficialCatalogSpec, ...] = (
    # 6. Giao thông vận tải
    OfficialCatalogSpec(
        catalog_id="vbhn_gtdb_55_2026",
        domain_id="giao_thong",
        so_hieu="55/VBHN-VPQH",
        ten_van_ban="Luật Trật tự, an toàn giao thông đường bộ (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-03-23",
        ngay_hieu_luc="2026-03-23",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-55-vbhn-vpqh-469185.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="nd_168_2024",
        domain_id="giao_thong",
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định xử phạt VPHC và trừ điểm GPLX giao thông đường bộ",
        loai_van_ban="Nghị định",
        ngay_ban_hanh="2024-12-26",
        ngay_hieu_luc="2025-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-168-2024-nd-cp-43733.htm",
        in_local_corpus=True,
    ),
    OfficialCatalogSpec(
        catalog_id="nd_238_2026",
        domain_id="giao_thong",
        so_hieu="238/2026/NĐ-CP",
        ten_van_ban="Nghị định sửa đổi, bổ sung một số điều của Nghị định 168/2024/NĐ-CP về xử phạt VPHC giao thông đường bộ; trừ điểm, phục hồi điểm GPLX",
        loai_van_ban="Nghị định",
        ngay_ban_hanh="2026-06-26",
        ngay_hieu_luc="2026-08-15",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-238-2026-nd-cp-469913.htm",
        in_local_corpus=True,
    ),
    OfficialCatalogSpec(
        catalog_id="nd_151_2024",
        domain_id="giao_thong",
        so_hieu="151/2024/NĐ-CP",
        ten_van_ban="Nghị định quy định chi tiết thi hành Luật TTATGT đường bộ",
        loai_van_ban="Nghị định",
        ngay_ban_hanh="2024-11-15",
        ngay_hieu_luc="2025-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-151-2024-nd-cp-43411.htm",
        in_local_corpus=True,
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_ldb_144_2026",
        domain_id="giao_thong",
        so_hieu="144/2026/VBHN-LQ-VPQH",
        ten_van_ban="Luật Đường bộ (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-09-23",
        ngay_hieu_luc="2026-09-23",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-144-2026-vbhn-lq-vpqh-470557.htm",
    ),
    # 5. Đất đai và Môi trường
    OfficialCatalogSpec(
        catalog_id="vbhn_ldd_44_2026",
        domain_id="dat_dai_moi_truong",
        so_hieu="44/VBHN-VPQH",
        ten_van_ban="Luật Đất đai (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-03-16",
        ngay_hieu_luc="2026-03-16",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-44-vbhn-vpqh-469129.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_bvmt_98_2026",
        domain_id="dat_dai_moi_truong",
        so_hieu="98/VBHN-VPQH",
        ten_van_ban="Luật Bảo vệ môi trường (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-04-10",
        ngay_hieu_luc="2026-04-10",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-98-vbhn-vpqh-469382.htm",
    ),
    # 1. Dân sự
    OfficialCatalogSpec(
        catalog_id="blds_91_2015",
        domain_id="dan_su",
        so_hieu="91/2015/QH13",
        ten_van_ban="Bộ luật Dân sự",
        loai_van_ban="Bộ luật",
        ngay_ban_hanh="2015-11-24",
        ngay_hieu_luc="2017-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-91-2015-qh13-18397.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_hngd_121_2025",
        domain_id="dan_su",
        so_hieu="121/VBHN-VPQH",
        ten_van_ban="Luật Hôn nhân và Gia đình (Văn bản hợp nhất 2025)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2025-08-27",
        ngay_hieu_luc="2025-08-27",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-121-vbhn-vpqh-46059.htm",
    ),
    # 2. Hình sự
    OfficialCatalogSpec(
        catalog_id="vbhn_blhs_135_2025",
        domain_id="hinh_su",
        so_hieu="135/VBHN-VPQH",
        ten_van_ban="Bộ luật Hình sự (Văn bản hợp nhất 2025, đã gộp sửa đổi 2017 và 86/2025/QH15)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2025-09-05",
        ngay_hieu_luc="2025-09-05",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-135-vbhn-vpqh-46165.htm",
    ),
    # 3. Hành chính (bao gồm xuất nhập cảnh & điều ước quốc tế)
    OfficialCatalogSpec(
        catalog_id="vbhn_xlvphc_171_2026",
        domain_id="hanh_chinh",
        so_hieu="171/2026/VBHN-LQ-VPQH",
        ten_van_ban="Luật Xử lý vi phạm hành chính (Văn bản hợp nhất 2026, đang áp dụng hiện hành)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-09-30",
        ngay_hieu_luc="2026-09-30",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-171-2026-vbhn-lq-vpqh-470668.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_tthc_13_2026",
        domain_id="hanh_chinh",
        so_hieu="13/VBHN-VPQH",
        ten_van_ban="Luật Tố tụng hành chính (Văn bản hợp nhất 2026, đã gộp 85/2025/QH15)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-02-06",
        ngay_hieu_luc="2026-02-06",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-13-vbhn-vpqh-468957.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_duqt_10_2026",
        domain_id="hanh_chinh",
        so_hieu="10/VBHN-VPQH",
        ten_van_ban="Luật Điều ước quốc tế (Văn bản hợp nhất 2026, đã gộp 137/2025/QH15)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-02-06",
        ngay_hieu_luc="2026-02-06",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-10-vbhn-vpqh-468954.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_xnc_62_2026",
        domain_id="hanh_chinh",
        so_hieu="62/VBHN-VPQH",
        ten_van_ban="Luật Nhập cảnh, xuất cảnh, quá cảnh, cư trú của người nước ngoài tại Việt Nam (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-03-23",
        ngay_hieu_luc="2026-03-23",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-62-vbhn-vpqh-469192.htm",
    ),
    # 4. Kinh tế và Lao động
    OfficialCatalogSpec(
        catalog_id="vbhn_ldn_67_2025",
        domain_id="kinh_te_lao_dong",
        so_hieu="67/VBHN-VPQH",
        ten_van_ban="Luật Doanh nghiệp (Văn bản hợp nhất 2025, đã gộp 76/2025/QH15)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2025-08-15",
        ngay_hieu_luc="2025-08-15",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-67-vbhn-vpqh-45865.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="ldt_143_2025",
        domain_id="kinh_te_lao_dong",
        so_hieu="143/2025/QH15",
        ten_van_ban="Luật Đầu tư 2025 (thay thế Luật Đầu tư 2020 từ 01/03/2026)",
        loai_van_ban="Luật",
        ngay_ban_hanh="2025-12-11",
        ngay_hieu_luc="2026-03-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-143-2025-qh15-468703.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="lthue_108_2025",
        domain_id="kinh_te_lao_dong",
        so_hieu="108/2025/QH15",
        ten_van_ban="Luật Quản lý thuế 2025 (thay thế Luật Quản lý thuế 2019 từ 01/07/2026)",
        loai_van_ban="Luật",
        ngay_ban_hanh="2025-12-10",
        ngay_hieu_luc="2026-07-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-108-2025-qh15-468670.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="tmdt_122_2025",
        domain_id="kinh_te_lao_dong",
        so_hieu="122/2025/QH15",
        ten_van_ban="Luật Thương mại điện tử (hiệu lực từ 01/07/2026)",
        loai_van_ban="Luật",
        ngay_ban_hanh="2025-12-10",
        ngay_hieu_luc="2026-07-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-122-2025-qh15-468683.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_blld_18_2026",
        domain_id="kinh_te_lao_dong",
        so_hieu="18/VBHN-VPQH",
        ten_van_ban="Bộ luật Lao động (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-02-12",
        ngay_hieu_luc="2026-02-12",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-18-vbhn-vpqh-468971.htm",
    ),
)
