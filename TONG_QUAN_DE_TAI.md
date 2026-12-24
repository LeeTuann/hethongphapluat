# TỔNG QUAN ĐỀ TÀI: HỆ THỐNG WEB TRA CỨU, PHÂN TÍCH TÌNH HUỐNG & HỎI ĐÁP PHÁP LUẬT VIỆT NAM ỨNG DỤNG HYBRID RAG

> **Phiên bản:** Tài liệu tổng quan định hướng cho nhóm thực hiện (định hướng chuyên sâu mảng **Pháp luật Việt Nam**)  
> **Quy mô:** 3 thành viên | **Thời gian:** 4 tuần | **Phần cứng chính:** Laptop AMD Ryzen 9 6900HX

---

## 1. Thông tin chung & Tên đề tài gợi ý

### Tên đề tài chuẩn học thuật
* **Bản tổng quát cho mảng Pháp luật (khuyên dùng):**  
  *"Nghiên cứu và xây dựng hệ thống Web tra cứu, phân tích tình huống và hỏi đáp văn bản pháp luật Việt Nam ứng dụng Hybrid RAG kết hợp Corrective RAG"*
* **Bản gắn trực tiếp 1 lĩnh vực cụ thể (ví dụ Giao thông hoặc Lao động):**  
  *"Nghiên cứu và xây dựng hệ thống Web tra cứu, phân tích tình huống pháp luật [Giao thông đường bộ / Lao động] ứng dụng Hybrid RAG tối ưu hóa truy xuất và giảm thiểu ảo giác"*

### Lý do chọn đề tài
Đề tài tránh được nhược điểm của các đồ án "gọi API chatbot đơn giản", vì tập trung giải quyết các bài toán cốt lõi của Legal AI trong thực tiễn: **độ chính xác truy xuất điều luật, phân tích tình huống nhiều hành vi pháp lý, trích dẫn kiểm chứng được về nguồn chính thống (`vbpl.vn`), kiểm soát ảo giác (hallucination) và lọc trạng thái hiệu lực văn bản**.

---

## 2. Giải quyết vấn đề gì & Mục tiêu đề tài

### 2.1. Vấn đề đề tài giải quyết

#### Vấn đề trong thực tiễn
* **Khó tra cứu văn bản quy phạm pháp luật:** Hệ thống Luật – Nghị định – Thông tư thường dài hàng trăm trang, có mối quan hệ hướng dẫn/xử phạt và tham chiếu chéo nhiều điều khoản; tìm kiếm bằng `Ctrl+F` rất dễ bỏ sót.
* **Lệch ngôn ngữ & tình huống pháp lý phức tạp:** Người dân hay hỏi bằng văn nói (*"vượt đèn đỏ"*, *"quên bằng lái"*, *"thử việc quá hạn"*) hoặc kể một **tình huống nhiều tình tiết** liên quan cùng lúc 3–4 điều luật khác nhau.
* **AI phổ thông dễ bịa đặt & dẫn luật cũ:** Hỏi trực tiếp ChatGPT/Gemini dễ gặp tình trạng **ảo giác (hallucination)** — bịa số Điều/Khoản, nhầm mức phạt của nghị định đã hết hiệu lực và không có căn cứ nguyên văn để đối chiếu.

#### Vấn đề kỹ thuật của RAG cơ bản (Naive RAG)
Khi áp dụng RAG cơ bản (cắt đoạn cố định theo ký tự + Vector Search thuần), hệ thống thường gặp 5 lỗi lớn:
1. **Đứt gãy cấu trúc pháp lý:** Văn bản luật có cấu trúc phân cấp chặt chẽ (`Phần → Chương → Mục → Điều → Khoản → Điểm`) và hay tham chiếu chéo (*"trừ quy định tại Khoản 1 Điều này"*). Cắt cố định làm mất ngữ cảnh cha và vỡ bảng biểu/phụ lục mức phạt.
2. **Trượt từ khóa chính xác & từ ghép tiếng Việt:** Vector Search dễ bỏ sót mã số văn bản, số Điều, mức phạt hoặc chỉ số định lượng (*Điều 7 Nghị định 168/2024/NĐ-CP*, *0,25 mg/l khí thở*, *trừ điểm GPLX*).
3. **Bỏ sót điều luật khi hỏi bằng tình huống:** Một tình huống thực tế chứa 3–4 hành vi vi phạm/vấn đề nằm ở nhiều Điều khác nhau. Nén cả đoạn tình huống dài thành 1 vector khiến kết quả chỉ phủ 1–2 ý nổi bật và vướng **khoảng cách ngôn ngữ** (*"vượt đèn đỏ"*, *"uống bia lái xe"* vs *"không chấp hành hiệu lệnh của đèn tín hiệu giao thông"*, *"trong hơi thở có nồng độ cồn"*).
4. **Ảo giác (Hallucination):** Khi câu hỏi ngoài phạm vi hoặc thiếu căn cứ trong kho luật, LLM vẫn có xu hướng tự suy diễn hoặc bịa số Điều thay vì từ chối trả lời.
5. **Rủi ro luật cũ / hết hiệu lực:** Không quản lý trạng thái hiệu lực (`còn hiệu lực` / `hết hiệu lực` / `sửa đổi, bổ sung`) và không có kênh kiểm chứng văn bản mới ban hành.

### 2.2. Mục tiêu đề tài
* **Mục tiêu tổng quát:** Nghiên cứu và xây dựng hệ thống Web tra cứu, phân tích tình huống và hỏi đáp văn bản pháp luật Việt Nam ứng dụng **Hybrid RAG**, nhằm nâng cao độ chính xác truy xuất, trích dẫn đúng nguồn đến từng Điều/Khoản, tự động lọc văn bản còn hiệu lực và giảm thiểu tỷ lệ ảo giác.
* **Mục tiêu cụ thể:**
  1. **Tối ưu tiền xử lý & Chunking pháp lý:** Xây dựng chiến lược cắt đoạn theo cấu trúc phân cấp văn bản (`Chương → Mục → Điều → Khoản`), bảo toàn bảng biểu/phụ lục và gắn đầy đủ metadata pháp lý (loại văn bản, số hiệu, ngày hiệu lực, trạng thái, văn bản thay thế, link nguồn `vbpl.vn`).
  2. **Xây dựng lõi Hybrid RAG + Reranker:** Kết hợp tìm kiếm từ khóa tiếng Việt (**BM25**) với tìm kiếm ngữ nghĩa (**Vector Search**) qua **RRF**, sau đó xếp hạng lại bằng **Cross-Encoder Reranker**.
  3. **Xử lý tình huống pháp lý & chống ảo giác:** Áp dụng phân rã câu hỏi (*Query Decomposition*) để phủ đủ các điều luật liên quan trong tình huống đa hành vi; dùng ngưỡng tin cậy để từ chối khi thiếu căn cứ hoặc kích hoạt tra cứu cổng pháp luật chính thống (*Corrective RAG*).
  4. **Đo lường định lượng (Ablation Study):** Xây dựng bộ kiểm thử **Golden Dataset (60–80 câu hỏi pháp lý)** để so sánh định lượng từng bước cải tiến so với Naive RAG qua các chỉ số `Recall@5`, `MRR`, `NDCG@5`, `Faithfulness`, `Citation Accuracy` và tỷ lệ từ chối đúng câu ngoài phạm vi.
  5. **Hoàn thiện sản phẩm Web:** Xây dựng ứng dụng gồm giao diện hỏi đáp kèm trích dẫn tương tác xem nguyên văn & link `vbpl.vn`, màn hình so sánh trực quan (*Naive RAG vs. Hybrid RAG*) và trang quản trị văn bản/trạng thái hiệu lực.

---

## 3. Phạm vi đề tài & Lựa chọn cụm văn bản Pháp luật trọng tâm

### 3.1. Trong phạm vi thực hiện
* **Dữ liệu:**
  * Hệ thống Web thiết kế tổng quát, cho phép quản trị viên nạp các văn bản quy phạm pháp luật dạng **DOCX, HTML sạch hoặc PDF văn bản gốc** (text-based) từ nguồn chính thống.
  * Phần **nghiên cứu & đánh giá định lượng** tập trung sâu trên **1 cụm văn bản pháp luật trọng tâm** (3–4 văn bản chính + tùy chọn 1 văn bản cũ gắn `het_hieu_luc` để kiểm chứng bộ lọc hiệu lực).
* **Kỹ thuật & Chức năng:**
  * Trọn vẹn pipeline: Parse giữ bảng → Structure-aware Chunking → Hybrid Search (BM25 tiếng Việt + Vector + RRF) → Reranker → Query Decomposition cho tình huống → Lọc trạng thái còn hiệu lực → Trả lời có trích dẫn kèm link nguồn gốc.
  * Sử dụng **LLM qua API** (không tự huấn luyện hay fine-tune LLM từ đầu) để tập trung toàn lực tối ưu hóa pipeline RAG.
  * Nhánh mở rộng kiểm tra văn bản mới trực tuyến (*Corrective RAG*) sử dụng **Search API hợp pháp**, giới hạn tên miền cổng chính thống (`vbpl.vn`, `vanban.chinhphu.vn`).

### 3.2. Ngoài phạm vi (Giới hạn rõ để tránh ôm đồm)
* **Không** làm bài toán OCR chuyên sâu cho file PDF scan ảnh mờ, nghiêng hoặc tài liệu viết tay.
* **Không** cào dữ liệu (scraping) từ các website pháp luật thương mại có bản quyền/tường lửa (`thuvienphapluat.vn`, `luatvietnam.vn`).
* **Không** thay thế tư vấn pháp lý chính thức của luật sư hay cơ quan có thẩm quyền — hệ thống chỉ đóng vai trò **công cụ tra cứu và tổng hợp căn cứ pháp lý có trích dẫn để người dùng đối chiếu**.

### 3.3. Lựa chọn cụm văn bản Pháp luật (Case Study 4 tuần)

> **Nguyên tắc sống còn:** Chỉ chọn **1 trong 2 cụm** dưới đây để làm sạch dữ liệu và chạy thực nghiệm sâu trong 4 tuần. Nguồn tải chính thống, sạch dạng DOCX/HTML/PDF text-based tại **[vbpl.vn](https://vbpl.vn)** và **`vanban.chinhphu.vn`**.

| Tiêu chí | Cụm 1: Giao thông đường bộ *(Khuyên dùng số 1)* | Cụm 2: Pháp luật Lao động |
| :--- | :--- | :--- |
| **Văn bản còn hiệu lực** | • **Luật TTATGTĐB số 36/2024/QH15** (hiệu lực 01/01/2025)<br>• **Nghị định 168/2024/NĐ-CP** (xử phạt VPHC & trừ điểm, phục hồi điểm GPLX)<br>• **Nghị định 151/2024/NĐ-CP** (quy định chi tiết thi hành Luật) | • **Bộ luật Lao động số 45/2019/QH14** (hiệu lực 01/01/2021)<br>• **Nghị định 145/2020/NĐ-CP** (hợp đồng, tiền lương, thời giờ làm việc, tranh chấp)<br>• **Nghị định 12/2022/NĐ-CP** (xử phạt VPHC lĩnh vực lao động, BHXH) |
| **Văn bản cũ để demo lọc hiệu lực** | Nạp thêm **Nghị định 100/2019/NĐ-CP** gắn trạng thái `het_hieu_luc` (để chứng minh hệ thống tự lọc bỏ mức phạt cũ và chỉ trích dẫn NĐ 168/2024 mới) | Có thể minh họa bằng sửa đổi/bổ sung qua metadata `sua_doi` & `het_hieu_luc` |
| **Tình huống demo mẫu** | *"Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt bao nhiêu, trừ mấy điểm GPLX, có bị giữ xe không?"* | *"Công ty ký hợp đồng thử việc 90 ngày cho vị trí không yêu cầu trình độ cao đẳng trở lên, sau đó tự ý cho nghỉ việc không báo trước và giữ bằng gốc thì vi phạm điều nào?"* |
| **Thế mạnh khi bảo vệ** | Tình huống đời sống cực kỳ quen thuộc, có tính thời sự cao (quy định trừ điểm GPLX), dễ kiểm chứng đúng sai & chạm ngưỡng rõ với Bộ luật Hình sự | Dữ liệu rất chuẩn, sát nhu cầu sinh viên sắp đi thực tập/đi làm (hợp đồng, lương làm thêm giờ, nghỉ phép) |

### Bộ Metadata chuẩn cho mỗi văn bản & chunk
Mỗi đoạn văn bản (chunk) lưu trong Qdrant và DB phải gắn kèm metadata:
* `doc_id`, `so_hieu` (ví dụ: `168/2024/NĐ-CP`), `ten_van_ban`
* `loai_van_ban` (`Luật` / `Nghị định` / `Thông tư`), `linh_vuc` (`giao_thong` / `lao_dong` / ...)
* `chuong`, `muc`, `dieu`, `khoan`, `diem`, `page_number`
* `ngay_ban_hanh`, `ngay_hieu_luc`, `trang_thai` (`con_hieu_luc` / `het_hieu_luc` / `sua_doi`)
* `van_ban_thay_the` (số hiệu văn bản thay thế nếu đã hết hiệu lực, để truy vết lịch sử luật)
* `source_url` (liên kết trực tiếp về `vbpl.vn` hoặc `vanban.chinhphu.vn`)
* `is_table` (đánh dấu chunk chứa bảng biểu/phụ lục mức phạt)

---

## 4. Kiến trúc hệ thống & Lõi thuật toán

### Sơ đồ tổng thể (2 luồng Ingestion & Query)

```mermaid
flowchart TD
    subgraph INGEST["1. Luồng nạp tài liệu (Ingestion Pipeline)"]
        A1["File DOCX / PDF text-based"] --> A2["Parse văn bản & giữ nguyên bảng biểu"]
        A2 --> A3["Structure-aware Chunking (Chương/Điều/Khoản + Header cha)"]
        A3 --> A4["Gắn Metadata (số hiệu, ngày hiệu lực, trạng thái, source_url)"]
        A4 --> A5["Sinh Dense Embedding"]
        A4 --> A6["Tách từ tiếng Việt & lập chỉ mục BM25 / Sparse"]
        A5 --> DB["Qdrant (Dense + Sparse + Metadata Filter)"]
        A6 --> DB
        A4 --> APPDB["SQLite / PostgreSQL (Văn bản, Chunks, Log)"]
    end

    subgraph QUERY["2. Luồng truy vấn & trả lời (Query Pipeline)"]
        Q1["Câu hỏi hoặc Tình huống người dùng"] --> Q2["Query Router"]
        Q2 -->|"Câu hỏi đơn giản"| Q4["Hybrid Search (BM25 + Vector + RRF)"]
        Q2 -->|"Tình huống đa ý định"| Q3["Query Decomposition & chuẩn hóa thuật ngữ"]
        Q3 -->|"Chạy song song asyncio"| Q4
        DB -.->|"Lọc trạng thái: con_hieu_luc"| Q4
        Q4 --> Q5["Cross-Encoder Reranker (Top-20 → Top-5 / mỗi ý)"]
        Q5 --> Q6{"Điểm Rerank >= Ngưỡng?"}
        Q6 -->|"Có (đủ căn cứ)"| Q7["LLM tổng hợp + ép trích dẫn [Nguồn X]"]
        Q6 -->|"Không (thiếu / nghi luật mới)"| Q8["Nhánh Corrective RAG (Search API: site:vbpl.vn, vanban.chinhphu.vn)"]
        Q8 -->|"Có nguồn chính thống"| Q9["Trả lời kèm nhãn [Tra cứu trực tuyến] & link gốc"]
        Q8 -->|"Không có căn cứ"| Q10["Từ chối trả lời & thông báo phạm vi dữ liệu"]
        Q7 --> OUT["Hiển thị câu trả lời + Chip trích dẫn tương tác"]
        Q9 --> OUT
        Q10 --> OUT
    end
```

### Giải thích các thành phần cốt lõi

1. **Structure-aware Chunking (kết hợp Parent-Child):**
   * Tách theo ranh giới logic (`Điều → Khoản`) thay vì cắt cứng theo số ký tự.
   * **Gắn ngữ cảnh cha vào đầu mỗi chunk** (ví dụ: `[Nghị định 168/2024 | Chương II | Điều 7] ...`) để tránh mất ngữ cảnh khi tìm kiếm.
   * Giữ nguyên bảng biểu dưới dạng Markdown/HTML sạch để LLM đọc chính xác các dòng/cột.
   * *Mở rộng:* Truy xuất trên chunk nhỏ (Khoản) để đạt độ chính xác cao, nhưng nạp ngữ cảnh rộng hơn (toàn bộ Điều) vào LLM khi sinh câu trả lời.

2. **Hybrid Search (BM25 tiếng Việt + Vector Search + RRF):**
   * **Vector Search (Dense):** Bắt tốt ý nghĩa tương đồng và câu hỏi diễn đạt tự nhiên.
   * **BM25 (Sparse):** Xử lý tách từ tiếng Việt (dùng `underthesea` hoặc `pyvi` để không tách vỡ từ ghép pháp lý như *"giấy phép lái xe"*, *"nồng độ cồn"*, *"hợp đồng lao động"*, *"vi phạm hành chính"*), bắt chính xác mã số văn bản, số Điều và con số.
   * **RRF (Reciprocal Rank Fusion):** Hợp nhất hai bảng xếp hạng theo thứ hạng (ổn định hơn cộng điểm thô khác thang đo):

   $$\text{RRF}(d) = \sum_{r \in \{\text{BM25}, \text{Dense}\}} \frac{1}{k + \text{rank}_r(d)}$$

   *(thường chọn hằng số $k = 60$).*

3. **Reranker (Xếp hạng lại) & Ngưỡng chống ảo giác:**
   * Đưa **Top 15–20** ứng viên từ Hybrid Search qua mô hình Cross-Encoder Reranker để chấm điểm lại độ liên quan thực sự giữa `(query, chunk)`.
   * Chỉ giữ **Top 5** đoạn tốt nhất có điểm vượt ngưỡng tin cậy (`score >= threshold`). Nếu không có đoạn nào đạt ngưỡng, hệ thống tuyệt đối không ép LLM suy diễn.

4. **Query Decomposition cho câu hỏi tình huống:**
   * Với câu hỏi dài chứa nhiều tình tiết (*ví dụ: vượt đèn đỏ + quên bằng lái + nồng độ cồn*), **Query Router** kích hoạt LLM để tách thành các truy vấn con đã chuẩn hóa sang thuật ngữ chuyên ngành.
   * Hệ thống chạy Hybrid Search **song song** (`asyncio.gather`) cho từng ý, rerank riêng từng ý và loại trùng lặp trước khi tổng hợp câu trả lời theo từng hành vi kèm căn cứ riêng biệt.

5. **Liên kết nguồn luật chính thống & Cơ chế Corrective RAG (CRAG):**
   * **Nguồn ưu tiên (chính thống, công khai):** `vbpl.vn` (Cơ sở dữ liệu quốc gia về VBPL - Bộ Tư pháp) và `vanban.chinhphu.vn`.
   * **Nguyên tắc an toàn & đạo đức học thuật:** Không viết bot cào trái phép các trang thương mại có bản quyền biên tập/tường lửa (`thuvienphapluat.vn`, `luatvietnam.vn`).
   * **2 lớp liên kết:**
     * *Lớp 1 (Cốt lõi — 80%):* Lưu `source_url` gốc + `trang_thai` hiệu lực trong kho nội bộ; khi Admin nạp văn bản mới sẽ đánh dấu văn bản cũ là `het_hieu_luc` để bộ lọc Qdrant tự loại ra khỏi kết quả mặc định.
     * *Lớp 2 (Mở rộng — 20%):* Khi điểm Rerank thấp (hoặc người dùng bật chế độ *"Kiểm tra văn bản mới nhất trực tuyến"*), kích hoạt **Search API hợp pháp** (như *Gemini Google Search Grounding* hoặc *Tavily/Serper* giới hạn `vbpl.vn`, `vanban.chinhphu.vn`) và gắn nhãn rõ `[Nguồn tra cứu trực tuyến]` kèm đường dẫn kiểm chứng.

---

## 5. Công nghệ đề xuất & Cấu hình cho Laptop R9 6900HX

CPU **AMD Ryzen 9 6900HX** (8 nhân / 16 luồng) chạy rất dư giả các dịch vụ Docker, FastAPI, BM25 và Frontend.

### Tech Stack tổng thể

| Thành phần | Công nghệ đề xuất | Lý do lựa chọn |
| :--- | :--- | :--- |
| **Backend & AI Pipeline** | Python `FastAPI` | Chung ngôn ngữ với thư viện AI/NLP, hỗ trợ tốt `async` & SSE streaming |
| **Vector & Hybrid Search DB** | `Qdrant` (Docker) | 1 container gọn nhẹ, hỗ trợ Dense + Sparse Vector và lọc Metadata nhanh |
| **App Database** | `SQLite` (hoặc `PostgreSQL`) | Lưu thông tin văn bản, lịch sử chat, phản hồi và log đánh giá |
| **Document Parsing** | `python-docx`, `PyMuPDF`, `pdfplumber` (hoặc `Docling`) | Đọc sạch DOCX/PDF text-based, hỗ trợ trích xuất bảng biểu |
| **Tách từ tiếng Việt (BM25)** | `underthesea` hoặc `pyvi` + `rank_bm25` / Sparse Qdrant | Xử lý chính xác từ ghép tiếng Việt |
| **LLM sinh câu trả lời** | **API:** Gemini API (`gemini-2.5-flash`) / Groq / OpenAI | Tiếng Việt tốt, tốc độ 1–2s, không tốn VRAM/RAM laptop |
| **Frontend Web** | `React` (Vite) hoặc `Next.js` + `Tailwind CSS` | Phát triển nhanh, dễ dựng panel xem trích dẫn và bảng so sánh điểm |

### Chiến lược chọn Embedding & Reranker theo GPU máy R9 6900HX

| Trường hợp phần cứng | Embedding | Reranker | Ghi chú |
| :--- | :--- | :--- | :--- |
| **Có GPU rời NVIDIA (≥ RTX 3060)** | Chạy local `BAAI/bge-m3` (hoặc `AITeamVN/Vietnamese_Embedding`) | Chạy local `BAAI/bge-reranker-v2-m3` | Miễn phí hoàn toàn, kiểm soát tốt khi chạy batch thực nghiệm |
| **Chỉ dùng CPU (hoặc không có CUDA)** | API Embedding (Gemini Embedding / Jina / Cohere) hoặc model nhẹ local (`intfloat/multilingual-e5-small` / ONNX) | API Rerank (Jina / Cohere free tier) hoặc bản ONNX quantized cho Top-20 | Nhanh, máy mát; BM25 vẫn chạy local (<10ms) |

---

## 6. Các chức năng chính của ứng dụng Web

1. **Tra cứu & Phân tích tình huống (Giao diện chính):**
   * Hỗ trợ hỏi đáp đơn lẻ lẫn mô tả tình huống nhiều chi tiết (hiển thị các *truy vấn con* hệ thống đã phân rã để người dùng minh bạch kiểm tra).
   * Trả lời streaming (SSE) kèm **chip trích dẫn tương tác** (ví dụ: `[Điều 7 - NĐ 168/2024]`).
   * Click vào chip trích dẫn sẽ mở **khung xem nguyên văn** ở bên phải (bôi đậm đoạn căn cứ, hiển thị metadata hiệu lực và nút mở link gốc `vbpl.vn` / `vanban.chinhphu.vn`).
   * Công tắc tùy chọn: *"Kiểm tra thêm nguồn luật trực tuyến (CRAG)"* và cảnh báo rõ ràng khi thông tin ngoài kho nội bộ.
2. **Chế độ So sánh & Inspect *(Điểm nhấn demo hội đồng)*:**
   * Chia đôi màn hình cho cùng 1 câu hỏi giữa **Naive RAG** và **Hybrid RAG + Reranker**.
   * Hiển thị trực quan từng đoạn văn bản được truy xuất kèm bảng điểm `BM25 Score`, `Vector Score`, `RRF Rank` và `Rerank Score`.
3. **Trang Quản trị tài liệu (Admin):**
   * Upload file DOCX/PDF (hoặc thêm thông tin văn bản + `source_url`), tự động parse → chunk → index vào Qdrant.
   * Xem trước danh sách các chunk đã cắt để kiểm tra lỗi parse/bảng biểu.
   * Cập nhật trạng thái hiệu lực (`con_hieu_luc` ↔ `het_hieu_luc`), xóa và reindex tài liệu.
4. **Màn hình Đánh giá (Evaluation Dashboard — tùy chọn nhẹ):**
   * Hiển thị biểu đồ kết quả thực nghiệm Ablation Study ngay trong ứng dụng hoặc xuất ra báo cáo/slide.

---

## 7. Kế hoạch Thực nghiệm & Đánh giá (Ablation Study)

### Bộ dữ liệu kiểm thử (Golden Dataset): 60–80 câu hỏi
Mỗi mẫu gồm: `question`, `category`, `expected_doc_ids`, `expected_articles` (Điều/Khoản chuẩn), `reference_answer`.

| Nhóm câu hỏi | Số lượng gợi ý | Mục tiêu kiểm chứng |
| :--- | :---: | :--- |
| Tra cứu trực tiếp / mã điều khoản | 15–20 | Kiểm tra sức mạnh BM25 & Metadata |
| Hỏi bằng ngôn ngữ đời thường (paraphrase) | 15–20 | Kiểm tra sức mạnh Vector Search |
| Tình huống phức tạp đa điều khoản | 10–15 | Kiểm tra Query Decomposition & độ phủ điều luật |
| Câu hỏi liên quan bảng biểu / con số | 10 | Kiểm tra chất lượng Parse & Chunking bảng mức phạt / phụ lục |
| Câu hỏi lọc hiệu lực (luật mới thay luật cũ) | 5–10 | Kiểm tra metadata `trang_thai: con_hieu_luc` & `van_ban_thay_the` |
| Câu hỏi ngoài phạm vi / đánh lừa (gài bẫy) | 10–15 | Đo khả năng từ chối & tỷ lệ giảm ảo giác |

### 4 cấu hình so sánh (Ablation Study)
1. **Cấu hình 1 — Baseline (Naive RAG):** Fixed-size chunking + Vector Search thuần.
2. **Cấu hình 2 — Tối ưu Chunking:** Structure-aware Chunking + Metadata + Vector Search.
3. **Cấu hình 3 — Hybrid Search:** Structure-aware Chunking + BM25 tiếng Việt + Vector Search + RRF.
4. **Cấu hình 4 — Full Pipeline:** Cấu hình 3 + Reranker + Ngưỡng tin cậy chống ảo giác *(+ đánh giá riêng nhánh Query Decomposition cho nhóm câu hỏi tình huống)*.

### Bộ chỉ số đo lường
* **Chỉ số Truy xuất (Retrieval):** `Recall@5`, `MRR` (Mean Reciprocal Rank), `NDCG@5`.
* **Chỉ số Sinh câu trả lời (Generation):** `Faithfulness` (trung thực với ngữ cảnh trích xuất), `Answer Relevancy`, `Citation Accuracy` (tỷ lệ trích đúng Điều/Khoản gốc), `Tỷ lệ từ chối đúng` đối với câu hỏi ngoài phạm vi (có thể kết hợp framework **RAGAS** và chấm tay kiểm chứng chéo một phần).

---

## 8. Phân công nhóm 3 người & Lộ trình 4 tuần

> **Nguyên tắc phối hợp:** Trong **2 ngày đầu**, cả nhóm phải chốt xong **bộ tài liệu**, **metadata schema** và **API contract** (định dạng JSON input/output) để 3 người triển khai song song, không ngồi chờ nhau.

### Phân công vai trò

| Thành viên | Vai trò | Đầu việc chính |
| :--- | :--- | :--- |
| **Người 1** | **AI / RAG Core & Thực nghiệm** | Viết bộ parse giữ bảng; cài đặt Fixed-size & Structure-aware Chunking; BM25 tiếng Việt + Vector + RRF + Reranker; Query Decomposition; xây Golden Dataset & chạy script Ablation Study. |
| **Người 2** | **Backend & Integration** | Dựng Docker Qdrant + DB; xây FastAPI (Upload/Parse/Index/Reindex, API Chat streaming SSE, API Compare/Inspect); prompt ép trích dẫn, ngưỡng chống ảo giác và nhánh CRAG (Search API). |
| **Người 3** | **Frontend Web & QA/Báo cáo** | Xây UI Chat kèm chip trích dẫn + panel xem nguyên văn; chế độ So sánh Naive vs Hybrid; trang Quản trị tài liệu; kiểm thử giao diện, vẽ biểu đồ, viết báo cáo & slide bảo vệ. |

### Lộ trình 4 tuần

| Giai đoạn | Mốc bàn giao bắt buộc (Deliverables) |
| :--- | :--- |
| **Tuần 1 — Nền tảng & Baseline** | Chốt 5–10 văn bản sạch & API contract; dựng xong Docker Qdrant + FastAPI + khung React UI; hoàn thành **Cấu hình 1 (Naive RAG)** chạy end-to-end. |
| **Tuần 2 — Lõi Hybrid RAG** | Hoàn thành Structure-aware Chunking + Metadata + Parse bảng; tích hợp BM25 tiếng Việt + Vector + RRF + Reranker + Ngưỡng từ chối; gắn trích dẫn Điều/Khoản & `source_url`; thêm Query Decomposition cho tình huống. |
| **Tuần 3 — Đánh giá & Hoàn thiện Web** | Tích hợp nhánh mở rộng CRAG (tìm trực tuyến cổng chính thống); hoàn thiện UI So sánh/Inspect & trang Quản trị; xây xong Golden Dataset (60–80 câu) và chạy xong **Ablation Study 4 cấu hình**. |
| **Tuần 4 — Tinh chỉnh & Bảo vệ** | Phân tích các ca sai để tinh chỉnh prompt/threshold/chunking; vẽ biểu đồ số liệu vào báo cáo; chuẩn bị kịch bản demo trực tiếp (kèm bản cache/video dự phòng) và luyện phản biện. |

---

## 9. Rủi ro cần tránh & Câu hỏi phản biện thường gặp

### Rủi ro kỹ thuật cần kiểm soát sớm
* **PDF scan / vỡ bảng:** Kiểm tra file ngay từ ngày 1; nếu bảng biểu phức tạp bị lỗi khi đọc bằng script, ưu tiên chuyển sang DOCX gốc hoặc dùng `pdfplumber`/`Docling` kiểm tra lại từng bảng.
* **Lạm dụng Web Search (CRAG):** Giữ tỷ trọng **80% trọng tâm Hybrid RAG nội bộ / 20% CRAG mở rộng**. Không để Web Search thay thế kho nội bộ vì sẽ mất khả năng đo lường nghiên cứu (`Recall@K`, `MRR`).
* **Trễ do Query Decomposition:** Chỉ kích hoạt tách ý với câu hỏi dài/đa tình huống qua Query Router; câu hỏi ngắn đi thẳng vào Hybrid Search.
* **Sự cố mạng / API limit lúc demo:** Chuẩn bị sẵn video demo dự phòng và test trước quota API trước ngày bảo vệ.

### Các câu hỏi hội đồng hay hỏi (và hướng trả lời)
1. *"Tại sao không đưa thẳng cả tài liệu vào LLM có context dài (long-context) thay vì làm RAG?"*  
   → Chi phí token và độ trễ cao khi kho tài liệu lớn; khó kiểm soát trích dẫn chính xác đến từng đoạn và khó lọc hiệu lực theo metadata; Hybrid RAG mở rộng tốt hơn khi cập nhật hàng trăm văn bản.
2. *"Nếu sang năm ban hành nghị định mới thay thế thì hệ thống xử lý thế nào?"*  
   → Admin cập nhật văn bản mới và đánh dấu văn bản cũ `het_hieu_luc` để bộ lọc Qdrant tự loại bỏ; đồng thời nhánh **CRAG** hỗ trợ tra cứu trực tuyến trên cổng chính thống (`vbpl.vn`, `vanban.chinhphu.vn`) khi kho nội bộ chưa kịp cập nhật.
3. *"Hệ thống có thay thế được luật sư hay cơ quan tư pháp không?"*  
   → Không. Hệ thống đóng vai trò **trợ lý tra cứu và tổng hợp căn cứ pháp lý sơ bộ có trích dẫn nguyên văn để người dùng đối chiếu** (kèm tuyên bố miễn trừ trách nhiệm tư vấn pháp lý chính thức trên giao diện). Khi tình huống thiếu dữ kiện hoặc chạm sang lĩnh vực nằm ngoài kho văn bản (ví dụ tai nạn gây hậu quả nghiêm trọng thuộc *Bộ luật Hình sự*), hệ thống phải nêu rõ giới hạn thay vì suy diễn.
