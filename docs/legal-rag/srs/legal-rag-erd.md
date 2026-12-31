---
type: srs-erd
feature: legal-rag
updated: 2026-12-28
---

# Tra cứu Pháp luật Việt Nam: Entity Relationship Diagram (Chuẩn 3NF, 9 bảng thống nhất)

> Scope: Mô hình dữ liệu quan hệ **chuẩn 3NF thống nhất gồm 9 bảng** (6 bảng đã triển khai thực tế trong SQLite ở Giai đoạn 1 và 3 bảng mở rộng theo lộ trình Giai đoạn 3-4). Bản nguồn PlantUML tương đương nằm tại [legal-rag-erd.puml](./legal-rag-erd.puml).

## Diagram

![Sơ đồ Cơ sở dữ liệu Thống nhất (ERD chuẩn 3NF - 9 bảng)](./legal-rag-erd.png)

*Bản nguồn PlantUML: [legal-rag-erd.puml](./legal-rag-erd.puml) · Bản vector: [legal-rag-erd.svg](./legal-rag-erd.svg).*

```mermaid
erDiagram
    legal_domains ||--o{ documents : "phan loai (linh_vuc)"
    documents |o--o{ documents : "thay the boi (replaced_by_doc_id)"
    documents ||--o{ chunks : "duoc cat thanh (ON DELETE CASCADE)"
    chunks ||--o{ chunk_embeddings : "luu vector cache (ON DELETE CASCADE)"
    chat_sessions |o--o{ chat_logs : "chua luot hoi dap (ON DELETE SET NULL)"
    chat_logs ||--o{ chat_log_sub_queries : "tach thanh truy van con (ON DELETE CASCADE)"
    chat_logs ||--o{ message_citations : "dan chieu (ON DELETE CASCADE)"
    chunks ||--o{ message_citations : "duoc trich dan trong (ON DELETE CASCADE)"

    legal_domains {
        TEXT domain_id PK "ma nhom luat (6 nhom Demo)"
        TEXT name "ten nhom phap luat"
        TEXT representative_laws "van ban tieu bieu"
        TEXT description "pham vi dieu chinh"
        INTEGER sort_order "thu tu hien thi"
    }

    documents {
        TEXT doc_id PK "ma dinh danh duy nhat van ban"
        TEXT replaced_by_doc_id FK "ma van ban thay the (nullable)"
        TEXT linh_vuc FK "ma nhom luat (legal_domains)"
        TEXT so_hieu UK "so hieu duy nhat, vd 168/2024/ND-CP"
        TEXT ten_van_ban "ten day du cua van ban"
        TEXT loai_van_ban "Luat | Nghi dinh | Thong tu | VBHN"
        TEXT ngay_ban_hanh "ngay ky ban hanh"
        TEXT ngay_hieu_luc "ngay bat dau co hieu luc"
        TEXT trang_thai "con_hieu_luc | sua_doi | het_hieu_luc"
        TEXT source_url "link nguon chinh thong vbpl.vn/congbao"
        TEXT filename "ten file goc da tai len"
        TEXT created_at "thoi diem nap vao he thong"
    }

    chunks {
        TEXT chunk_id PK "ma dinh danh doan van ban"
        TEXT doc_id FK "thuoc van ban nao"
        TEXT strategy UK "structure | fixed"
        INTEGER chunk_index UK "thu tu doan (UNIQUE doc_id, strategy, chunk_index)"
        TEXT chuong "ten chuong/muc cha neu co"
        TEXT dieu "so dieu, vd Dieu 7"
        TEXT khoan "so khoan neu tach theo khoan"
        INTEGER is_table "co bang bieu (0 | 1)"
        TEXT content "noi dung doan kem header ngu canh"
    }

    chunk_embeddings {
        TEXT chunk_id PK,FK "ma doan van ban"
        TEXT model_key PK "ten mo hinh embedding"
        INTEGER dim "so chieu vector"
        BLOB vector_blob "mang float32 nhi phan da cache"
    }

    chat_sessions {
        TEXT session_id PK "ma phien hoi thoai (GD 3)"
        TEXT title "tieu de tom tat phien tra cuu"
        TEXT created_at "thoi diem tao phien"
        TEXT updated_at "lan tuong tac gan nhat"
    }

    chat_logs {
        INTEGER log_id PK "ma luot hoi dap tu tang"
        TEXT session_id FK "thuoc phien nao (nullable, GD 3)"
        TEXT query "cau hoi hoac tinh huong nguoi dung"
        TEXT mode "hybrid | naive"
        INTEGER refused "co tu choi tra loi (0 | 1)"
        INTEGER used_crag "co dung tra cuu CRAG (0 | 1)"
        TEXT answer "noi dung cau tra loi"
        REAL latency_ms "thoi gian phan hoi (ms)"
        TEXT created_at "thoi diem ghi nhan"
    }

    chat_log_sub_queries {
        INTEGER sub_query_id PK "ma truy van con tu tang"
        INTEGER log_id FK "thuoc luot hoi dap nao"
        INTEGER seq_order UK "thu tu y phan ra (UNIQUE log_id, seq_order)"
        TEXT sub_query "noi dung truy van con chuan thuat ngu luat"
    }

    message_citations {
        TEXT citation_id PK "ma trich dan (GD 3)"
        INTEGER log_id FK "thuoc luot hoi dap nao"
        TEXT chunk_id FK "tro ve doan dieu khoan goc"
        INTEGER citation_index "thu tu nhan [Nguon N]"
        REAL bm25_score "diem tu khoa BM25"
        REAL vector_score "diem ngu nghia Vector"
        REAL rrf_score "diem hop nhat RRF"
        REAL rerank_score "diem xep hang lai cuoi cung"
    }

    eval_runs {
        TEXT eval_id PK "ma lan chay thuc nghiem (GD 4)"
        TEXT config_name "C1 | C2 | C3 | C4"
        INTEGER num_questions "so cau hoi kiem thu"
        REAL recall_at_5 "do phu top 5 dieu khoan"
        REAL mrr "thu hang nghich dao trung binh"
        REAL ndcg_at_5 "chat luong xep hang top 5"
        REAL refusal_accuracy "ty le tu choi dung ngoai pham vi"
        REAL avg_latency_ms "do tre trung binh (ms)"
        TEXT run_at "thoi diem thuc nghiem"
    }
```

## Entity Reference

| Bảng | Trạng thái | Mục đích | Khóa và ràng buộc chính |
| :--- | :--- | :--- | :--- |
| `legal_domains` | Đã triển khai (GĐ 1) | Danh mục 6 nhóm pháp luật Việt Nam cho bản Demo | `domain_id` (`PK`) |
| `documents` | Đã triển khai (GĐ 1) | Siêu dữ liệu và trạng thái hiệu lực văn bản quy phạm pháp luật | `doc_id` (`PK`), `so_hieu` (`UNIQUE`), `linh_vuc` (`FK`), `replaced_by_doc_id` (`FK` tự tham chiếu) |
| `chunks` | Đã triển khai (GĐ 1) | Phân đoạn văn bản (`structure` hoặc `fixed`), không lặp cột văn bản cha | `chunk_id` (`PK`), `doc_id` (`FK`), `UNIQUE(doc_id, strategy, chunk_index)` |
| `chunk_embeddings` | Đã triển khai (GĐ 1) | Cache vector nhị phân (`float32` BLOB) theo từng mô hình để không gọi lại API | `PK(chunk_id, model_key)`, `chunk_id` (`FK`) |
| `chat_logs` | Đã triển khai (GĐ 1) | Nhật ký câu hỏi, câu trả lời, chế độ tìm kiếm, cờ từ chối, cờ CRAG và độ trễ | `log_id` (`PK`); cột `session_id` (`FK` nullable) bổ sung ở GĐ 3 |
| `chat_log_sub_queries` | Đã triển khai (GĐ 1) | Từng truy vấn con nguyên tố tách từ tình huống đa hành vi (đảm bảo 1NF) | `sub_query_id` (`PK`), `log_id` (`FK`), `UNIQUE(log_id, seq_order)` |
| `chat_sessions` | Mở rộng (GĐ 3) | Gom nhóm các lượt hỏi đáp nhiều vòng (`multi-turn`) của người dùng | `session_id` (`PK`) |
| `message_citations` | Mở rộng (GĐ 3) | Truy vết từng nhãn `[Nguồn X]` về đoạn gốc và bảng điểm thành phần | `citation_id` (`PK`), `log_id` (`FK`), `chunk_id` (`FK`) |
| `eval_runs` | Mở rộng (GĐ 4) | Lưu kết quả thực nghiệm đối chứng Ablation Study (`C1-C4`) cho Dashboard | `eval_id` (`PK`) |

## Notes & Assumptions

### Đánh giá chuẩn hóa 1NF / 2NF / 3NF
- **1NF (Giá trị nguyên tố):** Mọi cột đều lưu giá trị đơn. Danh sách truy vấn con được tách từ cột đa trị sang bảng `chat_log_sub_queries` (không dùng chuỗi JSON trong `chat_logs`).
- **2NF (Không phụ thuộc bộ phận):** 8/9 bảng dùng khóa chính đơn (`PK`). Riêng bảng `chunk_embeddings` dùng khóa chính tổ hợp `(chunk_id, model_key)`; cả hai thuộc tính ngoài khóa là `dim` và `vector_blob` đều phụ thuộc đầy đủ vào cả `chunk_id` lẫn `model_key` nên đạt 2NF.
- **3NF (Không phụ thuộc bắc cầu):** Loại bỏ hoàn toàn `so_hieu`, `ten_van_ban`, `linh_vuc`, `trang_thai`, `source_url` khỏi bảng `chunks`; thông tin văn bản cha được lấy qua `INNER JOIN documents`. Tên và mô tả nhóm luật tách riêng vào `legal_domains`; quan hệ văn bản thay thế dùng khóa ngoại tự tham chiếu `replaced_by_doc_id`.

### Phi chuẩn hóa có kiểm soát (Controlled Denormalization) trong Vector DB
- Trên **Qdrant** (CSDL Vector phục vụ truy xuất tốc độ cao), hệ thống chủ động lưu kèm `strategy`, `linh_vuc`, `trang_thai` và `doc_id` trong **payload của vector** (có đánh keyword index) để lọc hiệu lực và lĩnh vực tức thì mà không cần join. Mỗi khi Quản trị viên đổi trạng thái hoặc xóa trong `documents`, backend đồng bộ lại payload Qdrant tương ứng.
- Mã nguồn SQLite thực tế nằm tại `backend/app/db/store.py` (6 bảng GĐ 1). Sơ đồ PlantUML đồng bộ 100% nằm tại [legal-rag-erd.puml](./legal-rag-erd.puml).
