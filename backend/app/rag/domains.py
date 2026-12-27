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
        domain_id="tai_nguyen_giao_thong",
        name="Luật Tài nguyên & Giao thông",
        representative_laws="Luật Đất đai, Luật Bảo vệ môi trường, Luật Trật tự, an toàn giao thông đường bộ, Luật Đường bộ",
        description="Quản lý đất đai, tài nguyên thiên nhiên, môi trường và hoạt động giao thông.",
        sort_order=1,
    ),
    LegalDomainSpec(
        domain_id="dan_su",
        name="Luật Dân sự",
        representative_laws="Bộ luật Dân sự, Luật Hôn nhân và Gia đình",
        description="Quy định về quyền sở hữu, hợp đồng, thừa kế, bồi thường thiệt hại, kết hôn và ly hôn.",
        sort_order=2,
    ),
    LegalDomainSpec(
        domain_id="hinh_su",
        name="Luật Hình sự",
        representative_laws="Bộ luật Hình sự",
        description="Quy định về tội phạm và hình phạt đối với các hành vi nguy hiểm cho xã hội.",
        sort_order=3,
    ),
    LegalDomainSpec(
        domain_id="hanh_chinh",
        name="Luật Hành chính",
        representative_laws="Luật Xử lý vi phạm hành chính, Luật Tố tụng hành chính",
        description="Quy định về tổ chức quản lý hành chính nhà nước, xử lý vi phạm hành chính và khiếu kiện hành chính.",
        sort_order=4,
    ),
    LegalDomainSpec(
        domain_id="thuong_mai_kinh_te",
        name="Luật Thương mại (Kinh tế)",
        representative_laws="Luật Doanh nghiệp, Luật Đầu tư, Luật Quản lý thuế, Bộ luật Lao động",
        description="Điều chỉnh hoạt động kinh doanh, doanh nghiệp, thương mại, đầu tư, thuế và quan hệ lao động.",
        sort_order=5,
    ),
    LegalDomainSpec(
        domain_id="quoc_te",
        name="Luật Quốc tế",
        representative_laws="Công pháp quốc tế, Tư pháp quốc tế, Luật Xuất cảnh, nhập cảnh",
        description="Quan hệ giữa Việt Nam với các quốc gia, tổ chức quốc tế và quan hệ dân sự có yếu tố nước ngoài.",
        sort_order=6,
    ),
)

DOMAIN_ID_SET: frozenset[str] = frozenset(d.domain_id for d in LEGAL_DOMAINS)
DOMAIN_MAP: dict[str, LegalDomainSpec] = {d.domain_id: d for d in LEGAL_DOMAINS}
DEFAULT_DOMAIN_ID = "tai_nguyen_giao_thong"

LEGACY_DOMAIN_ALIASES: dict[str, str] = {
    # Nhóm 1: Tài nguyên & Giao thông
    "giao_thong": "tai_nguyen_giao_thong",
    "dat_dai": "tai_nguyen_giao_thong",
    "moi_truong": "tai_nguyen_giao_thong",
    "tai_nguyen": "tai_nguyen_giao_thong",
    "duong_bo": "tai_nguyen_giao_thong",
    # Nhóm 2: Dân sự
    "dan_su_gia_dinh": "dan_su",
    "hon_nhan": "dan_su",
    "gia_dinh": "dan_su",
    "hon_nhan_gia_dinh": "dan_su",
    # Nhóm 3: Hình sự
    "luat_hinh_su": "hinh_su",
    "bo_luat_hinh_su": "hinh_su",
    # Nhóm 4: Hành chính
    "luat_hanh_chinh": "hanh_chinh",
    "nen_tang_nha_nuoc": "hanh_chinh",
    "nen_tang": "hanh_chinh",
    "nha_nuoc": "hanh_chinh",
    "hien_phap": "hanh_chinh",
    "to_tung": "hanh_chinh",
    "to_tung_hanh_chinh": "hanh_chinh",
    # Nhóm 5: Thương mại (Kinh tế)
    "kinh_te_lao_dong": "thuong_mai_kinh_te",
    "kinh_te": "thuong_mai_kinh_te",
    "thuong_mai": "thuong_mai_kinh_te",
    "lao_dong": "thuong_mai_kinh_te",
    "doanh_nghiep": "thuong_mai_kinh_te",
    "dau_tu": "thuong_mai_kinh_te",
    "thue": "thuong_mai_kinh_te",
    # Nhóm 6: Quốc tế
    "cong_phap_quoc_te": "quoc_te",
    "tu_phap_quoc_te": "quoc_te",
    "dieu_uoc_quoc_te": "quoc_te",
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
    # 1. Luật Tài nguyên & Giao thông
    OfficialCatalogSpec(
        catalog_id="vbhn_gtdb_55_2026",
        domain_id="tai_nguyen_giao_thong",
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
        domain_id="tai_nguyen_giao_thong",
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định xử phạt VPHC & trừ điểm GPLX giao thông đường bộ",
        loai_van_ban="Nghị định",
        ngay_ban_hanh="2024-12-26",
        ngay_hieu_luc="2025-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-168-2024-nd-cp-43733.htm",
        in_local_corpus=True,
    ),
    OfficialCatalogSpec(
        catalog_id="nd_238_2026",
        domain_id="tai_nguyen_giao_thong",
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
        domain_id="tai_nguyen_giao_thong",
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
        domain_id="tai_nguyen_giao_thong",
        so_hieu="144/2026/VBHN-LQ-VPQH",
        ten_van_ban="Luật Đường bộ (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-09-23",
        ngay_hieu_luc="2026-09-23",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-144-2026-vbhn-lq-vpqh-470557.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_ldd_44_2026",
        domain_id="tai_nguyen_giao_thong",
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
        domain_id="tai_nguyen_giao_thong",
        so_hieu="98/VBHN-VPQH",
        ten_van_ban="Luật Bảo vệ môi trường (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-04-10",
        ngay_hieu_luc="2026-04-10",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-98-vbhn-vpqh-469382.htm",
    ),
    # 2. Luật Dân sự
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
    # 3. Luật Hình sự
    OfficialCatalogSpec(
        catalog_id="vbhn_blhs_135_2025",
        domain_id="hinh_su",
        so_hieu="135/VBHN-VPQH",
        ten_van_ban="Bộ luật Hình sự (Văn bản hợp nhất 2025 — đã gộp sửa đổi 2017 & 86/2025/QH15)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2025-09-05",
        ngay_hieu_luc="2025-09-05",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-135-vbhn-vpqh-46165.htm",
    ),
    # 4. Luật Hành chính
    OfficialCatalogSpec(
        catalog_id="vbhn_xlvphc_171_2026",
        domain_id="hanh_chinh",
        so_hieu="171/2026/VBHN-LQ-VPQH",
        ten_van_ban="Luật Xử lý vi phạm hành chính (Văn bản hợp nhất 2026 — đang áp dụng hiện hành)",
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
        ten_van_ban="Luật Tố tụng hành chính (Văn bản hợp nhất 2026 — đã gộp 85/2025/QH15)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-02-06",
        ngay_hieu_luc="2026-02-06",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-13-vbhn-vpqh-468957.htm",
    ),
    # 5. Luật Thương mại (Kinh tế)
    OfficialCatalogSpec(
        catalog_id="vbhn_ldn_67_2025",
        domain_id="thuong_mai_kinh_te",
        so_hieu="67/VBHN-VPQH",
        ten_van_ban="Luật Doanh nghiệp (Văn bản hợp nhất 2025 — đã gộp 76/2025/QH15)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2025-08-15",
        ngay_hieu_luc="2025-08-15",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-67-vbhn-vpqh-45865.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="ldt_143_2025",
        domain_id="thuong_mai_kinh_te",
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
        domain_id="thuong_mai_kinh_te",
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
        domain_id="thuong_mai_kinh_te",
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
        domain_id="thuong_mai_kinh_te",
        so_hieu="18/VBHN-VPQH",
        ten_van_ban="Bộ luật Lao động (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-02-12",
        ngay_hieu_luc="2026-02-12",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-18-vbhn-vpqh-468971.htm",
    ),
    # 6. Luật Quốc tế
    OfficialCatalogSpec(
        catalog_id="vbhn_duqt_10_2026",
        domain_id="quoc_te",
        so_hieu="10/VBHN-VPQH",
        ten_van_ban="Luật Điều ước quốc tế (Văn bản hợp nhất 2026 — đã gộp 137/2025/QH15)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-02-06",
        ngay_hieu_luc="2026-02-06",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-10-vbhn-vpqh-468954.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="vbhn_xnc_62_2026",
        domain_id="quoc_te",
        so_hieu="62/VBHN-VPQH",
        ten_van_ban="Luật Nhập cảnh, xuất cảnh, quá cảnh, cư trú của người nước ngoài tại Việt Nam (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        ngay_ban_hanh="2026-03-23",
        ngay_hieu_luc="2026-03-23",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-62-vbhn-vpqh-469192.htm",
    ),
)
