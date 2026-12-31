# PHÂN CHIA 6 MODULE CÔNG VIỆC (`MODULES.md`)

> **Mục tiêu:** Chia dự án thành **6 module độc lập**, ánh xạ thẳng tới từng file trong repository để **3 thành viên làm việc song song mà không xung đột code**.  
> **Tài liệu liên quan:** [README.md](README.md) · [PLAN.md](PLAN.md) · [TONG_QUAN_DE_TAI.md](TONG_QUAN_DE_TAI.md)

---

## 1. Sơ đồ phân bổ cho nhóm 3 người

| Thành viên | Nhánh Git | Module phụ trách | Trọng tâm |
| :--- | :--- | :--- | :--- |
| **Thành viên 1** | `feat/ai-rag` | **Module 1 + Module 2** | Dữ liệu thật, Chunking, Hybrid Search, Reranker, Thực nghiệm |
| **Thành viên 2** | `feat/backend-api` | **Module 3 + Module 4** | Qdrant/SQLite, Auth Admin, Gemini/CRAG, Streaming SSE, API |
| **Thành viên 3** | `feat/frontend-ui` | **Module 5 + Module 6** | Giao diện Chat/So sánh/Quản trị, Dashboard biểu đồ, Sơ đồ và Báo cáo |

---

## 2. Chi tiết 6 Module

### Module 1: Tiền xử lý và Cắt đoạn Văn bản Pháp lý *(Thành viên 1)*
- **File phụ trách:** `data/raw/`, `backend/app/rag/parser.py`, `backend/app/rag/chunker.py`, `backend/app/rag/tokenizer.py`
- **Đầu việc:**
  - [ ] Tải cụm văn bản toàn văn sạch từ `vbpl.vn` / `vanban.chinhphu.vn` (Giao thông đường bộ hoặc Lao động) thay cho 2 file mẫu hiện tại.
  - [ ] Nâng cấp `parser.py` xử lý sạch bảng biểu nhiều dòng/nhiều trang trong DOCX/PDF và lọc header/footer rác.
  - [ ] Nâng cấp `chunker.py` hỗ trợ đầy đủ `Chương → Mục → Điều → Khoản → Điểm (a, b, c)` và **Parent-Child Chunking** (tìm theo Khoản, nạp ngữ cảnh toàn Điều).
  - [ ] Mở rộng từ điển từ ghép pháp lý tiếng Việt trong `tokenizer.py` cho BM25.
- **Tiêu chí xong (DoD):** Nạp sạch 100% cụm luật thật, không vỡ bảng, xem trước chunks trên giao diện Admin đúng cấu trúc Điều/Khoản.

### Module 2: Lõi Truy xuất Hybrid RAG, Phân tích Tình huống và Đánh giá *(Thành viên 1)*
- **File phụ trách:** `backend/app/rag/embeddings.py`, `backend/app/rag/retriever.py`, `backend/app/rag/reranker.py`, `backend/app/rag/query_analyzer.py`, `data/eval/`, `eval/run_ablation.py`, `backend/tests/test_rag_pipeline.py`
- **Đầu việc:**
  - [ ] Bật Embedding thật (`gemini-embedding-001`) và Reranker thật (Jina/Cohere API) thay cho chế độ offline.
  - [ ] Tối ưu **Query Router và Query Decomposition** cho câu hỏi tình huống 3-5 hành vi.
  - [ ] Tinh chỉnh `RERANK_CONFIDENCE_THRESHOLD` để đẩy **Refusal Accuracy** từ `50%` lên **≥ 85-90%**.
  - [ ] Xây **Golden Dataset (60-80 câu hỏi thật)** và mở rộng `run_ablation.py` đo thêm `Faithfulness`, `Answer Relevancy`, `Citation Accuracy`.
- **Tiêu chí xong (DoD):** Xuất xong `eval/ablation_results.json` chứng minh `C4` vượt trội `C1` trên bộ luật thật; toàn bộ `pytest` pass.

### Module 3: Lưu trữ, Qdrant và Quản trị Tri thức *(Thành viên 2)*
- **File phụ trách:** `docker-compose.yml`, `backend/app/config.py`, `backend/app/db/store.py`, `backend/app/api/routes_documents.py`, `backend/app/api/routes_health.py`
- **Đầu việc:**
  - [ ] Vận hành ổn định **Qdrant qua Docker** (`VECTOR_BACKEND=qdrant`), đảm bảo đồng bộ thêm/xóa/đổi trạng thái hiệu lực giữa SQLite và Qdrant.
  - [ ] Bổ sung bộ lọc truy vấn nâng cao (`linh_vuc`, `loai_van_ban`, `so_hieu`, `trang_thai`).
  - [ ] Thêm xác thực nhẹ (Admin token/đăng nhập) bảo vệ các endpoint upload, đổi hiệu lực và xóa văn bản.
  - [ ] Xử lý lỗi biên (file quá lớn, PDF scan không trích được chữ, mất kết nối Qdrant).
- **Tiêu chí xong (DoD):** Upload/xóa/đổi hiệu lực đồng bộ 100% trên Qdrant + SQLite, API không lỗi 500 với file lỗi.

### Module 4: Điều phối LLM, Streaming, CRAG và Hội thoại *(Thành viên 2)*
- **File phụ trách:** `backend/app/rag/llm.py`, `backend/app/rag/pipeline.py`, `backend/app/api/routes_chat.py`, `backend/app/schemas.py`, `backend/app/main.py`
- **Đầu việc:**
  - [ ] Bật **Gemini API (`gemini-2.5-flash`)**, tinh chỉnh System Prompt ép trích dẫn đúng `[Nguồn 1]`, `[Nguồn 2]` và cấm suy diễn ngoài ngữ cảnh.
  - [ ] Nâng cấp `/api/chat` hỗ trợ **Streaming SSE** để trả chữ theo thời gian thực.
  - [ ] Thêm **lịch sử hội thoại nhiều lượt (multi-turn)** (`GET/POST/DELETE /api/sessions`) lưu trong SQLite.
  - [ ] Kiểm thử nhánh **Corrective RAG (CRAG)** qua Google Search Grounding (ưu tiên `vbpl.vn`, `vanban.chinhphu.vn`) và thêm endpoint trả `eval/ablation_results.json` cho Frontend.
- **Tiêu chí xong (DoD):** Chat stream mượt, trích dẫn khớp nguồn, lưu/mở lại được phiên chat cũ, nhánh CRAG và Compare chạy ổn định.

### Module 5: Giao diện Tra cứu, Tình huống và So sánh *(Thành viên 3)*
- **File phụ trách:** `frontend/src/App.tsx`, `frontend/src/api.ts`, `frontend/src/types.ts`, `frontend/src/components/ChatView.tsx`, `frontend/src/components/CompareView.tsx`
- **Đầu việc:**
  - [ ] Nâng cấp `ChatView.tsx`: nhận Streaming SSE, sidebar lịch sử hội thoại, bộ lọc lĩnh vực/loại văn bản, bôi sáng đoạn trích trong panel nguyên văn và link `vbpl.vn`.
  - [ ] Nâng cấp `CompareView.tsx`: làm rõ điểm khác biệt **Naive RAG vs. Hybrid RAG** (bảng điểm `BM25 / Vector / RRF / Rerank`, số điều khoản phủ được, thời gian phản hồi) để demo hội đồng.
  - [ ] Hiển thị rõ banner miễn trừ trách nhiệm tư vấn pháp lý và nhãn `[Nguồn tra cứu trực tuyến - CRAG]`.
- **Tiêu chí xong (DoD):** UI mượt trên desktop/mobile, `npm run build` 0 lỗi, demo tình huống nhiều hành vi trực quan.

### Module 6: Giao diện Quản trị, Dashboard Đánh giá, Sơ đồ và Báo cáo *(Thành viên 3)*
- **File phụ trách:** `frontend/src/components/DocumentsView.tsx`, `frontend/src/components/EvalDashboardView.tsx` *(tạo mới)*, `docs/`, `README.md`
- **Đầu việc:**
  - [ ] Hoàn thiện `DocumentsView.tsx`: form đăng nhập Admin, thanh trạng thái upload/index, lọc danh sách văn bản, đối chiếu chunks `structure` vs `fixed`.
  - [ ] Xây tab **Dashboard Đánh giá** hiển thị biểu đồ so sánh 4 cấu hình Ablation Study từ API của Module 4.
  - [ ] Dùng bộ **11 Diagram Skills** cục bộ (`.agents/skills/`) vẽ bộ sơ đồ chuẩn cho báo cáo (Use Case, Sequence, Activity Swimlane, ERD, Kiến trúc).
  - [ ] Tổng hợp số liệu thực nghiệm, viết báo cáo, làm slide và quay video demo dự phòng.
- **Tiêu chí xong (DoD):** Đầy đủ giao diện quản trị + biểu đồ + bộ sơ đồ báo cáo + video demo.

---

## 3. Quy tắc ghép code không xung đột (Zero-Conflict)

1. **Hợp đồng chung duy nhất:** `backend/app/schemas.py` ↔ `frontend/src/types.ts`. Trước khi đổi tên/kiểu field JSON, Thành viên 2 báo cho Thành viên 1 và 3 cập nhật đồng bộ.
2. **Ranh giới file tách bạch:** 3 thành viên hầu như không sửa trùng file nhau, ngoại trừ `backend/app/rag/pipeline.py` (Thành viên 1 gọi hàm RAG con, Thành viên 2 ghép streaming/session).
3. **Không push thẳng vào `main`:** Tạo nhánh tính năng theo bảng trên và mở Pull Request (PR) để thành viên khác kiểm tra trước khi merge.

---

## 4. Mốc tích hợp hàng tuần (Merge vào `main`)

| Tuần | Mốc bàn giao chung |
| :--- | :--- |
| **Tuần 1** | Văn bản pháp luật thật + Qdrant Docker + Gemini API chạy thông end-to-end. |
| **Tuần 2** | Parent-Child Chunking + Streaming SSE + Lịch sử hội thoại + Giao diện tra cứu/so sánh mới. |
| **Tuần 3** | Golden Dataset 60-80 câu + Ablation Study đầy đủ + Tab Dashboard biểu đồ đánh giá. |
| **Tuần 4** | Đóng băng code, hoàn thiện sơ đồ, báo cáo, slide bảo vệ và video demo dự phòng. |
