---
type: srs-erd
feature: legal-rag
updated: 2026-12-25
---

# Tra cứu Pháp luật Việt Nam — Entity Relationship Diagram

> Scope: Mô hình dữ liệu nghiệp vụ cho kho văn bản pháp luật, phân đoạn điều khoản, lịch sử hội thoại và kết quả đánh giá thực nghiệm.

## Diagram

```mermaid
erDiagram
    LEGAL_DOCUMENT ||--o{ LEGAL_CHUNK : "duoc tach thanh"
    LEGAL_DOCUMENT ||--o{ LEGAL_DOCUMENT : "thay the boi"
    CHAT_SESSION ||--o{ CHAT_MESSAGE : "chua luot hoi dap"
    CHAT_MESSAGE ||--o{ MESSAGE_CITATION : "dan chieu"
    LEGAL_CHUNK ||--o{ MESSAGE_CITATION : "duoc trich dan trong"

    LEGAL_DOCUMENT {
        string doc_id PK "ma dinh danh duy nhat cua van ban"
        string replaced_by_doc_id FK "ma van ban thay the neu co"
        string so_hieu "so hieu van ban, vd 168/2024/ND-CP"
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
        string trang_thai "dong bo tu van ban cha"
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
        string sub_queries "danh sach truy van con da tach"
        string answer "noi dung cau tra loi"
        decimal latency_ms "thoi gian phan hoi (ms)"
        datetime created_at "thoi diem ghi nhan"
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
| `LEGAL_DOCUMENT` | Lưu siêu dữ liệu và trạng thái hiệu lực của văn bản quy phạm pháp luật | `doc_id`, `so_hieu`, `trang_thai`, `replaced_by_doc_id`, `source_url` |
| `LEGAL_CHUNK` | Lưu từng đoạn văn bản đã cắt theo chiến lược `structure` hoặc `fixed` | `chunk_id`, `doc_id`, `strategy`, `dieu`, `khoan`, `is_table` |
| `CHAT_SESSION` | Gom nhóm các lượt hỏi đáp nhiều vòng của người dùng | `session_id`, `title`, `updated_at` |
| `CHAT_MESSAGE` | Nhật ký câu hỏi, câu trả lời, truy vấn con, cờ từ chối và cờ CRAG | `message_id`, `session_id`, `mode`, `refused`, `used_crag`, `latency_ms` |
| `MESSAGE_CITATION` | Truy vết chính xác mỗi nhãn `[Nguồn X]` về đoạn văn bản và điểm số | `citation_id`, `message_id`, `chunk_id`, `bm25_score`, `vector_score`, `rerank_score` |
| `EVAL_RUN` | Lưu kết quả thực nghiệm đối chứng (Ablation Study) cho Dashboard và báo cáo | `eval_id`, `config_name`, `recall_at_5`, `mrr`, `ndcg_at_5`, `refusal_accuracy` |

## Notes & Assumptions

- Ở bản MVP hiện tại, SQLite đã cài sẵn `documents`, `chunks` và `chat_logs`. Các thực thể `CHAT_SESSION`, `MESSAGE_CITATION` và `EVAL_RUN` là thiết kế đích khi mở rộng hội thoại nhiều lượt và lưu lịch sử đánh giá ở Module 3, Module 4 và Module 6.
- Trường `trang_thai` trên `LEGAL_CHUNK` được đồng bộ từ `LEGAL_DOCUMENT` cha mỗi khi Quản trị viên đổi trạng thái hiệu lực để tăng tốc bộ lọc tìm kiếm.
- Vector nhúng (dense embeddings) được lưu trong Qdrant (hoặc bộ nhớ tạm khi chạy chế độ `memory`), liên kết với `LEGAL_CHUNK` qua `chunk_id`.
