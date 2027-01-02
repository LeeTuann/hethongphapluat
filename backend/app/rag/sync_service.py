import asyncio
import json
import logging
import re
import threading
from datetime import datetime, timezone
from urllib.parse import urljoin

import httpx

from app.rag.domains import OFFICIAL_LAW_CATALOG, normalize_domain_id
from app.rag.url_importer import (
    _USER_AGENT,
    fetch_official_legal_url,
    validate_official_legal_url,
)
from app.schemas import DocumentImportUrlRequest, SyncRunInfo

logger = logging.getLogger(__name__)

CONGBAO_HOME_URL = "https://congbao.chinhphu.vn/"
_CONGBAO_DETAIL_LINK_RE = re.compile(r"/van-ban/[a-z0-9-]+-\d+\.htm", re.IGNORECASE)
_SO_HIEU_FROM_SLUG_RE = re.compile(
    r"(\d+)-(\d{4})-(nd-cp|qh\d+|tt-[a-z0-9]+|qd-ttg|vbhn-[a-z0-9-]+)",
    re.IGNORECASE,
)
_REPLACEMENT_RE = re.compile(
    r"(?:thay\s+thế|bãi\s+bỏ)\s+(?:toàn\s+bộ\s+)?(?:nghị\s+định|luật|bộ\s+luật|thông\s+tư|quyết\s+định)\s+số\s+"
    r"(\d+(?:/\d{4})?/[A-ZĐ0-9-]+)",
    re.IGNORECASE,
)

_DOMAIN_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("giao_thong", ("giao thông", "đường bộ", "giấy phép lái xe", "phương tiện", "an toàn giao thông", "vận tải")),
    ("dat_dai_moi_truong", ("đất đai", "môi trường", "tài nguyên", "khoáng sản", "chất thải", "quy hoạch đất", "rừng")),
    ("kinh_te_lao_dong", ("doanh nghiệp", "đầu tư", "thuế", "thương mại", "lao động", "tiền lương", "bảo hiểm xã hội", "tài chính", "ngân hàng", "ngân sách")),
    ("hinh_su", ("hình sự", "tội phạm", "hình phạt", "tố tụng hình sự", "phòng chống ma túy")),
    ("dan_su", ("dân sự", "hôn nhân", "gia đình", "thừa kế", "hợp đồng dân sự", "ly hôn", "sở hữu trí tuệ")),
    ("hanh_chinh", ("hành chính", "vi phạm hành chính", "xuất nhập cảnh", "điều ước quốc tế", "công chức", "viên chức", "khiếu nại", "tố cáo", "công an", "quốc phòng")),
)

_sync_lock = threading.Lock()


def is_sync_running() -> bool:
    return _sync_lock.locked()


def infer_domain_from_text(title_or_text: str) -> str:
    low = (title_or_text or "").lower()
    best_domain = "hanh_chinh"
    best_score = 0
    for domain_id, keywords in _DOMAIN_KEYWORDS:
        score = sum(1 for kw in keywords if kw in low)
        if score > best_score:
            best_score = score
            best_domain = domain_id
    return normalize_domain_id(best_domain)


def detect_replacements(text: str, loaded_so_hieu: dict[str, str]) -> list[str]:
    """Phát hiện các cụm 'thay thế/bãi bỏ ... số <X>' trỏ tới văn bản đang có trong kho."""
    head = (text or "")[:6000] + "\n" + (text or "")[-6000:]
    found: list[str] = []
    seen: set[str] = set()
    for match in _REPLACEMENT_RE.finditer(head):
        ref = match.group(1).strip().upper()
        if ref in loaded_so_hieu and ref not in seen:
            seen.add(ref)
            found.append(loaded_so_hieu[ref])
    return found


def fetch_latest_congbao_urls(max_links: int = 20) -> list[str]:
    """Quét danh sách liên kết văn bản mới nhất từ trang chủ Công báo Chính phủ (đã kiểm duyệt allowlist)."""
    home_url = validate_official_legal_url(CONGBAO_HOME_URL)
    with httpx.Client(
        timeout=httpx.Timeout(20.0, connect=10.0),
        headers={"User-Agent": _USER_AGENT},
        follow_redirects=False,
    ) as client:
        resp = client.get(home_url)
        resp.raise_for_status()
        html = resp.text

    urls: list[str] = []
    seen: set[str] = set()
    for rel in _CONGBAO_DETAIL_LINK_RE.findall(html):
        full_url = urljoin(home_url, rel)
        try:
            validated = validate_official_legal_url(full_url)
        except ValueError:
            continue
        if validated not in seen:
            seen.add(validated)
            urls.append(validated)
        if len(urls) >= max_links:
            break
    return urls


def sync_official_corpus(
    pipeline,
    *,
    trigger: str = "manual",
    check_portal: bool = True,
    max_new_docs: int = 5,
) -> SyncRunInfo:
    """
    Đồng bộ văn bản pháp luật từ nguồn chính thống (OFFICIAL_LAW_CATALOG + trang chủ congbao.chinhphu.vn).
    - Chỉ chấp nhận URL thuộc ALLOWLIST_DOMAINS (chinhphu.vn, cdnchinhphu.vn, vbpl.vn, quochoi.vn).
    - Không tự ý xóa văn bản cũ; ghi nhận cảnh báo nếu phát hiện cụm 'thay thế/bãi bỏ'.
    """
    if not _sync_lock.acquire(blocking=False):
        raise RuntimeError("Đang có một tiến trình đồng bộ khác chạy. Vui lòng đợi hoàn tất.")

    checked_at = datetime.now(timezone.utc).isoformat()
    added_docs: list[str] = []
    skipped_count = 0
    failed_items: list[str] = []
    replacement_notes: list[str] = []
    max_bytes = max(1, pipeline.settings.max_upload_mb) * 1024 * 1024

    try:
        loaded_docs = pipeline.store.list_documents()
        loaded_map = {d.so_hieu.strip().upper(): d.so_hieu for d in loaded_docs}
        loaded_urls = {d.source_url.strip().rstrip("/") for d in loaded_docs if d.source_url}

        # Bước 1: Bổ sung mọi văn bản còn thiếu trong OFFICIAL_LAW_CATALOG
        for spec in OFFICIAL_LAW_CATALOG:
            if spec.so_hieu.strip().upper() in loaded_map:
                skipped_count += 1
                continue
            try:
                req = DocumentImportUrlRequest(
                    url=spec.url,
                    so_hieu=spec.so_hieu,
                    ten_van_ban=spec.ten_van_ban,
                    loai_van_ban=spec.loai_van_ban,
                    linh_vuc=spec.domain_id,
                    ngay_ban_hanh=spec.ngay_ban_hanh,
                    ngay_hieu_luc=spec.ngay_hieu_luc,
                    trang_thai=spec.trang_thai,
                    replace_existing=False,
                )
                doc = pipeline.import_from_url(req)
                loaded_map[doc.so_hieu.strip().upper()] = doc.so_hieu
                if doc.source_url:
                    loaded_urls.add(doc.source_url.strip().rstrip("/"))
                added_docs.append(f"{doc.so_hieu} ({doc.linh_vuc})")
            except Exception as exc:
                logger.warning("Sync catalog failed for %s: %s", spec.so_hieu, exc)
                failed_items.append(f"{spec.so_hieu}: {str(exc)[:140]}")

        # Bước 2: Quét văn bản mới nhất trên trang chủ Công báo Chính phủ
        if check_portal and max_new_docs > 0:
            try:
                latest_urls = fetch_latest_congbao_urls(max_links=max(10, max_new_docs * 3))
            except Exception as exc:
                logger.warning("Cannot fetch CongBao home listing: %s", exc)
                failed_items.append(f"Quét danh sách Công báo: {str(exc)[:140]}")
                latest_urls = []

            portal_added = 0
            for url in latest_urls:
                if portal_added >= max_new_docs:
                    break
                if url.strip().rstrip("/") in loaded_urls:
                    skipped_count += 1
                    continue
                try:
                    fetched = fetch_official_legal_url(url, max_bytes=max_bytes)
                    sh = (fetched.so_hieu or "").strip()
                    title = (fetched.ten_van_ban or "").strip()
                    if not sh or not title:
                        skipped_count += 1
                        continue
                    if sh.upper() in loaded_map:
                        skipped_count += 1
                        loaded_urls.add(url.strip().rstrip("/"))
                        continue

                    inferred_domain = infer_domain_from_text(f"{title}\n{fetched.text[:2000]}")
                    replaced = detect_replacements(fetched.text, loaded_map)

                    from app.schemas import DocumentCreateMeta

                    meta = DocumentCreateMeta(
                        so_hieu=sh,
                        ten_van_ban=title,
                        loai_van_ban=fetched.loai_van_ban or "Nghị định",
                        linh_vuc=inferred_domain,
                        ngay_ban_hanh=fetched.ngay_ban_hanh,
                        ngay_hieu_luc=fetched.ngay_hieu_luc,
                        trang_thai="con_hieu_luc",
                        van_ban_thay_the="",
                        source_url=url,
                    )
                    doc = pipeline.ingest_text(
                        fetched.filename, fetched.text, meta, replace_existing=False
                    )
                    loaded_map[doc.so_hieu.strip().upper()] = doc.so_hieu
                    loaded_urls.add(url.strip().rstrip("/"))
                    added_docs.append(f"{doc.so_hieu} ({doc.linh_vuc})")
                    portal_added += 1

                    for old_sh in replaced:
                        replacement_notes.append(f"{doc.so_hieu} có thể thay thế/bãi bỏ {old_sh}")
                except Exception as exc:
                    logger.warning("Sync portal URL failed (%s): %s", url, exc)
                    failed_items.append(f"{url.rsplit('/', 1)[-1]}: {str(exc)[:140]}")

        status = "ok"
        if failed_items and not added_docs:
            status = "error"
        elif failed_items:
            status = "partial"

        summary = (
            f"Thêm mới {len(added_docs)} VB, bỏ qua {skipped_count} VB đã có, "
            f"lỗi {len(failed_items)}."
        )
        if replacement_notes:
            summary += f" Cảnh báo thay thế: {len(replacement_notes)}."

        details = {
            "added": added_docs,
            "failed": failed_items[:10],
            "replacements": replacement_notes,
        }
        return pipeline.store.record_sync_run(
            trigger=trigger,
            status=status,
            checked_at=checked_at,
            added_count=len(added_docs),
            skipped_count=skipped_count,
            failed_count=len(failed_items),
            summary=summary,
            details_json=json.dumps(details, ensure_ascii=False),
        )
    finally:
        _sync_lock.release()


async def run_periodic_sync_loop(pipeline, interval_hours: float, max_new_docs: int) -> None:
    """Vòng lặp đồng bộ định kỳ chạy nền trong lifespan của FastAPI."""
    interval_seconds = max(3600.0, float(interval_hours) * 3600.0)
    # Chờ 60s sau khi khởi động để không làm chậm startup server
    await asyncio.sleep(60.0)
    while True:
        try:
            await asyncio.to_thread(
                sync_official_corpus,
                pipeline,
                trigger="auto",
                check_portal=True,
                max_new_docs=max_new_docs,
            )
        except RuntimeError:
            # Đã có một lần sync thủ công đang chạy -> bỏ qua lượt này
            pass
        except Exception as exc:
            logger.warning("Periodic official sync failed: %s", exc)
        await asyncio.sleep(interval_seconds)
