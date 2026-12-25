---
type: srs-erd
feature: legal-rag
updated: 2026-12-25
---

# Tra cứu Pháp luật Việt Nam — Entity Relationship Diagram (Chuẩn 3NF)

> Scope: Mô hình dữ liệu quan hệ **đạt chuẩn 3NF** cho kho văn bản pháp luật, phân đoạn điều khoản, lịch sử hội thoại, truy vấn con và kết quả đánh giá thực nghiệm.

## Diagram

```mermaid
erDiagram
    LEGAL_DOCUMENT ||--o{ LEGAL_CHUNK : "duoc tach thanh"
    LEGAL_DOCUMENT ||--o{ LEGAL_DOCUMENT : "thay the boi"
    CHAT_SESSION ||--o{ CHAT_MESSAGE : "chua luot hoi dap"
    CHAT_MESSAGE ||--o{ CHAT_SUB_QUERY : "tach thanh"
    CHAT_MESSAGE ||--o{ MESSAGE_CITATION : "dan chieu"
    LEGAL_CHUNK ||--o{ MESSAGE_CITATION : "duoc trich dan trong"

    LEGAL_DOCUMENT {
        string doc_id PK "ma dinh danh duy nhat cua van ban"
        string replaced_by_doc_id FK "ma van ban thay the neu co"
        string so_hieu UK "so hieu duy nhat, vd 168/2024/ND-CP"
        string ten_van_ban "ten day du cua van ban"
        string loai_van_ban "Luat | Nghi dinh | Thong tu | Quyet dinh"
        string linh_vuc "giao_thong | lao_dong | khac"
        date ngay_ban_hanh "ngay ky ban hanh"
        date ngay_hieu_luc "ngay bat dau co hieu luc"
        string trang_thai "con_hieu_luc | sua_doi | het_hieu_luc"
        string source_url "link nguon chinh thong vbpl.vn"
        string filename "ten file goc da tai len"
        datetime created_at "thoi diem nap vao he thong"
    }

    LEGAL_CHUNK {
        string chunk_id PK "ma dinh danh doan van ban"
        string doc_id FK "thuoc van ban nao"
        string strategy "structure | fixed"
        string chuong "ten chuong cha neu co"
        string dieu "so dieu, vd Dieu 7"
        string khoan "so khoan neu tach theo khoan"
        boolean is_table "danh dau doan chua bang bieu"
        int chunk_index "thu tu doan trong van ban"
        string content "noi dung doan kem header ngu canh"
    }

    CHAT_SESSION {
        string session_id PK "ma phien hoi thoai"
        string title "tieu de tom tat phien tra cuu"
        datetime created_at "thoi diem tao phien"
        datetime updated_at "lan tuong tac gan nhat"
    }

    CHAT_MESSAGE {
        string message_id PK "ma luot hoi dap"
        string session_id FK "thuoc phien nao"
        string query "cau hoi hoac tinh huong nguoi dung"
        string mode "hybrid | naive"
        boolean refused "co tu choi tra loi chong ao giac"
        boolean used_crag "co dung tra cuu truc tuyen CRAG"
        string answer "noi dung cau tra loi"
        decimal latency_ms "thoi gian phan hoi (ms)"
        datetime created_at "thoi diem ghi nhan"
    }

    CHAT_SUB_QUERY {
        string sub_query_id PK "ma truy van con"
        string message_id FK "thuoc luot hoi dap nao"
        int seq_order "thu tu y da phan ra"
        string sub_query "noi dung truy van con chuan thuat ngu luat"
    }

    MESSAGE_CITATION {
        string citation_id PK "ma trich dan"
        string message_id FK "thuoc luot tra loi nao"
        string chunk_id FK "tro ve doan dieu khoan goc"
        int citation_index "thu tu nhan [Nguon N]"
        decimal bm25_score "diem tu khoa BM25"
        decimal vector_score "diem ngu nghia Vector"
        decimal rrf_score "diem hop nhat RRF"
        decimal rerank_score "diem xep hang lai cuoi cung"
    }

    EVAL_RUN {
        string eval_id PK "ma lan chay thuc nghiem"
        string config_name "C1 | C2 | C3 | C4"
        int num_questions "so cau hoi kiem thu"
        decimal recall_at_5 "do phu top 5 dieu khoan"
        decimal mrr "thu hang nghich dao trung binh"
        decimal ndcg_at_5 "chat luong xep hang top 5"
        decimal refusal_accuracy "ty le tu choi dung ngoai pham vi"
        decimal avg_latency_ms "do tre trung binh (ms)"
        datetime run_at "thoi diem thuc nghiem"
    }
```

## Entity Reference

| Entity | Purpose | Key attributes |
| --- | --- | --- |
| `LEGAL_DOCUMENT` | Lưu siêu dữ liệu và trạng thái hiệu lực của văn bản quy phạm pháp luật | `doc_id`, `so_hieu` (`UNIQUE`), `trang_thai`, `replaced_by_doc_id` |
| `LEGAL_CHUNK` | Lưu từng đoạn văn bản đã cắt (`structure` hoặc `fixed`), không lặp thông tin từ văn bản cha | `chunk_id`, `doc_id`, `strategy`, `dieu`, `khoan`, `is_table` |
| `CHAT_SESSION` | Gom nhóm các lượt hỏi đáp nhiều vòng của người dùng | `session_id`, `title`, `updated_at` |
| `CHAT_MESSAGE` | Nhật ký câu hỏi, câu trả lời, chế độ tìm kiếm, cờ từ chối và cờ CRAG | `message_id`, `session_id`, `mode`, `refused`, `used_crag`, `latency_ms` |
| `CHAT_SUB_QUERY` | Lưu từng truy vấn con nguyên tố được phân rã từ câu hỏi tình huống (đảm bảo 1NF) | `sub_query_id`, `message_id`, `seq_order`, `sub_query` |
| `MESSAGE_CITATION` | Truy vết chính xác mỗi nhãn `[Nguồn X]` về đoạn văn bản và điểm số | `citation_id`, `message_id`, `chunk_id`, `bm25_score`, `vector_score`, `rerank_score` |
| `EVAL_RUN` | Lưu kết quả thực nghiệm đối chứng (Ablation Study) cho Dashboard và báo cáo | `eval_id`, `config_name`, `recall_at_5`, `mrr`, `ndcg_at_5`, `refusal_accuracy` |

## Notes & Assumptions

### Đánh giá chuẩn hóa 1NF / 2NF / 3NF
- **1NF (Giá trị nguyên tố):** Mọi cột đều lưu giá trị đơn. Danh sách truy vấn con đã được tách từ cột đa trị `sub_queries` sang bảng `CHAT_SUB_QUERY`.
- **2NF (Không phụ thuộc bộ phận):** Tất cả 7 bảng đều dùng khóa chính đơn (`PK`), do đó tự động loại bỏ hoàn toàn phụ thuộc hàm bộ phận.
- **3NF (Không phụ thuộc bắc cầu):** Đã loại bỏ `so_hieu`, `ten_van_ban`, `trang_thai`, `source_url` khỏi `LEGAL_CHUNK`; mọi thông tin văn bản cha được lấy qua `INNER JOIN LEGAL_DOCUMENT`. Quan hệ văn bản thay thế dùng khóa ngoại tự tham chiếu `replaced_by_doc_id` thay vì chuỗi tự do.

### Phi chuẩn hóa có kiểm soát (Controlled Denormalization) trong Vector DB
- Riêng trên **Qdrant** (CSDL Vector phục vụ truy xuất tốc độ cao), hệ thống chủ động lưu kèm `trang_thai` và `strategy` trong **payload của vector** để lọc hiệu lực tức thì khi tìm kiếm ngữ nghĩa mà không cần join. Mỗi khi Quản trị viên đổi trạng thái trong `LEGAL_DOCUMENT`, backend đồng bộ lại payload Qdrant tương ứng.
- Trong mã nguồn SQLite hiện tại (`backend/app/db/store.py`), 4 bảng đã được chuẩn hóa 3NF gồm `documents`, `chunks`, `chat_logs` và `chat_log_sub_queries`. Các bảng `CHAT_SESSION`, `MESSAGE_CITATION` và `EVAL_RUN` là thiết kế đích cho các nâng cấp hội thoại nhiều lượt và lưu lịch sử thực nghiệm.
