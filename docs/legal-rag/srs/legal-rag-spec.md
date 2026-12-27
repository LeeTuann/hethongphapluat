---
type: srs
feature: legal-rag
status: draft
updated: 2026-12-25
version: 0.1.0
---

# Tra cứu và Hỏi đáp Pháp luật Việt Nam (Hybrid RAG): Đặc tả Nghiệp vụ (SRS)

## 1. Bối cảnh và Mục tiêu nghiệp vụ

Người dân, sinh viên và nhân viên khi tra cứu văn bản quy phạm pháp luật Việt Nam thường gặp ba rào cản: văn bản dài và tham chiếu chéo phức tạp, ngôn ngữ hỏi đời thường khác thuật ngữ luật và các công cụ AI phổ thông dễ bịa đặt số Điều/Khoản hoặc dẫn văn bản đã hết hiệu lực.

Hệ thống **Tra cứu và Hỏi đáp Pháp luật Việt Nam ứng dụng Hybrid RAG** được xây dựng nhằm:
- Cho phép đặt câu hỏi trực tiếp hoặc mô tả tình huống thực tế gồm nhiều hành vi pháp lý.
- Truy xuất chính xác điều khoản còn hiệu lực bằng tìm kiếm kết hợp (từ khóa tiếng Việt và ngữ nghĩa) kèm xếp hạng lại độ liên quan.
- Tổng hợp câu trả lời có trích dẫn nguyên văn và liên kết kiểm chứng về nguồn chính thống (`vbpl.vn`, `vanban.chinhphu.vn`).
- Kiểm soát ảo giác bằng cơ chế từ chối trả lời khi kho dữ liệu chưa có căn cứ đủ tin cậy.
- Cung cấp màn hình đối chiếu trực quan giữa phương pháp cơ bản (Naive RAG) và phương pháp đề xuất (Hybrid RAG) phục vụ đánh giá và bảo vệ đề tài.

## 2. Vai trò tham gia (Actors)

| Actor | Loại | Vai trò nghiệp vụ |
| --- | --- | --- |
| **Người tra cứu** | Primary | Đặt câu hỏi pháp lý đơn lẻ hoặc tình huống đa hành vi, lọc theo hiệu lực, xem nguyên văn điều khoản trích dẫn, bật tra cứu trực tuyến bổ sung và xem đối chiếu Naive vs Hybrid. |
| **Quản trị viên** | Secondary | Nạp văn bản pháp luật mới vào kho, kiểm tra cách tách điều khoản, cập nhật trạng thái hiệu lực (`con_hieu_luc`, `sua_doi`, `het_hieu_luc`), xóa văn bản cũ và theo dõi kết quả đánh giá. |
| **Hệ thống Tra cứu Pháp luật** | Internal | Điều phối phân tích tình huống, tách ý, lọc hiệu lực, truy xuất lai, xếp hạng lại, kiểm tra ngưỡng tin cậy và tổng hợp câu trả lời kèm trích dẫn. |
| **Cổng thông tin Pháp luật chính thống** | System (ngoài) | Cung cấp đường dẫn kiểm chứng nguyên văn và dữ liệu tra cứu bổ sung trực tuyến (`vbpl.vn`, `vanban.chinhphu.vn`) khi kho nội bộ chưa kịp cập nhật. |

## 3. Yêu cầu chức năng (Functional Requirements)

| ID | Nhóm | Tên chức năng | Mô tả nghiệp vụ | Ưu tiên |
| --- | --- | --- | --- | --- |
| `FR-legal-rag-001` | Tra cứu | Hỏi đáp điều khoản trực tiếp | Tiếp nhận câu hỏi ngắn gọn (theo mã điều, số hiệu hoặc khái niệm pháp lý), truy xuất điều khoản phù hợp nhất và trả lời kèm trích dẫn. | P0 |
| `FR-legal-rag-002` | Tra cứu | Phân tích tình huống đa hành vi | Tự động nhận diện tình huống chứa nhiều hành vi hoặc mệnh đề, tách thành các truy vấn con đã chuẩn hóa thuật ngữ luật, truy xuất song song và tổng hợp câu trả lời theo từng hành vi. | P0 |
| `FR-legal-rag-003` | Tra cứu | Lọc trạng thái hiệu lực | Cho phép bật/tắt tùy chọn chỉ tra cứu các văn bản đang còn hiệu lực (mặc định bật) để tránh dẫn quy định đã bị thay thế. | P0 |
| `FR-legal-rag-004` | Tra cứu | Xem nguyên văn trích dẫn và nguồn gốc | Khi người dùng bấm vào nhãn `[Nguồn X]`, hiển thị nguyên văn đoạn điều khoản tương ứng, thông tin số hiệu, vị trí Điều/Khoản, trạng thái hiệu lực và liên kết mở nguồn chính thống. | P0 |
| `FR-legal-rag-005` | Đối chiếu | So sánh Naive RAG vs Hybrid RAG | Cho phép chạy cùng một câu hỏi trên cả hai phương pháp và hiển thị song song câu trả lời, danh sách điều khoản phủ được, điểm số thành phần (`BM25`, `Vector`, `RRF`, `Rerank`) và thời gian phản hồi. | P0 |
| `FR-legal-rag-006` | Tra cứu | Tra cứu bổ sung trực tuyến (CRAG) | Khi kho nội bộ không có căn cứ đạt ngưỡng tin cậy và người dùng bật tùy chọn trực tuyến, tìm kiếm bổ sung trên cổng pháp luật chính thống và gắn nhãn cảnh báo `[Nguồn tra cứu trực tuyến]`. | P1 |
| `FR-legal-rag-007` | Quản trị | Nạp văn bản pháp luật mới | Cho phép Quản trị viên tải lên file `.docx`, `.pdf` (văn bản gốc), `.txt`, `.md` kèm siêu dữ liệu pháp lý (số hiệu, tên, loại, lĩnh vực, ngày hiệu lực, trạng thái, đường dẫn nguồn) và tự động lập chỉ mục kép (`structure` và `fixed`). | P0 |
| `FR-legal-rag-008` | Quản trị | Xem trước phân đoạn điều khoản | Cho phép Quản trị viên kiểm tra danh sách các đoạn văn bản đã cắt theo cấu trúc pháp lý hoặc cố định, đánh dấu rõ các đoạn chứa bảng biểu để phát hiện sớm lỗi tiền xử lý. | P1 |
| `FR-legal-rag-009` | Quản trị | Cập nhật trạng thái hiệu lực | Cho phép chuyển đổi trạng thái văn bản (`con_hieu_luc`, `sua_doi`, `het_hieu_luc`), gắn số hiệu văn bản thay thế và đồng bộ ngay sang bộ lọc tìm kiếm. | P0 |
| `FR-legal-rag-010` | Quản trị và UX | Xóa văn bản và Quản lý lịch sử hội thoại | Cho phép xóa văn bản cùng toàn bộ phân đoạn liên quan khỏi kho; lưu và mở lại các phiên hỏi đáp của Người tra cứu. | P1 |

## 4. Quy tắc nghiệp vụ (Business Rules)

| ID | Quy tắc | Nội dung chi tiết |
| --- | --- | --- |
| `BR-legal-rag-001` | Mặc định lọc luật còn hiệu lực | Mọi lượt tra cứu mặc định chỉ xét các đoạn thuộc văn bản có trạng thái `con_hieu_luc`, trừ khi người dùng chủ động tắt bộ lọc để tra cứu lịch sử văn bản. |
| `BR-legal-rag-002` | Bắt buộc trích dẫn kiểm chứng | Mọi nhận định về mức phạt, quyền, nghĩa vụ hoặc số điểm trong câu trả lời phải gắn nhãn `[Nguồn X]` trỏ đúng tới đoạn điều khoản đã truy xuất; cấm bịa số Điều hoặc Khoản không có trong nguồn. |
| `BR-legal-rag-003` | Ngưỡng tin cậy chống ảo giác | Nếu điểm xếp hạng lại cao nhất của tập ứng viên thấp hơn ngưỡng cấu hình, hệ thống không được ép sinh câu trả lời từ kho nội bộ; phải từ chối rõ ràng hoặc chuyển nhánh CRAG nếu người dùng cho phép. |
| `BR-legal-rag-004` | Bảo toàn cấu trúc và bảng biểu | Việc cắt đoạn chính thức phải bám theo ranh giới `Chương - Mục - Điều - Khoản`, giữ nguyên bảng biểu phụ lục mức phạt và gắn tiêu đề ngữ cảnh cha vào đầu mỗi đoạn. |
| `BR-legal-rag-005` | Giới hạn nguồn CRAG | Nhánh tra cứu trực tuyến bổ sung chỉ được ưu tiên lấy thông tin từ cổng thông tin pháp luật chính thống (`vbpl.vn`, `vanban.chinhphu.vn`) và phải gắn nhãn phân biệt với dữ liệu nội bộ. |
| `BR-legal-rag-006` | Miễn trừ tư vấn pháp lý | Mọi câu trả lời phải hiển thị lưu ý hệ thống chỉ hỗ trợ tra cứu và đối chiếu căn cứ pháp lý sơ bộ, không thay thế tư vấn pháp lý chính thức của luật sư hoặc cơ quan có thẩm quyền. |
| `BR-legal-rag-007` | Thu thập dữ liệu hợp pháp | Không thu thập tự động trái phép (scraping) từ các website pháp luật thương mại có bản quyền biên tập; chỉ nạp văn bản công khai chính thống hoặc tài liệu được phép sử dụng. |

## 5. Ma trận lỗi và Thông báo mẫu (Error Matrix)

| Mã lỗi | Tình huống | Hành vi hệ thống | Thông báo mẫu cho người dùng |
| --- | --- | --- | --- |
| `E-legal-rag-001` | Câu hỏi rỗng, dưới 2 ký tự hoặc vượt quá 3.000 ký tự | Chặn gửi và giữ nguyên màn hình | “Vui lòng nhập câu hỏi hoặc tình huống hợp lệ (từ 2 đến 3.000 ký tự).” |
| `E-legal-rag-002` | Kho văn bản đang trống khi thực hiện tra cứu | Hướng dẫn người dùng chuyển sang trang Quản trị để nạp dữ liệu mẫu | “Kho văn bản hiện đang trống. Vui lòng nạp dữ liệu mẫu hoặc tải văn bản mới trong mục Quản trị Văn bản.” |
| `E-legal-rag-003` | File tải lên sai định dạng hoặc PDF quét ảnh không có chữ | Từ chối nạp, không tạo bản ghi rác trong kho | “Không thể trích xuất nội dung văn bản. Hệ thống chỉ hỗ trợ file .docx, .pdf (văn bản gốc), .txt, .md và chưa hỗ trợ OCR ảnh scan.” |
| `E-legal-rag-004` | Không tìm thấy điều khoản đạt ngưỡng tin cậy (CRAG tắt hoặc không thấy nguồn) | Đánh dấu lượt hỏi đáp là từ chối trả lời, không sinh nội dung suy diễn | “Hiện tại kho văn bản pháp luật nội bộ chưa có điều khoản đủ độ tin cậy để trả lời câu hỏi này. Bạn có thể nạp thêm văn bản hoặc bật tra cứu bổ sung trực tuyến.” |
| `E-legal-rag-005` | Dịch vụ AI hoặc tìm kiếm trực tuyến quá thời gian/lỗi kết nối | Ghi nhật ký lỗi và phản hồi an toàn hoặc chuyển chế độ dự phòng cục bộ | “Dịch vụ tổng hợp câu trả lời tạm thời gián đoạn. Vui lòng thử lại sau ít phút.” |
| `E-legal-rag-006` | Không tìm thấy mã văn bản khi xem chunks, đổi trạng thái hoặc xóa | Trả mã không tìm thấy và giữ nguyên danh sách hiện tại | “Không tìm thấy văn bản yêu cầu. Dữ liệu có thể đã bị xóa trước đó.” |

## 6. Thực thể dữ liệu nghiệp vụ

Chi tiết thuộc tính và quan hệ được mô hình hóa trong [[legal-rag-erd.md|ERD]]:
- `LEGAL_DOCUMENT`: Văn bản quy phạm pháp luật (số hiệu, tên, loại, lĩnh vực, ngày hiệu lực, trạng thái, văn bản thay thế, link nguồn).
- `LEGAL_CHUNK`: Đoạn văn bản đã phân tách (chiến lược cắt `structure` hoặc `fixed`, vị trí Chương/Điều/Khoản, cờ bảng biểu, nội dung).
- `CHAT_SESSION`: Phiên hội thoại tra cứu của người dùng.
- `CHAT_MESSAGE`: Từng lượt hỏi và trả lời trong phiên hội thoại (chế độ tìm kiếm, cờ từ chối, cờ CRAG, độ trễ).
- `CHAT_SUB_QUERY`: Từng truy vấn con nguyên tố được phân rã từ tình huống pháp lý phức tạp (đảm bảo chuẩn 1NF).
- `MESSAGE_CITATION`: Các trích dẫn gắn với từng câu trả lời và trỏ ngược về đoạn văn bản gốc.
- `EVAL_RUN`: Bản ghi kết quả thực nghiệm đối chứng (Recall@5, MRR, NDCG@5, Refusal Accuracy, thời gian phản hồi).

## 7. Yêu cầu phi chức năng (Non-Functional Requirements)

| ID | Nhóm | Yêu cầu |
| --- | --- | --- |
| `NFR-legal-rag-001` | Hiệu năng | Thời gian phản hồi truy vấn cục bộ dưới 1 giây; với cấu hình gọi dịch vụ AI trực tuyến, mục tiêu phản hồi lượt đầu nhanh và ổn định. |
| `NFR-legal-rag-002` | Độ tin cậy trích xuất | Đạt tỷ lệ từ chối đúng câu hỏi ngoài phạm vi tối thiểu 85% trên bộ kiểm thử hoàn chỉnh (60 đến 80 câu hỏi thật). |
| `NFR-legal-rag-003` | Minh bạch và Kiểm chứng | Mọi câu trả lời có căn cứ đều cho phép kiểm tra nguyên văn điều khoản và điểm truy xuất từng thành phần. |
| `NFR-legal-rag-004` | An toàn dữ liệu và cấu hình | Khóa dịch vụ ngoài chỉ lưu qua biến môi trường cục bộ, không đưa lên kho mã nguồn chung; các thao tác quản trị cần cơ chế bảo vệ ở bản hoàn thiện. |
| `NFR-legal-rag-005` | Khả năng mở rộng | Cho phép thay đổi nguồn lưu trữ vector và nhà cung cấp mô hình AI qua cấu hình mà không phải viết lại giao diện. |

## 8. Câu hỏi mở (Open Questions)

| ID | Câu hỏi | Tác động | Trạng thái |
| --- | --- | --- | --- |
| `OQ-1` | Chốt chính thức bộ văn bản toàn văn nào làm dữ liệu báo cáo chính (Giao thông đường bộ 2024 hay Bộ luật Lao động 2019)? | Bộ kiểm thử Golden Dataset và kịch bản demo | Mở |
| `OQ-2` | Trang Quản trị văn bản có cần tài khoản đăng nhập riêng hay chỉ dùng mã xác thực nội bộ khi bảo vệ? | Bảo mật API quản trị và giao diện `DocumentsView` | Mở |
| `OQ-3` | Ngưỡng tin cậy cuối cùng được chốt ở mức nào sau khi chạy thử nghiệm với Embedding/Reranker thật? | Tỷ lệ từ chối đúng (`Refusal Accuracy`) và độ phủ điều luật | Mở |
