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
        domain_id="nen_tang_nha_nuoc",
        name="Luật nền tảng & Nhà nước",
        representative_laws="Hiến pháp, Luật Tổ chức Quốc hội, Luật Hành chính",
        description="Quy định chế độ chính trị, quyền con người, tổ chức bộ máy nhà nước và quản lý hành chính.",
        sort_order=1,
    ),
    LegalDomainSpec(
        domain_id="hinh_su",
        name="Luật Hình sự",
        representative_laws="Bộ luật Hình sự",
        description="Quy định về tội phạm và hình phạt đối với các hành vi nguy hiểm cho xã hội.",
        sort_order=2,
    ),
    LegalDomainSpec(
        domain_id="dan_su_gia_dinh",
        name="Luật Dân sự & Gia đình",
        representative_laws="Bộ luật Dân sự, Luật Hôn nhân và Gia đình",
        description="Quy định về quyền sở hữu, hợp đồng, thừa kế, bồi thường thiệt hại, kết hôn và ly hôn.",
        sort_order=3,
    ),
    LegalDomainSpec(
        domain_id="kinh_te_lao_dong",
        name="Luật Kinh tế & Lao động",
        representative_laws="Bộ luật Lao động, Luật Doanh nghiệp, Luật Thương mại, Luật Đầu tư, Luật Thuế",
        description="Điều chỉnh quan hệ giữa người lao động và người sử dụng lao động; hoạt động kinh doanh, thuế và đầu tư.",
        sort_order=4,
    ),
    LegalDomainSpec(
        domain_id="tai_nguyen_giao_thong",
        name="Luật Tài nguyên & Giao thông",
        representative_laws="Luật Đất đai, Luật Bảo vệ môi trường, Luật Trật tự, an toàn giao thông đường bộ, Luật Đường bộ",
        description="Quản lý đất đai, tài nguyên thiên nhiên, môi trường và hoạt động giao thông.",
        sort_order=5,
    ),
    LegalDomainSpec(
        domain_id="to_tung",
        name="Luật Tố tụng",
        representative_laws="Bộ luật Tố tụng hình sự, Bộ luật Tố tụng dân sự, Luật Tố tụng hành chính",
        description="Quy định trình tự, thủ tục điều tra, truy tố, xét xử và giải quyết tranh chấp tại Tòa án.",
        sort_order=6,
    ),
    LegalDomainSpec(
        domain_id="quoc_te",
        name="Luật Quốc tế",
        representative_laws="Công pháp quốc tế, Tư pháp quốc tế (các điều ước quốc tế Việt Nam ký kết)",
        description="Quan hệ giữa Việt Nam với các quốc gia, tổ chức quốc tế và các quan hệ dân sự có yếu tố nước ngoài.",
        sort_order=7,
    ),
)

DOMAIN_ID_SET: frozenset[str] = frozenset(d.domain_id for d in LEGAL_DOMAINS)
DOMAIN_MAP: dict[str, LegalDomainSpec] = {d.domain_id: d for d in LEGAL_DOMAINS}
DEFAULT_DOMAIN_ID = "tai_nguyen_giao_thong"

LEGACY_DOMAIN_ALIASES: dict[str, str] = {
    # Nhóm 1: Nền tảng & Nhà nước
    "nen_tang": "nen_tang_nha_nuoc",
    "nha_nuoc": "nen_tang_nha_nuoc",
    "hien_phap": "nen_tang_nha_nuoc",
    "hanh_chinh": "nen_tang_nha_nuoc",
    "luat_hanh_chinh": "nen_tang_nha_nuoc",
    # Nhóm 2: Hình sự
    "luat_hinh_su": "hinh_su",
    "bo_luat_hinh_su": "hinh_su",
    # Nhóm 3: Dân sự & Gia đình
    "dan_su": "dan_su_gia_dinh",
    "hon_nhan": "dan_su_gia_dinh",
    "gia_dinh": "dan_su_gia_dinh",
    "hon_nhan_gia_dinh": "dan_su_gia_dinh",
    # Nhóm 4: Kinh tế & Lao động
    "kinh_te": "kinh_te_lao_dong",
    "lao_dong": "kinh_te_lao_dong",
    "doanh_nghiep": "kinh_te_lao_dong",
    "thuong_mai": "kinh_te_lao_dong",
    "dau_tu": "kinh_te_lao_dong",
    "thue": "kinh_te_lao_dong",
    # Nhóm 5: Tài nguyên & Giao thông
    "giao_thong": "tai_nguyen_giao_thong",
    "dat_dai": "tai_nguyen_giao_thong",
    "moi_truong": "tai_nguyen_giao_thong",
    "tai_nguyen": "tai_nguyen_giao_thong",
    "duong_bo": "tai_nguyen_giao_thong",
    # Nhóm 6: Tố tụng
    "to_tung_hinh_su": "to_tung",
    "to_tung_dan_su": "to_tung",
    "to_tung_hanh_chinh": "to_tung",
    # Nhóm 7: Quốc tế
    "cong_phap_quoc_te": "quoc_te",
    "tu_phap_quoc_te": "quoc_te",
    "dieu_uoc_quoc_te": "quoc_te",
}


def normalize_domain_id(raw: str | None) -> str:
    """Chuẩn hóa mã lĩnh vực về đúng 1 trong 7 nhóm pháp luật chuẩn."""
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
    # 1. Luật nền tảng & Nhà nước
    OfficialCatalogSpec(
        catalog_id="hp_2013",
        domain_id="nen_tang_nha_nuoc",
        so_hieu="HP-2013",
        ten_van_ban="Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam năm 2013",
        loai_van_ban="Hiến pháp",
        ngay_ban_hanh="2013-11-28",
        ngay_hieu_luc="2014-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/so-hien-phap-11012/6796.htm",
    ),
    # 2. Luật Hình sự
    OfficialCatalogSpec(
        catalog_id="blhs_100_2015",
        domain_id="hinh_su",
        so_hieu="100/2015/QH13",
        ten_van_ban="Bộ luật Hình sự",
        loai_van_ban="Bộ luật",
        ngay_ban_hanh="2015-11-27",
        ngay_hieu_luc="2018-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-100-2015-qh13-18442/28631.htm",
    ),
    # 3. Luật Dân sự & Gia đình
    OfficialCatalogSpec(
        catalog_id="blds_91_2015",
        domain_id="dan_su_gia_dinh",
        so_hieu="91/2015/QH13",
        ten_van_ban="Bộ luật Dân sự",
        loai_van_ban="Bộ luật",
        ngay_ban_hanh="2015-11-24",
        ngay_hieu_luc="2017-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-91-2015-qh13-18397.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="hngd_52_2014",
        domain_id="dan_su_gia_dinh",
        so_hieu="52/2014/QH13",
        ten_van_ban="Luật Hôn nhân và Gia đình",
        loai_van_ban="Luật",
        ngay_ban_hanh="2014-06-19",
        ngay_hieu_luc="2015-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-52-2014-qh13-6127.htm",
    ),
    # 4. Luật Kinh tế & Lao động
    OfficialCatalogSpec(
        catalog_id="blld_45_2019",
        domain_id="kinh_te_lao_dong",
        so_hieu="45/2019/QH14",
        ten_van_ban="Bộ luật Lao động",
        loai_van_ban="Bộ luật",
        ngay_ban_hanh="2019-11-20",
        ngay_hieu_luc="2021-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-45-2019-qh14-30232.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="ldn_59_2020",
        domain_id="kinh_te_lao_dong",
        so_hieu="59/2020/QH14",
        ten_van_ban="Luật Doanh nghiệp",
        loai_van_ban="Luật",
        ngay_ban_hanh="2020-06-17",
        ngay_hieu_luc="2021-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-59-2020-qh14-31674.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="ldt_61_2020",
        domain_id="kinh_te_lao_dong",
        so_hieu="61/2020/QH14",
        ten_van_ban="Luật Đầu tư",
        loai_van_ban="Luật",
        ngay_ban_hanh="2020-06-17",
        ngay_hieu_luc="2021-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-61-2020-qh14-31682.htm",
    ),
    OfficialCatalogSpec(
        catalog_id="lthue_38_2019",
        domain_id="kinh_te_lao_dong",
        so_hieu="38/2019/QH14",
        ten_van_ban="Luật Quản lý thuế",
        loai_van_ban="Luật",
        ngay_ban_hanh="2019-06-13",
        ngay_hieu_luc="2020-07-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-38-2019-qh14-29256.htm",
    ),
    # 5. Luật Tài nguyên & Giao thông
    OfficialCatalogSpec(
        catalog_id="gtdb_36_2024",
        domain_id="tai_nguyen_giao_thong",
        so_hieu="36/2024/QH15",
        ten_van_ban="Luật Trật tự, an toàn giao thông đường bộ",
        loai_van_ban="Luật",
        ngay_ban_hanh="2024-06-27",
        ngay_hieu_luc="2025-01-01",
        trang_thai="con_hieu_luc",
        url="https://chinhphu.vn/?pageid=27160&docid=211194&classid=1&orggroupid=1",
        in_local_corpus=True,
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
        catalog_id="ldb_35_2024",
        domain_id="tai_nguyen_giao_thong",
        so_hieu="35/2024/QH15",
        ten_van_ban="Luật Đường bộ",
        loai_van_ban="Luật",
        ngay_ban_hanh="2024-06-27",
        ngay_hieu_luc="2025-01-01",
        trang_thai="con_hieu_luc",
        url="https://vanban.chinhphu.vn/?pageid=27160&docid=211193",
    ),
    OfficialCatalogSpec(
        catalog_id="ldd_31_2024",
        domain_id="tai_nguyen_giao_thong",
        so_hieu="31/2024/QH15",
        ten_van_ban="Luật Đất đai",
        loai_van_ban="Luật",
        ngay_ban_hanh="2024-01-18",
        ngay_hieu_luc="2025-01-01",
        trang_thai="con_hieu_luc",
        url="https://vanban.chinhphu.vn/?pageid=27160&docid=211189",
    ),
    OfficialCatalogSpec(
        catalog_id="bvmt_72_2020",
        domain_id="tai_nguyen_giao_thong",
        so_hieu="72/2020/QH14",
        ten_van_ban="Luật Bảo vệ môi trường",
        loai_van_ban="Luật",
        ngay_ban_hanh="2020-11-17",
        ngay_hieu_luc="2022-01-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-72-2020-qh14-32703.htm",
    ),
    # 6. Luật Tố tụng
    OfficialCatalogSpec(
        catalog_id="tthc_93_2015",
        domain_id="to_tung",
        so_hieu="93/2015/QH13",
        ten_van_ban="Luật Tố tụng hành chính",
        loai_van_ban="Luật",
        ngay_ban_hanh="2015-11-25",
        ngay_hieu_luc="2016-07-01",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-93-2015-qh13-18405.htm",
    ),
    # 7. Luật Quốc tế
    OfficialCatalogSpec(
        catalog_id="xnc_qt_23_2023",
        domain_id="quoc_te",
        so_hieu="23/2023/QH15",
        ten_van_ban="Luật sửa đổi, bổ sung Luật Xuất cảnh, nhập cảnh của công dân VN và Luật Nhập cảnh, xuất cảnh, quá cảnh, cư trú của người nước ngoài tại VN",
        loai_van_ban="Luật",
        ngay_ban_hanh="2023-06-24",
        ngay_hieu_luc="2023-08-15",
        trang_thai="con_hieu_luc",
        url="https://congbao.chinhphu.vn/van-ban/luat-so-23-2023-qh15-39857.htm",
    ),
)
