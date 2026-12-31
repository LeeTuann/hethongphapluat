# Hệ thống Web Tra cứu, Phân tích Tình huống và Hỏi đáp Văn bản Pháp luật Việt Nam ứng dụng Hybrid RAG

> **Đề tài TTCK / Đồ án chuyên ngành**: Nhóm 3 thành viên | Thời gian: 4 tuần | Định hướng: **Website + AI (NLP / Hybrid RAG)**  
> Xem thêm tài liệu định hướng nghiên cứu chi tiết tại [TONG_QUAN_DE_TAI.md](TONG_QUAN_DE_TAI.md).

---

## 1. Giới thiệu và Điểm nổi bật

Hệ thống giải quyết các hạn chế cốt lõi của RAG cơ bản (*Naive RAG*) trên văn bản pháp luật tiếng Việt:

- **Structure-aware Chunking:** Tách đoạn theo cấu trúc phân cấp pháp lý (`Chương → Điều → Khoản`), giữ nguyên bảng biểu/phụ lục mức phạt dưới dạng Markdown và gắn ngữ cảnh cha (`[Số hiệu | Chương | Điều]`) vào đầu mỗi chunk.
- **Hybrid Search (BM25 tiếng Việt + Vector Search + RRF):** Kết hợp tìm kiếm từ khóa (xử lý từ ghép pháp lý và mã số điều khoản) với tìm kiếm ngữ nghĩa qua công thức **Reciprocal Rank Fusion (RRF)**.
- **Query Router và Query Decomposition:** Tự động nhận diện tình huống phức tạp nhiều hành vi (ví dụ: *vượt đèn đỏ + quên bằng lái + nồng độ cồn*), tách thành các truy vấn con đã chuẩn hóa sang thuật ngữ luật và truy xuất **song song** để không bỏ sót điều khoản.
- **Reranker và Ngưỡng tin cậy chống ảo giác:** Xếp hạng lại ứng viên sau Hybrid Search; tự động **từ chối trả lời** khi thiếu căn cứ trong kho dữ liệu để hạn chế hallucination.
- **Quản lý hiệu lực và Corrective RAG (CRAG):** Tự động lọc bỏ văn bản `het_hieu_luc` (ví dụ *NĐ 100/2019/NĐ-CP* thay thế bởi *NĐ 168/2024/NĐ-CP*); tùy chọn tra cứu trực tuyến bổ sung (Google Search Grounding qua SDK `google-genai`) ưu tiên nguồn chính thống `vbpl.vn`, `vanban.chinhphu.vn`.
- **Chế độ So sánh và Inspect trực quan:** Màn hình chia đôi đối chiếu **Naive RAG** vs **Hybrid RAG + Reranker** kèm bảng điểm `BM25 / Vector / RRF / Rerank` phục vụ bảo vệ trước hội đồng.
- **Chạy được ngay (Zero-blocker):** Hỗ trợ chuyển đổi linh hoạt giữa chế độ cục bộ không cần API key (`memory` + `local_hash` + `lexical` + `mock`) và chế độ đầy đủ (`qdrant` + `gemini` + `jina`).

---

## 2. Kiến trúc hệ thống

```mermaid
flowchart TD
    subgraph INGEST["1. Luồng nạp tài liệu (Ingestion Pipeline)"]
        A1["DOCX / PDF text-based / TXT / MD"] --> A2["Parser (giữ bảng Markdown)"]
        A2 --> A3["Structure-aware Chunking & Fixed-size Chunking"]
        A3 --> A4["SQLite Metadata (số hiệu, hiệu lực, source_url)"]
        A3 --> A5["Dense Embedding + BM25 tiếng Việt"]
        A5 --> DB["Qdrant (Docker) hoặc Memory Index"]
    end

    subgraph QUERY["2. Luồng truy vấn & trả lời (Query Pipeline)"]
        Q1["Câu hỏi / Tình huống"] --> Q2["Query Router"]
        Q2 -->|"Câu hỏi đơn"| Q4["Hybrid Search (BM25 + Vector + RRF)"]
        Q2 -->|"Tình huống đa hành vi"| Q3["Query Decomposition & chuẩn hóa thuật ngữ"]
        Q3 -->|"Chạy song song asyncio"| Q4
        DB -.->|"Lọc con_hieu_luc"| Q4
        Q4 --> Q5["Reranker (Top-20 → Top-5)"]
        Q5 --> Q6{"Điểm >= Ngưỡng?"}
        Q6 -->|"Có"| Q7["LLM tổng hợp + trích dẫn [Nguồn X]"]
        Q6 -->|"Không"| Q8["Từ chối hoặc CRAG (vbpl.vn / vanban.chinhphu.vn)"]
    end
```

---

## 3. Cấu trúc thư mục và Phân công nhóm 3 người

```text
d:\uneti\ttck\
├── backend/
│   ├── app/
│   │   ├── api/                 # Người 2: REST API (health, documents, chat, compare)
│   │   ├── db/store.py          # Người 2: SQLite lưu metadata văn bản, chunks & chat logs
│   │   ├── rag/                 # Người 1: Parser, Chunking, Tokenizer, Hybrid Retriever,
│   │   │                        #          Reranker, Query Decomposition, LLM & Pipeline
│   │   ├── config.py            # Cấu hình Pydantic Settings đọc từ .env
│   │   ├── schemas.py           # API Contract (Pydantic models)
│   │   └── main.py              # Khởi tạo FastAPI + CORS
│   ├── tests/                   # Unit & integration tests (pytest)
│   ├── requirements.txt         # Phụ thuộc chuẩn (tương thích Python 3.13 Windows)
│   └── requirements-local-ml.txt# Ghi chú tùy chọn ML local cho GPU VRAM >= 8GB
├── frontend/                    # Người 3: React 18 + Vite + TypeScript + Tailwind CSS
│   └── src/
│       ├── components/
│       │   ├── ChatView.tsx     # Tra cứu, phân tích tình huống & panel nguyên văn trích dẫn
│       │   ├── CompareView.tsx  # So sánh Naive RAG vs Hybrid RAG kèm bảng điểm
│       │   └── DocumentsView.tsx# Quản trị văn bản, hiệu lực, upload & xem trước chunks
│       ├── api.ts               # Gọi REST API backend (/api/*)
│       ├── types.ts             # TypeScript types khớp schemas.py
│       └── App.tsx
├── data/
│   ├── raw/                     # Văn bản pháp luật đầu vào (hiện có 2 trích đoạn mẫu kiểm thử)
│   └── eval/
│       └── golden_dataset.sample.json # Bộ 10 câu hỏi mẫu (mở rộng lên 60–80 câu khi làm báo cáo)
├── eval/
│   └── run_ablation.py          # Người 1: Script đánh giá Ablation Study 4 cấu hình
├── docker-compose.yml           # Dịch vụ Qdrant Vector DB
├── .env.example                 # Mẫu biến môi trường
├── TONG_QUAN_DE_TAI.md          # Tài liệu tổng quan nghiên cứu
└── README.md
```

---

## 4. Yêu cầu môi trường, Cài đặt và Cách chạy project (Windows PowerShell)

### Yêu cầu
- **Python** 3.11+ (đã kiểm thử với `Python 3.13.13`)
- **Node.js** 18+ và `npm`
- **Docker Desktop** *(tùy chọn, chỉ cần khi bật `VECTOR_BACKEND=qdrant`)*

### 4.1. Cài đặt lần đầu (sau khi `git clone`)
```powershell
git clone https://github.com/LeeTuann/hethongphapluat.git
cd hethongphapluat
Copy-Item .env.example .env

# Cài Backend
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Cài Frontend
cd frontend
npm install
cd ..
```
> Mặc định `.env.example` chạy được ngay không cần API key (`VECTOR_BACKEND=memory`, `EMBEDDING_PROVIDER=local_hash`, `RERANKER_PROVIDER=lexical`, `LLM_PROVIDER=mock`). Nếu muốn tìm ngữ nghĩa tiếng Việt thật không tốn quota, đổi `EMBEDDING_PROVIDER=local_onnx` (xem mục 5).

### 4.2. Chạy project hàng ngày (2 cửa sổ PowerShell)

*(Tùy chọn)* Nếu bật `VECTOR_BACKEND=qdrant` trong `.env`, chạy Qdrant bằng Docker trước:
```powershell
docker compose up -d
```
*(Dashboard Qdrant: `http://localhost:6333/dashboard`.)*

**Terminal 1: Backend (FastAPI tại cổng `8000`):**
```powershell
cd d:\uneti\ttck
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```
- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

**Terminal 2: Frontend (React + Vite tại cổng `5173`):**
```powershell
cd d:\uneti\ttck\frontend
npm run dev
```
- Mở trình duyệt tại: **`http://localhost:5173`** *(Vite tự proxy `/api` sang `http://127.0.0.1:8000`)*.

### 4.3. Trình tự test nhanh trên giao diện (`http://localhost:5173`)

1. **Tab `Quản trị Văn bản` (Nạp dữ liệu và kiểm tra cắt đoạn):**
   - **Nạp mẫu nhanh (2 trích đoạn):** test tức thì `168/2024/NĐ-CP` (còn hiệu lực) và `100/2019/NĐ-CP` (hết hiệu lực).
   - **Nạp bộ luật thực tế (4 văn bản Công báo CP):** nạp trọn bộ 453 trang (`36/2024/QH15`, `168/2024/NĐ-CP`, `151/2024/NĐ-CP`, `100/2019/NĐ-CP`). Lần sau khởi động lại sẽ đọc từ cache SQLite, không tính lại embedding.
   - **Nhập trực tiếp từ URL chính thống:** bấm nút **Điền nhanh** (`Luật 36/2024/QH15`, `NĐ 168/2024/NĐ-CP`, `NĐ 151/2024/NĐ-CP`) → **Tải từ URL và Đánh chỉ mục**. Thử dán một link thương mại (`https://thuvienphapluat.vn/...`) để xác nhận hệ thống chặn theo quy tắc `[BR-legal-rag-007]`.
   - Bấm **Xem chunks** ở từng văn bản để đối chiếu `Structure-aware` và `Fixed-size`.
2. **Tab `Tra cứu và Tình huống` (3 câu test chuẩn):**
   - **Tình huống đa hành vi (Query Decomposition):** *“Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn 0,3 mg/lít khí thở thì bị phạt bao nhiêu tiền, trừ mấy điểm và có bị giữ xe không?”* → kiểm tra truy vấn con đã tách và bấm `[Nguồn 1]`, `[Nguồn 2]` để xem nguyên văn điều khoản.
   - **Lọc hiệu lực văn bản:** *“Mức phạt vượt đèn đỏ xe máy hiện nay là bao nhiêu?”* → bật **Chỉ văn bản còn hiệu lực**, kết quả chỉ trích dẫn `168/2024/NĐ-CP` và loại bỏ `100/2019/NĐ-CP`.
   - **Chống ảo giác và CRAG (câu ngoài phạm vi):** *“Thủ tục ly hôn thuận tình và chia tài sản chung vợ chồng quy định thế nào?”* → tắt CRAG sẽ **từ chối trả lời**; bật CRAG (khi có Gemini key) sẽ tra cứu trực tuyến bổ sung từ nguồn chính thống.
3. **Tab `So sánh Naive vs Hybrid`:**
   - Nhập câu tình huống ở trên để xem 2 cột đối chiếu song song kèm bảng điểm `BM25 / Vector / RRF / Rerank`.

---

## 5. Cấu hình `.env` (Khuyến nghị cho Laptop Ryzen 9 6900HX + RTX 3050 Ti 4GB)

Do RTX 3050 Ti có **4GB VRAM**, không nên nạp đồng thời cả `BAAI/bge-m3` lẫn `BAAI/bge-reranker-v2-m3` ở local trên GPU. Cấu hình tối ưu nhất cho nhóm là gọi API cho Embedding/LLM/Reranker và chạy BM25 + Docker Qdrant tại máy:

| Biến `.env` | Chế độ Dev/Offline | Chế độ 0 đồng (khuyên dùng) | Chế độ Cloud đầy đủ |
| :--- | :--- | :--- | :--- |
| `VECTOR_BACKEND` | `memory` | `memory` hoặc `qdrant` | `qdrant` (Docker) |
| `EMBEDDING_PROVIDER` | `local_hash` | `local_onnx` *(0 quota API!)* | `gemini` (`gemini-embedding-001`) |
| `LOCAL_EMBEDDING_MODEL` | *(không dùng)* | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | *(không dùng)* |
| `LLM_PROVIDER` | `mock` | `gemini` *(hoặc `groq`/`openrouter`/`ollama`)* | `gemini` (`gemini-2.5-flash`) |
| `GEMINI_FALLBACK_MODEL` | *(không dùng)* | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` |
| `QUERY_DECOMPOSE_USE_LLM` | `false` | `false` *(tiết kiệm 50% quota LLM)* | `true` |
| `GEMINI_API_KEYS` | *(để trống)* | Nhiều key nhóm phân tách dấu `,` để tự xoay vòng | *(tùy chọn)* |
| `LLM_FALLBACK_ORDER` | `groq,openrouter,ollama,mock` | `groq,openrouter,ollama,mock` | `groq,openrouter,ollama,mock` |
| `GROQ_API_KEY` | *(để trống)* | Key miễn phí [console.groq.com](https://console.groq.com/keys) | *(tùy chọn dự phòng)* |
| `OPENROUTER_API_KEY` | *(để trống)* | Key `:free` [openrouter.ai](https://openrouter.ai/keys) | *(tùy chọn dự phòng)* |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Chạy local tại `http://localhost:11434` (nếu cài Ollama) | *(tùy chọn dự phòng)* |
| `TAVILY_API_KEY` / `SERPER_API_KEY` | *(để trống)* | Khóa tìm web miễn phí cho **CRAG** (tránh lỗi `429` của Gemini Grounding) | *(tùy chọn)* |
| `RERANKER_PROVIDER` | `lexical` | `lexical` hoặc `local_onnx` (`BAAI/bge-reranker-v2-m3-int8`) | `jina` (`JINA_API_KEY`) hoặc `cohere` (`COHERE_API_KEY`) |
| `RERANK_CONFIDENCE_THRESHOLD` | `0.22` | Tinh chỉnh theo Golden Dataset | Tinh chỉnh theo Golden Dataset |

> Khi dùng `EMBEDDING_PROVIDER=local_onnx`, hệ thống tải model ONNX đa ngữ (~220 MB) **một lần duy nhất** rồi chạy ngay trên CPU/GPU máy bạn: nạp toàn bộ 453 trang luật tốn **0 lượt gọi API**. Khi dùng `LLM_PROVIDER=gemini` và hết quota (`429`), backend tự động chuyển lần lượt qua các key trong `GEMINI_API_KEYS` → `gemini-3.5-flash-lite` → `Groq` → `OpenRouter` → `Ollama` → `mock`. Khi bật công tắc **CRAG**, nhánh Corrective RAG sử dụng `google_search` grounding từ SDK `google-genai` để tra cứu bổ sung ưu tiên từ `vbpl.vn` và `vanban.chinhphu.vn`.

---

## 6. Tài liệu API chính

| Method | Endpoint | Mô tả |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Kiểm tra trạng thái backend, provider và số văn bản/chunks |
| `GET` | `/api/documents/domains` | Liệt kê 6 nhóm pháp luật Demo kèm số lượng văn bản và chunks |
| `GET` | `/api/documents/catalog` | Danh mục văn bản chính thống từ Công báo CP theo 6 nhóm luật (`?linh_vuc=...`) |
| `GET` | `/api/documents` | Liệt kê văn bản trong kho (hỗ trợ lọc `?linh_vuc=...`) |
| `POST` | `/api/documents/seed-sample` | Nạp nhanh 2 trích đoạn mẫu kiểm thử (`168/2024` và `100/2019`) |
| `POST` | `/api/documents/seed-corpus` | Nạp trọn bộ 5 văn bản Giao thông đường bộ toàn văn từ `data/raw/corpus/` (gồm cả `238/2026/NĐ-CP`) |
| `POST` | `/api/documents/import-url` | Tải và đánh chỉ mục trực tiếp từ URL chính thống (`congbao.chinhphu.vn`, `chinhphu.vn`, `vbpl.vn`) |
| `POST` | `/api/documents/upload` | Tải lên file `.docx`/`.pdf`/`.txt`/`.md` kèm metadata pháp lý |
| `GET` | `/api/documents/{doc_id}/chunks?strategy=structure\|fixed` | Xem trước các đoạn văn bản đã cắt |
| `PATCH` | `/api/documents/{doc_id}/status` | Đổi trạng thái `con_hieu_luc` / `het_hieu_luc` / `sua_doi` |
| `DELETE` | `/api/documents/{doc_id}` | Xóa văn bản và toàn bộ chunks/vectors liên quan |
| `POST` | `/api/chat` | Tra cứu và hỏi đáp (`mode`: `"hybrid"` hoặc `"naive"`) |
| `POST` | `/api/compare` | Chạy song song Naive RAG và Hybrid RAG để đối chiếu |

---

## 7. 6 Nhóm pháp luật Demo, Dữ liệu thật và Thực nghiệm Ablation Study

### 6 Nhóm pháp luật Việt Nam cho bản Demo
| Mã `linh_vuc` | Nhóm luật | Lĩnh vực / Chủ đề bao gồm | Phạm vi điều chỉnh |
| :--- | :--- | :--- | :--- |
| `dan_su` | **Dân sự** | Dân sự, Hôn nhân và Gia đình | Quyền sở hữu, hợp đồng, thừa kế, bồi thường thiệt hại, kết hôn và ly hôn |
| `hinh_su` | **Hình sự** | Tội phạm, hình phạt, trách nhiệm hình sự | Quy định về tội phạm, hình phạt và trách nhiệm hình sự đối với hành vi nguy hiểm cho xã hội |
| `hanh_chinh` | **Hành chính** | Xử lý VPHC, Tố tụng hành chính, Xuất nhập cảnh, Điều ước quốc tế | Quản lý hành chính nhà nước, xử lý vi phạm hành chính, khiếu kiện hành chính, xuất nhập cảnh và điều ước quốc tế |
| `kinh_te_lao_dong` | **Kinh tế và Lao động** | Doanh nghiệp, Thương mại, Thuế, Đầu tư, Lao động | Hoạt động doanh nghiệp, đầu tư, thương mại, thuế và quan hệ lao động |
| `dat_dai_moi_truong` | **Đất đai và Môi trường** | Đất đai, Tài nguyên, Bảo vệ môi trường | Quản lý, sử dụng đất đai, tài nguyên thiên nhiên và bảo vệ môi trường |
| `giao_thong` | **Giao thông vận tải** | Giao thông đường bộ, An toàn giao thông, Vận tải | Quản lý kết cấu hạ tầng đường bộ, trật tự an toàn giao thông và xử phạt vi phạm giao thông |

> Trên tab **Quản trị Văn bản**, hệ thống hiển thị sẵn 6 thẻ lọc (2 hàng × 3 cột) kèm khung **Kho văn bản chính thống từ Công báo Chính phủ (1-click tải và đánh chỉ mục)** gồm **19 văn bản mới nhất / Văn bản hợp nhất (VBHN 2025-2026)** đang có hiệu lực thực tế cho cả 6 nhóm.

### 2 cách nạp văn bản pháp luật chính thống
1. **Cách 1: Nhập trực tiếp từ URL cổng pháp luật chính thống.** Trong tab **Quản trị Văn bản** (hoặc gọi `POST /api/documents/import-url`), dán link từ `congbao.chinhphu.vn`, `vanban.chinhphu.vn`, `chinhphu.vn`, `vbpl.vn` hoặc `quochoi.vn`. Hệ thống tự động kiểm tra allowlist chống SSRF/chặn trang thương mại (`BR-legal-rag-007`), bóc metadata và toàn văn HTML (giữ bảng Markdown) hoặc ghép nối tệp PDF/DOCX điện tử đính kèm.
2. **Cách 2: Bộ 5 văn bản Giao thông đường bộ toàn văn (`data/raw/corpus/`).** Đã tải từ Công báo Chính phủ và Cổng TTĐT Chính phủ (`36/2024/QH15`, `168/2024/NĐ-CP`, `238/2026/NĐ-CP` sửa đổi NĐ 168/2024, `151/2024/NĐ-CP` và `100/2019/NĐ-CP` hết hiệu lực). Bấm nút **Nạp sẵn cụm Giao thông (5 VB Công báo CP)** trên giao diện (hoặc `POST /api/documents/seed-corpus`), hoặc chạy lại script cập nhật:
   ```powershell
   backend\.venv\Scripts\python.exe backend\scripts\fetch_official_corpus.py
   ```

> **Lưu ý:** Hai file `data/raw/mau_nd_168_2024_gtdb.txt` và `data/raw/mau_nd_100_2019_gtdb.txt` vẫn được giữ riêng cho `/api/documents/seed-sample` và `pytest` / `eval/run_ablation.py` chạy nhanh offline. Không cào dữ liệu (scraping) từ các trang thương mại có bản quyền biên tập (`thuvienphapluat.vn`, `luatvietnam.vn`). Mở rộng `data/eval/golden_dataset.sample.json` lên **60-80 câu hỏi có gán nhãn** khi hoàn thiện báo cáo.

### Chạy kiểm thử tự động (pytest)
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### Chạy thực nghiệm Ablation Study (4 cấu hình)
```powershell
backend\.venv\Scripts\python.exe eval\run_ablation.py
```
Kết quả (`Recall@5`, `MRR`, `NDCG@5`, `Refusal Accuracy`, `Avg Latency`) sẽ in thành bảng Markdown và lưu tại `eval/ablation_results.json`.

---

## 8. Tuyên bố miễn trừ trách nhiệm

Hệ thống chỉ đóng vai trò **công cụ hỗ trợ tra cứu, phân tích sơ bộ và tổng hợp căn cứ pháp lý có trích dẫn để người dùng đối chiếu**; không thay thế tư vấn pháp lý chính thức của luật sư hoặc cơ quan có thẩm quyền. Bài toán OCR chuyên sâu cho PDF scan ảnh mờ và huấn luyện/fine-tune LLM từ đầu không nằm trong phạm vi mặc định của dự án.
