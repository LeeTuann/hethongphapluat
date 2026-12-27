---
type: usecase-index
feature: legal-rag
status: draft
updated: 2026-12-25
links:
  - docs/legal-rag/srs/legal-rag-spec.md
---

# Tra cứu và Hỏi đáp Pháp luật Việt Nam (Hybrid RAG): Use Cases Index

## Use cases

| # | Slug | Level | Status | Actor primary | Covers FR | Screens | Errors (E-*) | OQ ref | Priority | Updated |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | tra-cuu-dieu-khoan | sea | draft | Người tra cứu | FR-legal-rag-001, FR-legal-rag-003 | ChatView | E-legal-rag-001, E-legal-rag-002, E-legal-rag-004, E-legal-rag-005 | OQ-1, OQ-3 | P0 | 2026-12-25 |
| 2 | phan-tich-tinh-huong | sea | draft | Người tra cứu | FR-legal-rag-002, FR-legal-rag-003 | ChatView | E-legal-rag-001, E-legal-rag-002, E-legal-rag-004, E-legal-rag-005 | OQ-1, OQ-3 | P0 | 2026-12-25 |
| 3 | xem-nguyen-van-trich-dan | sub | draft | Người tra cứu | FR-legal-rag-004 | ChatView (panel phải) | E-legal-rag-006 | - | P0 | 2026-12-25 |
| 4 | so-sanh-naive-hybrid | sea | draft | Người tra cứu | FR-legal-rag-005 | CompareView | E-legal-rag-001, E-legal-rag-002, E-legal-rag-005 | OQ-1 | P0 | 2026-12-25 |
| 5 | tra-cuu-bo-sung-crag | sub | draft | Hệ thống / Người tra cứu | FR-legal-rag-006 | ChatView | E-legal-rag-004, E-legal-rag-005 | OQ-3 | P1 | 2026-12-25 |
| 6 | nap-van-ban-moi | sea | draft | Quản trị viên | FR-legal-rag-007 | DocumentsView | E-legal-rag-003 | OQ-2 | P0 | 2026-12-25 |
| 7 | xem-truoc-phan-doan | sub | draft | Quản trị viên | FR-legal-rag-008 | DocumentsView | E-legal-rag-006 | OQ-2 | P1 | 2026-12-25 |
| 8 | cap-nhat-trang-thai-hieu-luc | sea | draft | Quản trị viên | FR-legal-rag-009 | DocumentsView | E-legal-rag-006 | OQ-2 | P0 | 2026-12-25 |
| 9 | xoa-van-ban | sea | draft | Quản trị viên | FR-legal-rag-010 | DocumentsView | E-legal-rag-006 | OQ-2 | P1 | 2026-12-25 |

## CRUD matrix

| UC \ Entity | LEGAL_DOCUMENT | LEGAL_CHUNK | CHAT_SESSION | CHAT_MESSAGE | CHAT_SUB_QUERY | MESSAGE_CITATION | EVAL_RUN |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| UC1: Tra cứu điều khoản trực tiếp | R | R | CR | C | C | C | |
| UC2: Phân tích tình huống đa hành vi | R | R | CR | C | C | C | |
| UC3: Xem nguyên văn trích dẫn và nguồn gốc | R | R | | R | | R | |
| UC4: So sánh Naive RAG vs Hybrid RAG | R | R | | | | | R |
| UC5: Tra cứu bổ sung trực tuyến (CRAG) | | | | C | | | |
| UC6: Nạp văn bản pháp luật mới | C | C | | | | | |
| UC7: Xem trước phân đoạn điều khoản | R | R | | | | | |
| UC8: Cập nhật trạng thái hiệu lực | U | | | | | | |
| UC9: Xóa văn bản khỏi kho | D | D | | | | | |

## Actors

| Actor | Loại | Mô tả | Nguồn |
| --- | --- | --- | --- |
| Người tra cứu | primary | Người dân, sinh viên hoặc nhân viên tra cứu điều luật, mô tả tình huống thực tế và đối chiếu kết quả. | `srs/legal-rag-spec.md` Mục 2 |
| Quản trị viên | secondary | Người quản lý kho văn bản pháp luật, kiểm tra phân đoạn, cập nhật hiệu lực và xóa văn bản cũ. | `srs/legal-rag-spec.md` Mục 2 |
| Cổng luật chính thống (`vbpl.vn` / `vanban.chinhphu.vn`) | system | Nguồn cung cấp liên kết kiểm chứng nguyên văn và dữ liệu bổ sung cho nhánh CRAG. | `srs/legal-rag-spec.md` Mục 2 |

## Diagram

<img src="legal-rag-usecase-diagram.svg" alt="Use case diagram: legal-rag">

*Nguồn thật ở `legal-rag-usecase-diagram.puml` (PlantUML native), render qua `render.sh` ra `.svg`. Sửa nội dung tại `.puml` rồi render lại, không sửa tay `.svg`.*

## Relationships

| Type | From | To | Rationale |
| --- | --- | --- | --- |
| extend | UC3: Xem nguyên văn trích dẫn và nguồn gốc | UC1: Tra cứu điều khoản trực tiếp | Người tra cứu có thể tùy chọn bấm vào nhãn trích dẫn để mở nguyên văn và đường dẫn nguồn; câu trả lời chính vẫn đủ nghĩa nếu không mở. |
| extend | UC3: Xem nguyên văn trích dẫn và nguồn gốc | UC2: Phân tích tình huống đa hành vi | Tương tự UC1, cho phép kiểm chứng nguyên văn từng điều khoản trong tình huống nhiều hành vi. |
| extend | UC5: Tra cứu bổ sung trực tuyến (CRAG) | UC1: Tra cứu điều khoản trực tiếp | Chỉ kích hoạt khi điểm tin cậy từ kho nội bộ thấp hơn ngưỡng và người dùng bật tùy chọn tra cứu trực tuyến. |
| extend | UC5: Tra cứu bổ sung trực tuyến (CRAG) | UC2: Phân tích tình huống đa hành vi | Chỉ kích hoạt khi tình huống chạm tới quy định chưa có trong kho nội bộ và người dùng bật tùy chọn tra cứu trực tuyến. |

## Nguồn dữ liệu

- Đặc tả nghiệp vụ và Error Matrix: [[../srs/legal-rag-spec.md|SRS spec]]
- Luồng xử lý: [[../srs/legal-rag-flows.md|Flows]]
- Mô hình dữ liệu: [[../srs/legal-rag-erd.md|ERD]]
- Vòng đời văn bản: [[../srs/legal-rag-states.md|States]]
