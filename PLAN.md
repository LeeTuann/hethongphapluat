# TIẾN ĐỘ DỰ ÁN VÀ KẾ HOẠCH TRIỂN KHAI TIẾP THEO (`PLAN.md`)

> **Đề tài:** Xây dựng hệ thống Web tra cứu, phân tích tình huống và hỏi đáp văn bản pháp luật Việt Nam ứng dụng Hybrid RAG  
> **Định hướng:** `Website + AI (NLP / Hybrid RAG)`  
> **Quy mô:** Nhóm 3 thành viên | **Thời gian:** 4 tuần | **Phần cứng chính:** Laptop AMD Ryzen 9 6900HX + RTX 3050 Ti 4GB  
> **Tài liệu liên quan:** [README.md](README.md) · [MODULES.md](MODULES.md) · [TONG_QUAN_DE_TAI.md](TONG_QUAN_DE_TAI.md) · [SRS](docs/legal-rag/srs/legal-rag-spec.md)

> **Quy ước ưu tiên:**  
> - **`[P0]` Bắt buộc:** Lõi ăn điểm khi bảo vệ, ưu tiên hoàn thành trước.  
> - **`[P1]` Mở rộng:** Nâng chất lượng sản phẩm, triển khai sau khi toàn bộ `[P0]` đã ổn định.

---

## 1. Những gì đã hoàn thành (~50-55% tiến độ)

Dự án đã hoàn tất phần nền tảng, phân tích nghiệp vụ BA, chuẩn hóa CSDL 3NF, kết nối thành công Gemini API thật và chạy thông end-to-end:

### 1.1. Tài liệu dự án, Phân tích BA và Biểu đồ
- [TONG_QUAN_DE_TAI.md](TONG_QUAN_DE_TAI.md), [README.md](README.md), [MODULES.md](MODULES.md) (phân chia 6 module cho nhóm 3 người).
- [.env.example](.env.example), [docker-compose.yml](docker-compose.yml) (dịch vụ `Qdrant`), [.gitignore](.gitignore).
- **Bộ tài liệu BA và biểu đồ chuẩn trong `docs/legal-rag/`:**
  - Đặc tả nghiệp vụ SRS: [legal-rag-spec.md](docs/legal-rag/srs/legal-rag-spec.md) (4 actors, 10 FR, 7 BR, 6 Error, 5 NFR, 3 OQ).
  - Use Case Index và UML Diagram: [legal-rag-usecase-index.md](docs/legal-rag/usecases/legal-rag-usecase-index.md) + `legal-rag-usecase-diagram.svg`.
  - Activity Swimlane (3 vai trò): `legal-rag-tra-cuu-tinh-huong-swimlane.svg`.
  - 2 Sequence Diagrams: [legal-rag-flows.md](docs/legal-rag/srs/legal-rag-flows.md).
  - ERD chuẩn 3NF (7 thực thể): [legal-rag-erd.md](docs/legal-rag/srs/legal-rag-erd.md).
  - State Diagram vòng đời văn bản: [legal-rag-states.md](docs/legal-rag/srs/legal-rag-states.md).

### 1.2. Backend FastAPI, CSDL 3NF và Gemini AI thật (`backend/`)
- **API và Lưu trữ (SQLite chuẩn 3NF):**
  - `app/api/routes_health.py` (`GET /api/health`)
  - `app/api/routes_documents.py` (`GET`, `POST /upload`, `POST /seed-sample`, `GET /{doc_id}/chunks`, `PATCH /{doc_id}/status`, `DELETE /{doc_id}`)
  - `app/api/routes_chat.py` (`POST /api/chat`, `POST /api/compare`)
  - `app/db/store.py`: **đã chuẩn hóa 3NF** (`documents` có `so_hieu UNIQUE` + FK tự tham chiếu `replaced_by_doc_id`; `chunks` loại bỏ hoàn toàn cột lặp bắc cầu và lấy qua `INNER JOIN documents`; `chat_logs` + `chat_log_sub_queries` đạt chuẩn 1NF; đóng kết nối SQLite sạch trên Windows).
- **Pipeline RAG (`app/rag/`):**
  - `parser.py`, `chunker.py` (Fixed-size vs Structure-aware `Chương → Điều → Khoản`), `tokenizer.py` (tách từ ghép pháp lý tiếng Việt), `embeddings.py` (`local_hash` / `gemini-embedding-001`), `retriever.py` (BM25 + Vector + RRF với `memory`/`qdrant` và lọc hiệu lực), `reranker.py` (`lexical` / `jina`), `query_analyzer.py` (Query Router và Decomposition song song), `llm.py` (`mock` / `gemini-2.5-flash` + nhánh CRAG Google Search Grounding), `pipeline.py`.
- **Đã nối và kiểm chứng Gemini API thật (`.env` cục bộ, không commit lên Git):** `gemini-embedding-001` (768 chiều) + `gemini-2.5-flash` chạy thành công trên câu hỏi tình huống đa hành vi (tự tách 4 truy vấn con, trích dẫn đúng `168/2024/NĐ-CP`, không lẫn `100/2019/NĐ-CP`) và từ chối đúng câu hỏi ngoài phạm vi (`refused: True`).

### 1.3. Frontend React + Vite + TypeScript + Tailwind (`frontend/`)
- `ChatView.tsx`, `CompareView.tsx` (đối chiếu song song Naive vs Hybrid kèm bảng điểm), `DocumentsView.tsx` (nạp mẫu, upload, đổi trạng thái hiệu lực, xem trước chunks, xóa văn bản).

### 1.4. Dữ liệu mẫu, Kiểm thử và Thực nghiệm đã xác minh
- Dữ liệu mẫu kiểm thử: `data/raw/mau_nd_168_2024_gtdb.txt` (`con_hieu_luc`), `data/raw/mau_nd_100_2019_gtdb.txt` (`het_hieu_luc`), `data/eval/golden_dataset.sample.json` (10 câu phủ 6 nhóm).
- **Backend pytest (`backend/tests/test_rag_pipeline.py`):** **`6/6 passed`** (`3.27s`), gồm cả `test_sqlite_schema_conforms_to_3nf`.
- **Frontend build (`tsc && vite build`):** Thành công (`0` lỗi, `0` vulnerabilities).
- **Ablation Study mẫu (`eval/run_ablation.py` → `eval/ablation_results.json`, chế độ offline):**

| Cấu hình | Recall@5 | MRR | NDCG@5 | Refusal Acc | Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `C1_Naive_Fixed_Vector` | 0.9583 | 0.7500 | 0.8029 | 0.00% | 0.35 |
| `C2_Structure_Vector` | 1.0000 | 0.9375 | 0.9321 | 0.00% | 0.45 |
| `C3_Structure_Hybrid_RRF` | 1.0000 | 0.9375 | 0.9498 | 0.00% | 0.57 |
| `C4_Full_Hybrid_Rerank_Decomp` | 1.0000 | 1.0000 | 0.9959 | 50.00% | 12.69 |

### 1.5. Bộ cấu hình Antigravity Skills (`.agents/`, local-only)
- Đã cài cục bộ **90 skills** trong `.agents/skills/`: **72 GSD skills** + **11 Diagram skills** + **7 UI/UX skills** (`ui-ux-pro-max`, `ui-styling`, `design-system`, ...), kèm 10 rules, 6 templates, `mermaid-verify.mjs`, `diagram-reviewer.md`. *(Đã ignore trong `.gitignore`, không đẩy lên GitHub.)*

---

## 2. Kế hoạch triển khai tiếp theo (5 giai đoạn, có Timebox và mức ưu tiên)

### Giai đoạn 1: Dữ liệu thật, Qdrant và Tối ưu tốc độ *(Hạn chót: Cuối Tuần 1 đến đầu Tuần 2)*
- [ ] **`[P0]`** Chốt **1 cụm văn bản pháp luật chính thức** (tải toàn văn sạch DOCX/HTML/PDF text-based từ `vbpl.vn` / `vanban.chinhphu.vn`):
  - *Khuyên dùng:* `Luật TTATGTĐB 36/2024/QH15` + `Nghị định 168/2024/NĐ-CP` + `Nghị định 151/2024/NĐ-CP` (+ `Nghị định 100/2019/NĐ-CP` gắn `het_hieu_luc` để demo lọc hiệu lực).
  - *Hoặc:* `Bộ luật Lao động 45/2019/QH14` + `Nghị định 145/2020/NĐ-CP` + `Nghị định 12/2022/NĐ-CP`.
- [ ] **`[P0]`** Khởi động Qdrant bằng Docker (`docker compose up -d`), đặt `VECTOR_BACKEND=qdrant` trong `.env`.
- [x] **`[P0]`** Điền `GEMINI_API_KEY` cục bộ (`LLM_PROVIDER=gemini`, `EMBEDDING_PROVIDER=gemini`) và kiểm thử thành công end-to-end.
- [ ] **`[P0]`** Nâng cấp `parser.py` và `chunker.py` cho văn bản dài thực tế: hỗ trợ cấp `Mục`, `Điểm a), b), c)`, bảng nhiều trang và **Parent-Child Chunking** *(đặc biệt lưu ý đặc thù luật VN: mức phạt tiền nằm ở Khoản đầu nhưng quy định trừ điểm/tước GPLX thường nằm ở các Khoản cuối cùng Điều, do đó cần đính kèm ngữ cảnh cha/khoản xử phạt bổ sung để không sót hình phạt)*.
- [ ] **`[P0]`** Tối ưu gọi API trong `retriever.py` / `pipeline.py`: **gộp batch `embed_texts`** cho tất cả `sub_queries` trong 1 lượt gọi thay vì gọi lẻ từng ý để giảm độ trễ và tiết kiệm quota RPM.
- [ ] **`[P1]`** Cấu hình Reranker thật (`JINA_API_KEY` hoặc Cohere API) để nâng độ chính xác xếp hạng lại.

### Giai đoạn 2: Tối ưu lõi Hybrid RAG và Kiểm soát ảo giác *(Hạn chót: Cuối Tuần 2)*
- [ ] **`[P0]`** Tinh chỉnh `RERANK_CONFIDENCE_THRESHOLD` trên dữ liệu thật để nâng **Refusal Accuracy** từ `50%` (offline mẫu) lên **≥ 85-90%**.
- [ ] **`[P0]`** Mở rộng từ điển thuật ngữ ghép pháp lý và bảng ánh xạ văn nói sang thuật ngữ luật trong `tokenizer.py` và `query_analyzer.py`.
- [ ] **`[P0]`** Kiểm thử sâu **Query Decomposition** với tình huống đa hành vi (3-5 lỗi trong 1 câu hỏi) và đo độ trễ thực tế.
- [ ] **`[P1]`** Kiểm thử nhánh **Corrective RAG (CRAG)** qua Google Search Grounding (ưu tiên `vbpl.vn`, `vanban.chinhphu.vn` và gắn nhãn `[Nguồn tra cứu trực tuyến]` rõ ràng).

### Giai đoạn 3: Hoàn thiện ứng dụng Web và Trải nghiệm người dùng *(Hạn chót: Giữa Tuần 3)*
- [ ] **`[P0]`** Nâng cấp giao diện và UX cho 3 màn hình chính (`ChatView`, `CompareView`, `DocumentsView`) dựa trên design system từ `ui-ux-pro-max`, đảm bảo hiển thị tốt trên cả desktop và mobile.
- [ ] **`[P0]`** Thêm xác thực nhẹ (Admin Token / đăng nhập) bảo vệ các API quản trị (`POST /upload`, `PATCH /status`, `DELETE`).
- [ ] **`[P1]`** Bổ sung **Streaming SSE** cho `/api/chat` để câu trả lời hiển thị mượt theo thời gian thực.
- [ ] **`[P1]`** Thêm **lịch sử hội thoại nhiều lượt (multi-turn)** lưu trong DB chuẩn 3NF, **bắt buộc kèm bước Contextual Query Rewriting** trong `query_analyzer.py` (ghép ngữ cảnh câu hỏi trước, ví dụ *“Thế còn ô tô thì sao?”* thành *“Mức phạt vượt đèn đỏ đối với xe ô tô là bao nhiêu?”*, trước khi đưa vào BM25/Vector).
- [ ] **`[P1]`** Thêm bộ lọc tra cứu nâng cao (`linh_vuc`, `loai_van_ban`, `so_hieu`, `trang_thai`) và tab **Dashboard Đánh giá** đọc `eval/ablation_results.json`.

### Giai đoạn 4: Thực nghiệm báo cáo, Sơ đồ và Bảo vệ *(Hạn chót: Cuối Tuần 3 đến đầu Tuần 4)*
- [ ] **`[P0]`** Mở rộng `Golden Dataset` lên **60-80 câu hỏi có gán nhãn** trên bộ văn bản thật (đủ 6 nhóm: tra cứu trực tiếp, paraphrase đời thường, tình huống đa điều khoản, bảng biểu, lọc hiệu lực và ngoài phạm vi).
- [ ] **`[P0]`** Bổ sung **Cache Embedding + Retry/Backoff (xử lý lỗi `429 Rate Limit` của Gemini Free Tier)** vào `eval/run_ablation.py` trước khi chạy hàng loạt 60-80 câu × 4 cấu hình.
- [ ] **`[P0]`** Mở rộng `eval/run_ablation.py` đo thêm chỉ số Generation: `Faithfulness`, `Answer Relevancy`, `Citation Accuracy` (kết hợp LLM-as-a-Judge / RAGAS và chấm tay chéo).
- [x] **`[P0]`** Hoàn thiện bộ tài liệu BA và biểu đồ cốt lõi trong `docs/legal-rag/` (`SRS`, `Use Case UML`, `Activity Swimlane`, `2 Sequence`, `ERD chuẩn 3NF`, `State Diagram`).
- [ ] **`[P0]`** Hoàn thiện báo cáo, slide bảo vệ và quay **video demo dự phòng** (phòng sự cố mạng/quota API).
- [ ] **`[P1]`** Bổ sung sơ đồ kiến trúc tổng thể (`d2-architect`) và xuất ảnh PNG nét cao chèn trực tiếp vào báo cáo Word/Slide.

### Giai đoạn 5: Triển khai lên Web thật (Deployment và Tên miền) *(Ưu tiên `[P1]`, Tuần 4, trước bảo vệ 5-7 ngày)*
- [ ] **Chuẩn bị code cho môi trường Production:**
  - Cập nhật `frontend/src/api.ts` đọc biến `VITE_API_BASE_URL` và khai báo URL Frontend thật vào `CORS_ORIGINS` trên Backend.
  - Bổ sung hỗ trợ `QDRANT_API_KEY` trong `backend/app/config.py` và `retriever.py` (nếu dùng Qdrant Cloud).
  - Thêm giới hạn tần suất (Rate Limiting) cho `/api/chat` và `/api/compare` để bảo vệ quota `GEMINI_API_KEY`.
- [ ] **Deploy lên Server / Hosting (chọn 1 phương án, ưu tiên không làm vỡ tiến độ Tuần 4):**
  - *Phương án 1 (Khuyên dùng nếu có VPS / GitHub Student Pack):* Chạy **Docker Compose** (`frontend` Nginx + `backend` FastAPI + `qdrant` + **Caddy** HTTPS) trên 1 VPS Linux. Cách này **giữ nguyên được SQLite 3NF và Qdrant** (không phải viết lại sang PostgreSQL) và **không bị ngủ đông 40 giây** lúc hội đồng chấm.
  - *Phương án 2 (Miễn phí 100%, không cần VPS):* Frontend trên **Vercel** (`Root: frontend`) + Backend trên **Render** (`Root: backend`, điền `GEMINI_API_KEY` trên dashboard) + **Qdrant Cloud** (Free 1GB) + chuyển `store.py` sang **PostgreSQL** (**Neon/Supabase** Free). *(Lưu ý: mở sẵn web 1 phút trước giờ demo vì Render Free ngủ đông sau 15 phút.)*
- [ ] **Gắn tên miền (Tùy chọn):**
  - Dùng sẵn địa chỉ HTTPS miễn phí (`https://hethongphapluat.vercel.app`), **hoặc** đăng ký tên miền riêng (sinh viên VN có thể đăng ký `.id.vn` miễn phí 2 năm qua VNNIC) rồi trỏ bản ghi DNS về Server/Vercel đã deploy.
- [ ] **Kiểm thử và Bảo mật sau Deploy:**
  - Mở kiểm tra thực tế trên cả điện thoại và laptop, tạo mã QR gắn lên slide để hội đồng quét dùng thử trực tiếp.
  - Thu hồi/xoay `GEMINI_API_KEY` cũ đã từng dán trong khung chat lúc phát triển trước khi bàn giao hoặc công khai dự án.

---

## 3. Phân công nhóm 3 người và Quy ước nhánh Git

| Thành viên | Nhánh làm việc | Trách nhiệm chính |
| :--- | :--- | :--- |
| **Người 1 (AI / RAG và Thực nghiệm)** | `feat/ai-rag` | Dữ liệu thật `vbpl.vn`, `parser.py`, `chunker.py` (Parent-Child), `tokenizer.py`, batch embedding, `reranker.py`, `query_analyzer.py`, `Golden Dataset` 60-80 câu, `eval/run_ablation.py` (cache + retry 429). |
| **Người 2 (Backend và Infra)** | `feat/backend-api` | Docker Qdrant, `store.py` (3NF), xác thực Admin, Rate Limiting, CRAG grounding, Streaming SSE, lịch sử multi-turn + Contextual Query Rewriting, cấu hình deploy Backend. |
| **Người 3 (Frontend, Sơ đồ và Báo cáo)** | `feat/frontend-ui` | Nâng cấp UI/UX (`ui-ux-pro-max`) cho `ChatView`, `CompareView`, `DocumentsView`, tab biểu đồ đánh giá, deploy Frontend Vercel, tổng hợp báo cáo và slide. |

> **Quy tắc Git:** Không push trực tiếp vào `main` khi làm song song. Tạo PR từ `feat/*` vào `dev` để ghép và test chung (`pytest` + `npm run build`), ổn định cuối tuần mới merge `dev` → `main`.

---

## 4. Checklist và Lệnh đồng bộ GitHub

### Trước khi push: kiểm tra bắt buộc
- [x] Không commit `.env` chứa API key thật (chỉ commit `.env.example`).
- [x] Đã ignore `backend/.venv/`, `frontend/node_modules/`, `frontend/dist/`, `*.db`, `qdrant_storage/`, `.pytest_cache/`, `.agents/`.
- [x] Đã đẩy mã nguồn dự án lên repo: `https://github.com/LeeTuann/hethongphapluat.git` (`main`, `dev`, `feat/ai-rag`, `feat/backend-api`, `feat/frontend-ui`).

### Thành viên clone lần đầu hoặc kéo bản mới nhất từ `main`
```powershell
# Clone lần đầu
git clone https://github.com/LeeTuann/hethongphapluat.git
cd hethongphapluat
Copy-Item .env.example .env

# Đồng bộ code mới nhất từ main sang nhánh làm việc (ví dụ feat/ai-rag)
git fetch --all
git checkout feat/ai-rag
git merge origin/main
```
