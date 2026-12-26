# TIẾN ĐỘ DỰ ÁN & KẾ HOẠCH TRIỂN KHAI TIẾP THEO (`PLAN.md`)

> **Đề tài:** Xây dựng hệ thống Web tra cứu, phân tích tình huống và hỏi đáp văn bản pháp luật Việt Nam ứng dụng Hybrid RAG  
> **Định hướng:** `Website + AI (NLP / Hybrid RAG)`  
> **Quy mô:** Nhóm 3 thành viên | **Thời gian:** 4 tuần | **Phần cứng chính:** Laptop AMD Ryzen 9 6900HX + RTX 3050 Ti 4GB  
> **Tài liệu liên quan:** [README.md](README.md) · [MODULES.md](MODULES.md) · [TONG_QUAN_DE_TAI.md](TONG_QUAN_DE_TAI.md)

---

## 1. Những gì đã hoàn thành (Mốc MVP ban đầu — ~35–40% tiến độ)

Dự án đã được dựng thành **một khối thống nhất tại `d:\uneti\ttck`**, chạy thông end-to-end từ khâu nạp tài liệu → truy xuất → so sánh → giao diện Web:

### 1.1. Tài liệu & Cấu hình gốc
- [TONG_QUAN_DE_TAI.md](TONG_QUAN_DE_TAI.md): Tổng quan đề tài chuyên sâu mảng **Pháp luật Việt Nam** (vấn đề thực tiễn + kỹ thuật Naive RAG, mục tiêu, phạm vi, so sánh 2 cụm văn bản luật, kiến trúc Mermaid, lộ trình 4 tuần & câu hỏi phản biện).
- [README.md](README.md): Hướng dẫn cài đặt chi tiết trên Windows PowerShell, sơ đồ kiến trúc, bảng cấu hình `.env`, API docs và tuyên bố miễn trừ trách nhiệm pháp lý.
- [.env.example](.env.example), [docker-compose.yml](docker-compose.yml) (dịch vụ `Qdrant`), [.gitignore](.gitignore).

### 1.2. Backend FastAPI & Lõi Hybrid RAG (`backend/`)
- **API & Lưu trữ:**
  - `app/api/routes_health.py` (`GET /api/health`)
  - `app/api/routes_documents.py` (`GET`, `POST /upload`, `POST /seed-sample`, `GET /{doc_id}/chunks`, `PATCH /{doc_id}/status`, `DELETE /{doc_id}`)
  - `app/api/routes_chat.py` (`POST /api/chat`, `POST /api/compare`)
  - `app/db/store.py`: SQLite lưu metadata văn bản, chunks và log truy vấn (đã xử lý đóng kết nối sạch trên Windows).
- **Pipeline RAG (`app/rag/`):**
  - `parser.py`: Đọc `.txt`, `.md`, `.docx` (chuyển bảng biểu sang Markdown table), `.pdf` text-based.
  - `chunker.py`: Cài đặt song song **Fixed-size Chunking** (Baseline) và **Structure-aware Chunking** (tách theo `Chương → Điều → Khoản`, giữ bảng biểu `is_table=True`, ghép header ngữ cảnh cha `[Số hiệu | Chương | Điều]`).
  - `tokenizer.py`: Chuẩn hóa văn bản tiếng Việt + tách từ ghép pháp lý (`giấy_phép_lái_xe`, `nồng_độ_cồn`, `vi_phạm_hành_chính`, `tạm_giữ_phương_tiện`...).
  - `embeddings.py`: Hỗ trợ `local_hash` (chạy ngay offline) và `gemini` (`gemini-embedding-001` qua SDK `google-genai`).
  - `retriever.py`: **BM25 (`BM25Okapi`) + Dense Vector (`memory` / `Qdrant`) + RRF**, kèm bộ lọc trạng thái `con_hieu_luc`.
  - `reranker.py`: Hỗ trợ `lexical` (offline) và `jina` (Jina Rerank API).
  - `query_analyzer.py`: **Query Router & Query Decomposition** cho tình huống đa hành vi (gọi song song bằng `asyncio.gather`).
  - `llm.py`: Hỗ trợ `mock` (trích xuất cục bộ), `gemini` (`gemini-2.5-flash`) ép trích dẫn `[Nguồn X]`, và nhánh mở rộng **Corrective RAG (CRAG)** qua Google Search Grounding ưu tiên `vbpl.vn`, `vanban.chinhphu.vn`.
  - `pipeline.py`: Điều phối toàn bộ Ingestion, Query, ngưỡng tin cậy chống ảo giác và Compare.

### 1.3. Frontend React + Vite + TypeScript + Tailwind (`frontend/`)
- `ChatView.tsx`: Tra cứu & phân tích tình huống, công tắc lọc hiệu lực & CRAG, hiển thị truy vấn con đã phân rã, chip trích dẫn tương tác `[Nguồn X]` và panel xem nguyên văn điều luật + link nguồn gốc.
- `CompareView.tsx`: Màn hình chia đôi đối chiếu **Naive RAG vs. Hybrid RAG** kèm bảng điểm `BM25 / Vector / RRF / Rerank / Latency`.
- `DocumentsView.tsx`: Nạp nhanh dữ liệu mẫu, upload văn bản kèm metadata pháp lý, chuyển đổi trạng thái hiệu lực (`Còn hiệu lực` / `Hết hiệu lực`), xem trước chunks (`structure` / `fixed`) và xóa văn bản.

### 1.4. Dữ liệu mẫu, Kiểm thử & Thực nghiệm đã xác minh
- Dữ liệu mẫu kiểm thử cấu trúc: `data/raw/mau_nd_168_2024_gtdb.txt` (`con_hieu_luc`), `data/raw/mau_nd_100_2019_gtdb.txt` (`het_hieu_luc`), `data/eval/golden_dataset.sample.json` (10 câu hỏi phủ 6 nhóm).
- **Backend pytest (`backend/tests/test_rag_pipeline.py`):** `5/5 passed` (`1.99s`).
- **Frontend build (`tsc && vite build`):** Thành công (`0` lỗi, `0` vulnerabilities).
- **Ablation Study mẫu (`eval/run_ablation.py` → `eval/ablation_results.json`):**

| Cấu hình | Recall@5 | MRR | NDCG@5 | Refusal Acc | Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `C1_Naive_Fixed_Vector` | 0.9583 | 0.7500 | 0.8029 | 0.00% | 0.35 |
| `C2_Structure_Vector` | 1.0000 | 0.9375 | 0.9321 | 0.00% | 0.45 |
| `C3_Structure_Hybrid_RRF` | 1.0000 | 0.9375 | 0.9498 | 0.00% | 0.57 |
| `C4_Full_Hybrid_Rerank_Decomp` | 1.0000 | 1.0000 | 0.9959 | 50.00% | 12.69 |

### 1.5. Bộ cấu hình Antigravity Skills (`.agents/`)
- Đã chuyển đổi và cài đặt đầy đủ vào `.agents/`: **72 GSD skills** + **11 Diagram skills** (`activity`, `activity-swimlane`, `bpmn`, `d2-activity`, `d2-architect`, `d2-erd`, `dbdiagram`, `erd`, `sequence`, `state`, `usecase-diagram`), **10 rules**, **6 templates**, `mermaid-verify.mjs`, `diagram-reviewer.md`.
- Toàn bộ đường dẫn cũ đã chuẩn hóa sang `d:/uneti/ttck/.agents/` và `.agents/`; frontmatter 11 diagram skills chỉ giữ `name` + `description`.

---

## 2. Kế hoạch triển khai tiếp theo (5 giai đoạn đến khi deploy & bảo vệ)

### Giai đoạn 1 — Dữ liệu thật & Bật AI / Qdrant thật *(Ưu tiên cao nhất)*
- [ ] Chốt **1 cụm văn bản pháp luật chính thức**:
  - *Khuyên dùng:* `Luật TTATGTĐB 36/2024/QH15` + `Nghị định 168/2024/NĐ-CP` + `Nghị định 151/2024/NĐ-CP` (+ `Nghị định 100/2019/NĐ-CP` gắn `het_hieu_luc` để demo lọc hiệu lực).
  - *Hoặc:* `Bộ luật Lao động 45/2019/QH14` + `Nghị định 145/2020/NĐ-CP` + `Nghị định 12/2022/NĐ-CP`.
- [ ] Tải toàn văn sạch (DOCX/HTML/PDF text-based) từ `vbpl.vn` / `vanban.chinhphu.vn` và kiểm tra lỗi bảng biểu, tiêu đề, ký tự lạ.
- [ ] Khởi động Qdrant bằng Docker (`docker compose up -d`), đặt `VECTOR_BACKEND=qdrant` trong `.env`.
- [x] Điền `GEMINI_API_KEY` cục bộ (`LLM_PROVIDER=gemini`, `EMBEDDING_PROVIDER=gemini`) và kiểm thử thành công end-to-end với dữ liệu mẫu.
- [ ] Cấu hình Reranker thật (`JINA_API_KEY` hoặc Cohere API) để nâng độ chính xác xếp hạng lại.
- [ ] Nâng cấp `parser.py` & `chunker.py` xử lý văn bản dài thực tế: hỗ trợ cấp `Mục`, `Điểm a), b), c)`, **Parent-Child Chunking** (tìm theo Khoản, nạp ngữ cảnh toàn Điều) và xử lý bảng nhiều trang.

### Giai đoạn 2 — Tối ưu lõi Hybrid RAG & Kiểm soát ảo giác
- [ ] Tinh chỉnh `RERANK_CONFIDENCE_THRESHOLD` trên dữ liệu thật để nâng **Refusal Accuracy** từ `50%` (offline mẫu) lên **≥ 85–90%**.
- [ ] Mở rộng từ điển thuật ngữ ghép pháp lý & bảng ánh xạ văn nói → thuật ngữ luật trong `tokenizer.py` và `query_analyzer.py`.
- [ ] Kiểm thử sâu **Query Decomposition** với các tình huống đa hành vi (3–5 lỗi trong 1 câu hỏi) và đo độ trễ.
- [ ] Kiểm thử nhánh **Corrective RAG (CRAG)** qua Google Search Grounding (đảm bảo chỉ ưu tiên nguồn `vbpl.vn`, `vanban.chinhphu.vn` và gắn nhãn `[Nguồn tra cứu trực tuyến]` rõ ràng).

### Giai đoạn 3 — Hoàn thiện ứng dụng Web & Trải nghiệm người dùng
- [ ] Bổ sung **Streaming SSE** cho `/api/chat` để câu trả lời hiển thị mượt theo thời gian thực.
- [ ] Thêm **lịch sử hội thoại nhiều lượt (multi-turn)** lưu trong DB chuẩn 3NF và xem lại phiên hỏi đáp cũ.
- [ ] Thêm bộ lọc tra cứu nâng cao (theo `linh_vuc`, `loai_van_ban`, `so_hieu`, `trang_thai`).
- [ ] Thêm xác thực/đăng nhập nhẹ bảo vệ trang Quản trị tài liệu.
- [ ] Thêm tab **Dashboard Đánh giá** đọc `eval/ablation_results.json` và hiển thị biểu đồ so sánh ngay trên giao diện Web.

### Giai đoạn 4 — Thực nghiệm báo cáo, Sơ đồ & Bảo vệ
- [ ] Mở rộng `Golden Dataset` lên **60–80 câu hỏi có gán nhãn** trên bộ văn bản thật (đủ 6 nhóm: tra cứu trực tiếp, paraphrase đời thường, tình huống đa điều khoản, bảng biểu, lọc hiệu lực và ngoài phạm vi).
- [ ] Mở rộng `eval/run_ablation.py` đo thêm chỉ số Generation: `Faithfulness`, `Answer Relevancy`, `Citation Accuracy` (kết hợp LLM-as-a-Judge / RAGAS và chấm tay chéo).
- [x] Hoàn thiện bộ tài liệu BA & biểu đồ cốt lõi trong `docs/legal-rag/` (`SRS`, `Use Case UML`, `Activity Swimlane`, `2 Sequence`, `ERD chuẩn 3NF`, `State Diagram`).
- [ ] *(Tùy chọn)* Bổ sung sơ đồ kiến trúc tổng thể (`d2-architect`) và xuất ảnh PNG chèn trực tiếp vào báo cáo Word/Slide.
- [ ] Hoàn thiện báo cáo, slide bảo vệ và quay **video demo dự phòng** (phòng sự cố mạng/quota API).

### Giai đoạn 5 — Triển khai lên Web thật (Deployment & Tên miền) *(Trước bảo vệ 5–7 ngày)*
- [ ] **Chuẩn bị code cho môi trường Production:**
  - Cập nhật `frontend/src/api.ts` đọc biến `VITE_API_BASE_URL` và khai báo URL Frontend thật vào `CORS_ORIGINS` trên Backend.
  - Bổ sung hỗ trợ `QDRANT_API_KEY` trong `backend/app/config.py` và `retriever.py` (nếu dùng Qdrant Cloud).
  - Bật xác thực Admin Token cho các API quản trị (`POST /upload`, `PATCH /status`, `DELETE`) để tránh người lạ sửa/xóa dữ liệu.
  - Thêm giới hạn tần suất (Rate Limiting) cho `/api/chat` và `/api/compare` để bảo vệ quota `GEMINI_API_KEY`.
  - Chuyển `store.py` sang PostgreSQL (Neon/Supabase) nếu dùng Render Free, hoặc mount Docker Volume nếu chạy trên VPS.
- [ ] **Deploy lên Server / Hosting (chọn 1 trong 2 phương án):**
  - *Phương án 1 (Miễn phí 100% — khuyên dùng):* Frontend trên **Vercel** (`Root: frontend`) + Backend trên **Render** (`Root: backend`, điền biến môi trường `GEMINI_API_KEY` trên dashboard) + **Qdrant Cloud** (Free 1GB) + **Neon/Supabase** (PostgreSQL Free). *(Lưu ý: Render Free ngủ đông sau 15 phút không truy cập — mở sẵn web 1 phút trước khi demo.)*
  - *Phương án 2 (Ổn định nhất khi bảo vệ):* Đóng gói `frontend` (Nginx) + `backend` (FastAPI) + `qdrant` vào `docker-compose.yml` trên 1 VPS Linux (tận dụng **GitHub Student Developer Pack** hoặc VPS 2 vCPU / 4GB RAM) kèm **Caddy** tự cấp HTTPS.
- [ ] **Gắn tên miền (Tùy chọn):**
  - Dùng ngay đường dẫn HTTPS miễn phí do Vercel cấp (ví dụ `https://hethongphapluat.vercel.app`), **hoặc** đăng ký tên miền riêng (sinh viên Việt Nam có thể đăng ký `.id.vn` miễn phí 2 năm qua VNNIC) rồi trỏ bản ghi DNS về Server/Vercel đã deploy.
- [ ] **Kiểm thử & Bảo mật sau Deploy:**
  - Mở kiểm tra thực tế trên cả điện thoại và laptop, tạo mã QR gắn lên slide để hội đồng quét dùng thử trực tiếp.
  - Xoay/thu hồi API key cũ đã từng chia sẻ lúc phát triển trước khi bàn giao hoặc công khai.

---

## 3. Phân công nhóm 3 người & Quy ước nhánh Git

| Thành viên | Nhánh làm việc gợi ý | Trách nhiệm chính |
| :--- | :--- | :--- |
| **Người 1 (AI / RAG & Thực nghiệm)** | `feat/ai-rag` | Dữ liệu thật `vbpl.vn`, `parser.py`, `chunker.py` (Parent-Child), `tokenizer.py`, `reranker.py`, `query_analyzer.py`, `Golden Dataset` 60–80 câu, `eval/run_ablation.py`. |
| **Người 2 (Backend & Infra)** | `feat/backend-api` | Docker Qdrant, `store.py`, API Streaming SSE, lịch sử hội thoại multi-turn, CRAG grounding, xác thực trang Admin, Rate Limiting & cấu hình deploy Backend. |
| **Người 3 (Frontend, Sơ đồ & Báo cáo)** | `feat/frontend-ui` | Hoàn thiện `ChatView`, `CompareView`, `DocumentsView`, tab biểu đồ đánh giá, deploy Frontend Vercel, tổng hợp báo cáo & slide. |

> **Quy tắc Git:** Không push trực tiếp vào `main` khi làm song song — tạo nhánh tính năng, mở Pull Request (PR) vào `dev` để kiểm thử chung trước khi merge vào `main`.

---

## 4. Checklist & Lệnh đưa dự án lên GitHub

### Trước khi push — kiểm tra bắt buộc
- [x] Không commit `.env` chứa API key thật (chỉ commit `.env.example`).
- [x] Đã ignore `backend/.venv/`, `frontend/node_modules/`, `frontend/dist/`, `*.db`, `qdrant_storage/`, `.pytest_cache/`, `.agents/`.
- [x] Đã đẩy mã nguồn dự án lên repo GitHub: `https://github.com/LeeTuann/hethongphapluat.git` (`main`, `dev`, `feat/ai-rag`, `feat/backend-api`, `feat/frontend-ui`).

### Lưu ý khi thành viên khác clone repo về máy
```powershell
git clone https://github.com/<tai-khoan-cua-ban>/<ten-repo>.git
cd <ten-repo>
Copy-Item .env.example .env
# Cài backend & frontend theo hướng dẫn chi tiết trong README.md
```
