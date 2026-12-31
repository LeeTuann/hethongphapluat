# TIẾN ĐỘ DỰ ÁN VÀ KẾ HOẠCH TRIỂN KHAI TIẾP THEO (`PLAN.md`)

> **Đề tài:** Xây dựng hệ thống Web tra cứu, phân tích tình huống và hỏi đáp văn bản pháp luật Việt Nam ứng dụng Hybrid RAG  
> **Định hướng:** `Website + AI (NLP / Hybrid RAG)`  
> **Quy mô:** Nhóm 3 thành viên | **Thời gian:** 4 tuần | **Phần cứng chính:** Laptop AMD Ryzen 9 6900HX + RTX 3050 Ti 4GB  
> **Tài liệu liên quan:** [README.md](README.md) · [MODULES.md](MODULES.md) · [TONG_QUAN_DE_TAI.md](TONG_QUAN_DE_TAI.md) · [SRS](docs/legal-rag/srs/legal-rag-spec.md)

> **Quy ước ưu tiên:**  
> - **`[P0]` Bắt buộc:** Lõi ăn điểm khi bảo vệ, ưu tiên hoàn thành trước.  
> - **`[P1]` Mở rộng:** Nâng chất lượng sản phẩm, triển khai sau khi toàn bộ `[P0]` đã ổn định.

---

## 1. Những gì đã hoàn thành (~88% tiến độ)

Dự án đã hoàn tất **Giai đoạn 1 (100% `[P0]`, chuyển Qdrant Docker sang tùy chọn `[P1]`)**, **Giai đoạn 2 (100%)** và phần lớn **Giai đoạn 3 (~90%)**, gồm phân tích nghiệp vụ BA, chuẩn hóa CSDL 3NF, kho 21 văn bản pháp luật thật thuộc 6 lĩnh vực (`9.885` đoạn structure, `20.719` vector ONNX đã cache chạy 0 quota), kiểm soát ảo giác (`Refusal Acc = 100.00%`), Corrective RAG qua Tavily/Serper/Brave và fallback `gemini-3.5-flash-lite`, giao diện **8 màn hình** theo Figma kèm chế độ Sáng/Tối và đáp ứng Mobile/Laptop, cùng API tra cứu nhẹ `POST /api/search` (0 lượt gọi LLM):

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
  - `app/api/routes_health.py` (`GET /api/health`, kèm trường `crag_search_provider`)
  - `app/api/routes_documents.py` (`GET`, `/domains`, `/catalog`, `POST /upload`, `POST /import-url`, `POST /seed-sample`, `POST /seed-corpus`, `GET /{doc_id}/chunks`, `PATCH /{doc_id}/status`, `DELETE /{doc_id}`, bảo vệ tùy chọn bằng `X-Admin-Key`)
  - `app/api/routes_chat.py` (`POST /api/search` thuần Hybrid Retrieval và Rerank không gọi LLM, `POST /api/chat`, `POST /api/compare`)
  - `app/api/routes_eval.py` (`GET /api/eval/results` đọc `eval/ablation_results.json`, kèm kiểm thử mã `200`, `404`, `422`, `500`)
  - `app/db/store.py`: **đã chuẩn hóa 3NF** (`documents` có `so_hieu UNIQUE` + FK tự tham chiếu `replaced_by_doc_id`; `chunks` loại bỏ hoàn toàn cột lặp bắc cầu và lấy qua `INNER JOIN documents`; `chunk_embeddings` cache vector SQLite; `chat_logs` + `chat_log_sub_queries` đạt chuẩn 1NF; đóng kết nối SQLite sạch trên Windows).
- **Pipeline RAG (`app/rag/`):**
  - `parser.py`, `chunker.py` (Fixed-size vs Structure-aware `Chương → Điều → Khoản`), `tokenizer.py` (tách từ ghép pháp lý tiếng Việt), `embeddings.py` (`local_hash` / `local_onnx` / `gemini-embedding-001`), `retriever.py` (BM25 + Vector + RRF với `memory`/`qdrant` và lọc hiệu lực), `reranker.py` (`lexical` / `local_onnx` / `jina` / `cohere`), `query_analyzer.py` (Query Router và Decomposition song song), `web_search.py` (`WebSearchService`: Tavily, Serper, Brave ưu tiên cổng chính thống), `llm.py` (`mock` / `gemini-2.5-flash` / fallback `gemini-3.5-flash-lite` + nhánh CRAG Search Grounding), `pipeline.py`.
- **Đã nối và kiểm chứng Gemini API + Tavily CRAG thật (`.env` cục bộ, không commit lên Git):** `local_onnx` (cache SQLite `20.719` vector, 0 quota) + `gemini-2.5-flash` / `gemini-3.5-flash-lite` + Tavily CRAG trả nguồn trực tuyến hợp lệ khi kho nội bộ thiếu căn cứ, đồng thời từ chối đúng câu hỏi ngoài phạm vi (`refused: True`).

### 1.3. Frontend React + Vite + TypeScript + Tailwind (`frontend/`)
- **8 màn hình thống nhất theo thiết kế Figma:** `HomeView.tsx`, `SearchView.tsx` (gọi `POST /api/search`, lọc `loai_van_ban` và hiệu lực, 0 lượt gọi LLM), `ScenarioView.tsx` (phân tích tình huống đa hành vi), `ChatView.tsx`, `CompareView.tsx` (đối chiếu song song Naive vs Hybrid kèm bảng điểm), `EvalDashboardView.tsx` (Dashboard đánh giá `C1-C4`), `LibraryView.tsx` và `DocumentsView.tsx` (nhập `X-Admin-Key`, nạp hàng loạt 6 lĩnh vực, upload, đổi trạng thái hiệu lực, xem trước chunks, xóa văn bản).
- Đã tích hợp **chế độ Sáng/Tối**, **responsive Mobile (390px) và Laptop (1015px-1440px)**, **`AbortController` và nút “Hủy”** trên `SearchView`, `ScenarioView`, `ChatView`, `CompareView`, cùng biến môi trường **`VITE_API_BASE_URL`** trong `frontend/src/api.ts` phục vụ deploy tách Frontend/Backend.

### 1.4. Dữ liệu, Kiểm thử và Thực nghiệm đã xác minh
- Dữ liệu hiện có trong DB cục bộ (`data/legal_rag.db`, không đẩy lên Git): **21 văn bản pháp luật thật thuộc 6 lĩnh vực**, **`9.885` đoạn structure** và **`20.719` vector ONNX đã cache**; kèm dữ liệu mẫu kiểm thử `data/raw/mau_nd_168_2024_gtdb.txt`, `data/raw/mau_nd_100_2019_gtdb.txt`.
- Bộ câu hỏi đánh giá: `data/eval/golden_dataset.sample.json` (10 câu mẫu), `data/eval/golden_dataset.scenarios.json` (60 câu cho test fixture) và **`data/eval/golden_dataset.json` (60 câu đối chiếu trực tiếp trên kho 21 văn bản thật)**.
- **Backend pytest (`backend/tests/`):** **`87/87 passed`**.
- **Frontend build (`tsc --noEmit && npm run build`):** Thành công (`0` lỗi).
- **Ablation Study chính thức (`eval/run_ablation.py` → `eval/ablation_results.json`, 60 câu trên 21 văn bản thật, `local_onnx` embedding):**

| Cấu hình | Recall@5 | MRR | NDCG@5 | Refusal Acc | Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `C1_Naive_Fixed_Vector` | 0.1354 | 0.1361 | 0.1233 | 0.00% | 10.71 |
| `C2_Structure_Vector` | 0.3333 | 0.2281 | 0.2450 | 0.00% | 9.66 |
| `C3_Structure_Hybrid_RRF` | 0.6424 | 0.4667 | 0.4986 | 0.00% | 89.52 |
| `C4_Full_Hybrid_Rerank_Decomp` | **0.8194** | **0.7253** | **0.7296** | **100.00%** | **160.55** |

### 1.5. Bộ cấu hình Antigravity Skills (`.agents/`, local-only)
- Đã cài cục bộ **90 skills** trong `.agents/skills/`: **72 GSD skills** + **11 Diagram skills** + **7 UI/UX skills** (`ui-ux-pro-max`, `ui-styling`, `design-system`, ...), kèm 10 rules, 6 templates, `mermaid-verify.mjs`, `diagram-reviewer.md`. *(Đã ignore trong `.gitignore`, không đẩy lên GitHub.)*

---

## 2. Kế hoạch triển khai tiếp theo (5 giai đoạn, có Timebox và mức ưu tiên)

### Giai đoạn 1: Dữ liệu thật, Qdrant và Tối ưu tốc độ *(Hoàn tất 100% mục `[P0]`)*
- [x] **`[P0]`** **`[Tuấn]`** Chốt và tải **bộ văn bản pháp luật chính thức** từ Công báo Chính phủ và Cổng TTĐT Chính phủ (`data/raw/corpus/`: `36/2024/QH15`, `168/2024/NĐ-CP`, `238/2026/NĐ-CP`, `151/2024/NĐ-CP` và `100/2019/NĐ-CP` gắn `het_hieu_luc`, kèm danh mục 19 luật/VBHN 2025-2026 cho 6 nhóm pháp luật Demo).
- [ ] **`[P1]`** **`[Hương]`** *(Tùy chọn khi demo / mở rộng quy mô)* Khởi động Qdrant bằng Docker (`docker compose up -d`), đặt `VECTOR_BACKEND=qdrant` trong `.env`. *(Hệ thống mặc định chạy `VECTOR_BACKEND=memory` + cache SQLite bền vững `chunk_embeddings` đầy đủ 100% tính năng và nhanh ~1-5 ms. Code kết nối, tự tạo lại collection khi lệch `embedding_dim` và tạo payload indexes trong `retriever.py` đã sẵn sàng và đã pass unit test.)*
- [x] **`[P0]`** **`[Hương]`** Điền `GEMINI_API_KEY` cục bộ (`LLM_PROVIDER=gemini`, hỗ trợ xoay nhiều key + fallback `groq`/`openrouter`/`ollama`/`mock`, `EMBEDDING_PROVIDER=local_onnx` 0 quota) và kiểm thử thành công end-to-end.
- [x] **`[P0]`** **`[Tuấn]`** Nâng cấp `parser.py`, `chunker.py` và `pipeline.py` cho văn bản dài thực tế: hỗ trợ cấp `Mục`, `Điểm a), b), c)`, **tự ghép bảng Markdown bị ngắt qua nhiều trang** (kèm hỗ trợ tùy chọn `pdfplumber`), đính kèm khoản xử phạt bổ sung/trừ điểm GPLX cuối Điều và **Parent-Child Context Expansion** khi đưa ngữ cảnh vào LLM và khung xem nguyên văn.
- [x] **`[P0]`** **`[Tuấn]`** Tối ưu gọi API trong `retriever.py` / `pipeline.py`: **gộp batch `embed_texts`** qua `search_batch()`, lưu **cache vector SQLite chuẩn 3NF** (`chunk_embeddings`) theo lô 100 chunks.
- [x] **`[P1]`** **`[Tuấn]`** Tích hợp đa nhà cung cấp Reranker thật trong `reranker.py`: hỗ trợ **`local_onnx`** (`BAAI/bge-reranker-v2-m3-int8` qua `fastembed`, 0 đồng), **`jina`** (`JINA_API_KEY`), **`cohere`** (`COHERE_API_KEY`) và fallback `lexical`.

### Giai đoạn 2: Tối ưu lõi Hybrid RAG và Kiểm soát ảo giác *(Hoàn tất 100%)*
- [x] **`[P0]`** **`[Tuấn]`** Tinh chỉnh và kiểm chứng `RERANK_CONFIDENCE_THRESHOLD` (`0.22`): nâng **Refusal Accuracy** từ `50.00%` lên **`100.00%`** trên `golden_dataset.sample.json` và **≥ 90%** trên bộ 10 câu ngoài phạm vi đa lĩnh vực mà không từ chối nhầm câu trong phạm vi.
- [x] **`[P0]`** **`[Tuấn]`** Mở rộng từ điển thuật ngữ ghép pháp lý (`LEGAL_COMPOUNDS`) và bảng ánh xạ văn nói sang thuật ngữ luật (`COLLOQUIAL_TO_LEGAL`) phủ sâu cả 6 nhóm luật Demo trong `tokenizer.py` và `query_analyzer.py`.
- [x] **`[P0]`** **`[Tuấn]`** Nâng cấp và kiểm thử sâu **Query Decomposition** (tách thêm `chưa kể`/`sau đó`, loại trùng không phân biệt hoa/thường, giới hạn tối đa 6 ý con) với tình huống 5 hành vi vi phạm giao thông, phủ đủ `Điều 7`, `Điều 18`, `Điều 48`.
- [x] **`[P1]`** **`[Hương]`** Nâng cấp và kiểm thử nhánh **Corrective RAG (CRAG)** qua Google Search Grounding: tự trích xuất tối đa 5 liên kết nguồn từ `grounding_metadata`, ưu tiên cổng Nhà nước (`vbpl.vn`, `chinhphu.vn`, `quochoi.vn`, `.gov.vn`), gắn nhãn `[Nguồn tra cứu trực tuyến - Corrective RAG]` và xử lý an toàn khi timeout.

### Giai đoạn 3: Hoàn thiện ứng dụng Web và Trải nghiệm người dùng *(Hoàn tất 100% `[P0]`, còn một số `[P1]` tùy chọn)*
- [x] **`[P0]`** **`[Linh]`** Nâng cấp giao diện và UX cho **8 màn hình** theo thiết kế Figma (`HomeView`, `SearchView`, `ScenarioView`, `ChatView`, `CompareView`, `EvalDashboardView`, `LibraryView`, `DocumentsView`), hỗ trợ chế độ Sáng/Tối, hiển thị tốt trên cả desktop và mobile, gắn `AbortController` cùng nút “Hủy” ở 4 màn hình tra cứu/so sánh.
- [x] **`[P0]`** **`[Linh]`** Bổ sung ô nhập/lưu **Admin Key (`X-Admin-Key`)** trên `DocumentsView.tsx` và nạp hàng loạt 6 lĩnh vực (phía Backend `routes_documents.py` đã xác thực `X-Admin-Key`).
- [ ] **`[P1]`** **`[Hương]`** + **`[Linh]`** Bổ sung **Streaming SSE** cho `/api/chat` (`Hương` làm API backend, `Linh` tích hợp hiển thị trên `ChatView.tsx`).
- [ ] **`[P1]`** **`[Hương]`** + **`[Linh]`** Thêm **lịch sử hội thoại nhiều lượt (multi-turn)** lưu trong DB chuẩn 3NF, **bắt buộc kèm bước Contextual Query Rewriting** trong `query_analyzer.py` (ghép ngữ cảnh câu hỏi trước, ví dụ *“Thế còn ô tô thì sao?”* thành *“Mức phạt vượt đèn đỏ đối với xe ô tô là bao nhiêu?”*, trước khi đưa vào BM25/Vector).
- [x] **`[P1]`** **`[Hương]`** + **`[Linh]`** Thêm API tra cứu nhẹ **`POST /api/search`** kèm bộ lọc `loai_van_ban`, `linh_vuc`, hiệu lực (không gọi LLM, 0 quota), endpoint **`GET /api/eval/results`** (`Hương`, đã có unit test) và tab **Dashboard Đánh giá (`EvalDashboardView.tsx`)** đọc `eval/ablation_results.json` (`Linh`).

### Giai đoạn 4: Thực nghiệm báo cáo, Sơ đồ và Bảo vệ *(Hạn chót: Cuối Tuần 3 đến đầu Tuần 4)*
- [x] **`[P0]`** **`[Tuấn]`** Mở rộng `Golden Dataset` lên **60 câu hỏi có gán nhãn** đối chiếu trực tiếp kho 21 văn bản thật tại `data/eval/golden_dataset.json` (đủ 6 nhóm: tra cứu trực tiếp, paraphrase đời thường, tình huống đa điều khoản, tra cứu định lượng, lọc hiệu lực và ngoài phạm vi).
- [x] **`[P0]`** **`[Tuấn]`** Nâng cấp `eval/run_ablation.py` hỗ trợ `--sqlite-path data/legal_rag.db`, đối chiếu chặt theo số hiệu văn bản (`expected_doc_so_hieu`), tái sử dụng cache vector ONNX, bổ sung chốt chặn phạm vi tầng 1 và siết neo cụm từ tầng 2; xuất `eval/ablation_results.json` chính thức trên 60 câu (`Recall@5 = 0.8194`, `MRR = 0.7253`, `NDCG@5 = 0.7296`, `Refusal Acc = 100.00%`).
- [ ] **`[P0]`** **`[Tuấn]`** Mở rộng `eval/run_ablation.py` đo thêm chỉ số Generation: `Faithfulness`, `Answer Relevancy`, `Citation Accuracy` (kết hợp LLM-as-a-Judge / RAGAS và chấm tay chéo).
- [x] **`[P0]`** **`[Linh]`** Hoàn thiện bộ tài liệu BA và biểu đồ cốt lõi trong `docs/legal-rag/` (`SRS`, `Use Case UML`, `Activity Swimlane`, `2 Sequence`, `ERD chuẩn 3NF`, `State Diagram`).
- [ ] **`[P0]`** **`[Linh]`** + **`[Cả nhóm]`** Hoàn thiện báo cáo (tuân thủ `viet-style`), slide bảo vệ và quay **video demo dự phòng** (phòng sự cố mạng/quota API).
- [ ] **`[P1]`** **`[Linh]`** Bổ sung sơ đồ kiến trúc tổng thể (`d2-architect`) và xuất ảnh PNG nét cao chèn trực tiếp vào báo cáo Word/Slide.

### Giai đoạn 5: Triển khai lên Web thật (Deployment và Tên miền) *(Ưu tiên `[P1]`, Tuần 4, trước bảo vệ 5-7 ngày)*
- [ ] **`[Hương]`** **Chuẩn bị code cho môi trường Production:**
  - *(Đã xong)* Cập nhật `frontend/src/api.ts` đọc biến `VITE_API_BASE_URL` (kèm chú thích trong `.env.example`); cần khai báo URL Frontend thật vào `CORS_ORIGINS` trên Backend khi deploy.
  - *(Đã xong)* Hỗ trợ `QDRANT_API_KEY` trong `backend/app/config.py` và `retriever.py`.
  - Thêm giới hạn tần suất (Rate Limiting) cho `/api/chat` và `/api/compare` để bảo vệ quota `GEMINI_API_KEY`.
- [ ] **`[Hương]`** + **`[Linh]`** **Deploy lên Server / Hosting (chọn 1 phương án, ưu tiên không làm vỡ tiến độ Tuần 4):**
  - *Phương án 1 (Khuyên dùng nếu có VPS / GitHub Student Pack):* Chạy **Docker Compose** (`frontend` Nginx + `backend` FastAPI + `qdrant` + **Caddy** HTTPS) trên 1 VPS Linux. Cách này **giữ nguyên được SQLite 3NF và Qdrant** (không phải viết lại sang PostgreSQL) và **không bị ngủ đông 40 giây** lúc hội đồng chấm.
  - *Phương án 2 (Miễn phí 100%, không cần VPS):* Frontend trên **Vercel** (`Root: frontend`) + Backend trên **Render** (`Root: backend`, điền `GEMINI_API_KEY` trên dashboard) + **Qdrant Cloud** (Free 1GB) + chuyển `store.py` sang **PostgreSQL** (**Neon/Supabase** Free). *(Lưu ý: mở sẵn web 1 phút trước giờ demo vì Render Free ngủ đông sau 15 phút.)*
- [ ] **`[Linh]`** **Gắn tên miền (Tùy chọn):**
  - Dùng sẵn địa chỉ HTTPS miễn phí (`https://hethongphapluat.vercel.app`), **hoặc** đăng ký tên miền riêng (sinh viên VN có thể đăng ký `.id.vn` miễn phí 2 năm qua VNNIC) rồi trỏ bản ghi DNS về Server/Vercel đã deploy.
- [ ] **`[Cả nhóm]`** **Kiểm thử và Bảo mật sau Deploy:**
  - Mở kiểm tra thực tế trên cả điện thoại và laptop, tạo mã QR gắn lên slide để hội đồng quét dùng thử trực tiếp.
  - **`[Hương]`** Thu hồi/xoay `GEMINI_API_KEY` cũ đã từng dán trong khung chat lúc phát triển trước khi bàn giao hoặc công khai dự án.

---

## 3. Phân công nhiệm vụ chi tiết cho nhóm 3 thành viên (Tuấn, Hương, Linh)

### Bảng tổng quan phân công và ranh giới file (Zero-Conflict)

| Thành viên | Vai trò chính | Nhánh Git | Thư mục / File sở hữu chính | Mục tiêu bàn giao chính |
| :--- | :--- | :--- | :--- | :--- |
| **Tuấn (`TV1`)** | **AI / Hybrid RAG và Thực nghiệm** | `feat/ai-rag` | `data/raw/`, `data/eval/`, `backend/app/rag/{parser,chunker,tokenizer,embeddings,reranker,query_analyzer}.py`, `eval/run_ablation.py`, `backend/tests/test_rag_pipeline.py` | Tối ưu độ chính xác truy xuất, chống ảo giác, Golden Dataset 60-80 câu và bảng số liệu thực nghiệm `C1-C4`. |
| **Hương (`TV2`)** | **Backend, CSDL, Qdrant và Triển khai** | `feat/backend-api` | `docker-compose.yml`, `backend/app/{config,schemas,main}.py`, `backend/app/db/store.py`, `backend/app/api/`, `backend/app/rag/{retriever,llm,pipeline}.py` | Vận hành Qdrant Docker, Streaming SSE, lịch sử hội thoại 3NF, CRAG, Rate Limiting và deploy Backend. |
| **Linh (`TV3`)** | **Frontend Web, Sơ đồ và Báo cáo** | `feat/frontend-ui` | `frontend/`, `docs/`, `README.md` | Hoàn thiện UI/UX 3 màn hình, nhập Admin Key, Dashboard biểu đồ đánh giá, sơ đồ báo cáo, slide và video demo. |

> **Quy tắc phối hợp:** `backend/app/schemas.py` và `frontend/src/types.ts` là hợp đồng dữ liệu chung. Khi Hương đổi tên hoặc kiểu trường JSON thì báo trước cho Tuấn và Linh đồng bộ. Riêng file `backend/app/rag/pipeline.py` cần trao đổi nhanh trước khi sửa để tránh xung đột.

### 3.1. Tuấn (`TV1`): AI / Hybrid RAG và Thực nghiệm (`feat/ai-rag`)
- **Nền tảng đã có (Giai đoạn 1 và 2):** Bộ 5 văn bản Công báo Chính phủ toàn văn (`data/raw/corpus/`), `parser.py` tự ghép bảng nhiều trang, `chunker.py` hỗ trợ `Mục`/`Điểm`/đính kèm trừ điểm GPLX, Parent-Child Context Expansion, `search_batch()` + cache SQLite, `reranker.py` hỗ trợ `local_onnx`/`jina`/`cohere`/`lexical`, từ điển 6 nhóm luật mở rộng, Query Decomposition tới 6 ý con, kiểm chứng `Refusal Acc = 100.00%` trên tập mẫu và **32/32 `pytest` pass**.

| Mã việc | Ưu tiên | Hạn chót | Nội dung công việc và File thực hiện | Tiêu chí hoàn thành (DoD) |
| :--- | :---: | :--- | :--- | :--- |
| `TV1-1` | `[P0]` | Xong (GĐ 2) | ~~Tinh chỉnh `RERANK_CONFIDENCE_THRESHOLD` (`0.22`) và kiểm chứng `Refusal Accuracy`.~~ | Đã đạt `100.00%` trên tập mẫu và `>= 90%` trên 10 câu ngoài phạm vi đa lĩnh vực. |
| `TV1-2` | `[P0]` | Xong (GĐ 2) | ~~Mở rộng `LEGAL_COMPOUNDS` và `COLLOQUIAL_TO_LEGAL` phủ cả 6 nhóm luật Demo.~~ | Đã pass test ánh xạ cả 6 nhóm luật (`tokenizer.py`, `query_analyzer.py`). |
| `TV1-3` | `[P0]` | Xong (GĐ 2) | ~~Kiểm thử sâu Query Decomposition với tình huống 5 hành vi vi phạm giao thông.~~ | Tách ≥ 4 ý, không trùng, phủ đủ `Điều 7`, `Điều 18`, `Điều 48`. |
| `TV1-4` | `[P0]` | Xong (GĐ 4) | ~~Xây **60 câu hỏi có gán nhãn** đối chiếu trực tiếp kho 21 văn bản thật tại `data/eval/golden_dataset.json` (đã hiệu chỉnh số điều `S03`, `S12`, `S23`, `S24`, `S36-S41`, `S43`, `S46`, `S48` khớp toàn văn DB).~~ | Đủ 60 câu (`S01-S60`), khớp nguyên văn kho 21 văn bản thật. |
| `TV1-5` | `[P0]` | Đang thực hiện | ~~Hoàn tất Retrieval Ablation `C1-C4` trên kho 21 văn bản thật (`local_onnx`, 60 câu → `eval/ablation_results.json`).~~ Còn mở rộng đo chỉ số Generation (`Faithfulness`, `Answer Relevancy`, `Citation Accuracy`). | `C4` vượt trội `C1` (`Recall@5: 0.8194 vs 0.1354`, `Refusal Acc: 100.00%`); tiếp tục bổ sung chỉ số Generation. |
| `TV1-6` | `[P0]` | Tuần 4 | Phân tích các ca sai (error analysis), tinh chỉnh lần cuối ngưỡng/chunking/prompt phối hợp Hương và bàn giao bảng số liệu cho báo cáo và slide của Linh. | Có mục phân tích lỗi điển hình và bảng so sánh số liệu chuẩn để đưa thẳng vào báo cáo. |

### 3.2. Hương (`TV2`): Backend, CSDL, Qdrant và Triển khai (`feat/backend-api`)
- **Nền tảng đã có (Giai đoạn 1 và 2):** CSDL SQLite chuẩn 3NF (`store.py`), xác thực tùy chọn `X-Admin-Key` (`routes_documents.py`), guard Qdrant + payload index + `QDRANT_API_KEY` (`retriever.py`), xoay nhiều key Gemini + chuỗi dự phòng miễn phí (`groq`/`openrouter`/`ollama`/`mock`) và CRAG Google Search Grounding trích xuất link cổng chính thống (`llm.py`).

| Mã việc | Ưu tiên | Hạn chót | Nội dung công việc và File thực hiện | Tiêu chí hoàn thành (DoD) |
| :--- | :---: | :--- | :--- | :--- |
| `TV2-1` | `[P1]` | Trước bảo vệ | *(Tùy chọn)* Mở Docker Desktop, khởi chạy `docker compose up -d`, đặt `VECTOR_BACKEND=qdrant` và chụp ảnh Dashboard Qdrant đưa vào báo cáo (`docker-compose.yml`, `retriever.py`, `store.py`). | `GET /api/health` báo `vector_backend: qdrant`; đồng bộ CRUD và lọc hiệu lực sạch. |
| `TV2-2` | `[P1]` | Xong (GĐ 2) | ~~Nâng cấp và kiểm thử nhánh CRAG Google Search Grounding + xử lý timeout.~~ | Tự trích link ưu tiên `vbpl.vn`/`chinhphu.vn` và fallback an toàn khi timeout. |
| `TV2-3` | `[P1]` | Đang thực hiện | ~~Thêm endpoint `GET /api/eval/results` đọc `eval/ablation_results.json` kèm unit test.~~ Còn nâng cấp `/api/chat` hỗ trợ **Streaming SSE**. | Endpoint đánh giá trả JSON hợp lệ (`200`/`404`/`422`/`500`); Streaming SSE hoàn chỉnh khi cần. |
| `TV2-4` | `[P1]` | Giữa Tuần 3 | Xây **lịch sử hội thoại nhiều lượt (multi-turn)** chuẩn 3NF (`sessions`, `messages` trong `store.py`, CRUD `/api/sessions`) kèm bước **Contextual Query Rewriting** phối hợp Tuấn (`query_analyzer.py`). | Mở lại được phiên chat cũ và hiểu đúng câu hỏi nối tiếp như *“Thế còn ô tô thì sao?”*. |
| `TV2-5` | `[P1]` | Đang thực hiện | ~~Thêm endpoint `POST /api/search` lọc `linh_vuc`, `loai_van_ban`, hiệu lực (0 LLM calls).~~ Còn lọc `so_hieu` nâng cao và thêm Rate Limiting cho `/api/chat`, `/api/compare` (`routes_chat.py`, `main.py`). | Tra cứu nhẹ đạt ~50-200 ms; chặn quá tần suất trả mã `429` gọn gàng khi deploy công khai. |
| `TV2-6` | `[P1]` | Tuần 4 | Chuẩn bị cấu hình Production (`CORS_ORIGINS`, Dockerfile/Compose hoặc Render + Qdrant Cloud), hỗ trợ Linh gắn URL Backend và thu hồi/xoay `GEMINI_API_KEY` cũ trước khi bàn giao. | Web thật gọi API HTTPS ổn định, không lộ khóa mật trong repo và có bản `.env.example` cập nhật. |

### 3.3. Linh (`TV3`): Frontend Web, Sơ đồ và Báo cáo (`feat/frontend-ui`)
- **Nền tảng đã có (Giai đoạn 1):** 3 màn hình chạy ổn định (`ChatView.tsx`, `CompareView.tsx`, `DocumentsView.tsx`), lọc 6 nhóm luật và nạp nhanh danh mục 19 văn bản Công báo Chính phủ, bộ tài liệu BA và sơ đồ trong `docs/legal-rag/`, `npm run build` 0 lỗi và đã áp chuẩn `viet-style`.

| Mã việc | Ưu tiên | Hạn chót | Nội dung công việc và File thực hiện | Tiêu chí hoàn thành (DoD) |
| :--- | :---: | :--- | :--- | :--- |
| `TV3-1` | `[P0]` | Xong (GĐ 3) | ~~Nâng cấp giao diện và trải nghiệm người dùng theo hệ thống Figma (`8` màn hình), Sáng/Tối, responsive Mobile/Laptop và `AbortController`.~~ | Thống nhất màu sắc, typography, spacing; 0 tràn màn hình ở `390px`, `1015px` và `1440px`. |
| `TV3-2` | `[P0]` | Xong (GĐ 3) | ~~Bổ sung ô nhập/lưu **Admin Key (`X-Admin-Key`)** trên `DocumentsView.tsx`, nạp hàng loạt 6 lĩnh vực và thông báo lỗi rõ ràng.~~ | Upload, đổi hiệu lực và xóa văn bản hoạt động trơn tru khi bật `ADMIN_API_KEY` ở Backend. |
| `TV3-3` | `[P1]` | Giữa Tuần 3 | Tích hợp **Streaming SSE**, sidebar lịch sử hội thoại và bôi nổi đoạn trích dẫn trong panel nguyên văn (`ChatView.tsx`, `api.ts`, `types.ts`). | Hiển thị phản hồi theo thời gian thực và chuyển qua lại giữa các phiên chat. |
| `TV3-4` | `[P1]` | Xong (GĐ 3) | ~~Xây tab **Dashboard Đánh giá (`EvalDashboardView.tsx`)** vẽ biểu đồ so sánh 4 cấu hình Ablation Study từ endpoint `GET /api/eval/results`.~~ | Biểu đồ hiển thị đầy đủ `Recall@5`, `MRR`, `NDCG@5`, `Refusal Accuracy`, `Latency` và `npm run build` 0 lỗi. |
| `TV3-5` | `[P0]` | Tuần 4 | Bổ sung sơ đồ kiến trúc tổng thể (`d2-architect`), xuất ảnh PNG nét cao, biên tập báo cáo tổng kết (tuân thủ `viet-style`), dựng slide bảo vệ và quay **video demo dự phòng**. | Báo cáo, slide và video dự phòng sẵn sàng trước ngày bảo vệ ít nhất 2 ngày. |
| `TV3-6` | `[P1]` | Đang thực hiện | ~~Cập nhật `frontend/src/api.ts` đọc `VITE_API_BASE_URL`.~~ Còn deploy Frontend (Vercel hoặc Nginx Docker), kiểm thử thực tế trên điện thoại/laptop và gắn mã QR lên slide. | Truy cập HTTPS ổn định từ thiết bị ngoài, không lỗi CORS. |

### 3.4. Lịch đồng bộ và điểm bàn giao giữa các thành viên

| Mốc thời gian | Hoạt động đồng bộ | Đầu ra phải khớp trước khi ghép nhánh |
| :--- | :--- | :--- |
| **Đầu Tuần 2** | Hương bật Qdrant Docker + xác nhận schema API; Tuấn và Linh kéo bản mới nhất từ `main`. | `docker compose up -d` chạy xanh; `pytest` pass trên cả `memory` và `qdrant`. |
| **Cuối Tuần 2** | Tuấn hoàn tất tinh chỉnh ngưỡng/từ điển/Decomposition; Hương chốt nhánh CRAG. | `Refusal Accuracy` đạt mục tiêu; nhánh CRAG trả nhãn nguồn trực tuyến chuẩn. |
| **Giữa Tuần 3** | Ghép `feat/backend-api` và `feat/frontend-ui` vào `dev` (`TV2-3`, `TV2-4`, `TV3-1`, `TV3-2`, `TV3-3`). | Streaming SSE, Admin Key và lịch sử hội thoại chạy thông end-to-end. |
| **Cuối Tuần 3** | Tuấn xuất `eval/ablation_results.json` trên 60-80 câu thật; Hương mở `/api/eval/results`; Linh hoàn thiện `EvalDashboardView.tsx`. | Có đủ bảng số liệu thực nghiệm và biểu đồ trực quan ngay trên Web. |
| **Tuần 4** | Đóng băng code, kiểm thử chung trên `dev` → merge `main`, deploy Web thật, hoàn thiện báo cáo, slide và video demo. | `pytest` + `npm run build` 0 lỗi; URL demo và video dự phòng hoạt động ổn định. |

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
