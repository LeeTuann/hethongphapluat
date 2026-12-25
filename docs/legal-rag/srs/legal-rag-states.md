---
type: srs-states
feature: legal-rag
updated: 2026-12-25
---

# legal-rag — State Diagrams

> Vòng đời trạng thái của thực thể **LEGAL_DOCUMENT** trong hệ thống Tra cứu & Hỏi đáp Pháp luật Việt Nam.

## State: LegalDocument

**Related entity**: `LEGAL_DOCUMENT`  
**Related UC**: UC6 (`nap-van-ban-moi`), UC8 (`cap-nhat-trang-thai-hieu-luc`), UC9 (`xoa-van-ban`)  
**Related BR**: `BR-legal-rag-001`, `BR-legal-rag-004`

```mermaid
stateDiagram-v2
    [*] --> DangNap : Quan tri vien tai file len

    DangNap --> LoiXuLy : Sai dinh dang hoac PDF scan khong co chu
    DangNap --> ConHieuLuc : Trich xuat, cat doan & lap chi muc thanh cong
    DangNap --> HetHieuLuc : Nap van ban cu de kiem chung bo loc hieu luc

    LoiXuLy --> DangNap : Quan tri vien tai lai file hop le
    LoiXuLy --> [*] : Huy bo file loi

    ConHieuLuc --> DaSuaDoi : Co van ban sua doi, bo sung mot phan
    ConHieuLuc --> HetHieuLuc : Ban hanh van ban moi thay the toan bo
    DaSuaDoi --> ConHieuLuc : Cap nhat ban hop nhat moi
    DaSuaDoi --> HetHieuLuc : Van ban bi bai bo hoac thay the

    HetHieuLuc --> ConHieuLuc : Khoi phuc neu danh dau nham
    ConHieuLuc --> DaXoa : Quan tri vien xoa van ban
    DaSuaDoi --> DaXoa : Quan tri vien xoa van ban
    HetHieuLuc --> DaXoa : Quan tri vien xoa van ban

    DaXoa --> [*]

    note right of ConHieuLuc
        Trang thai mac dinh duoc dua vao
        ket qua truy xuat Hybrid RAG.
    end note

    note right of HetHieuLuc
        Tu dong bi loai khoi tim kiem
        khi bat bo loc con_hieu_luc.
    end note
```

### Invalid transitions

| From | To | Why not |
| --- | --- | --- |
| `LoiXuLy` | `ConHieuLuc` | Văn bản chưa trích xuất và lập chỉ mục sạch thì không được phép đưa vào kết quả tra cứu. |
| `LoiXuLy` | `HetHieuLuc` | Văn bản lỗi chưa tồn tại hợp lệ trong kho nên không quản lý hiệu lực pháp lý. |
| `DaXoa` | `ConHieuLuc` | Dữ liệu chunks và vector đã bị xóa khỏi SQLite/Qdrant; muốn dùng lại phải nạp lại từ đầu (`DangNap`). |
| `DaXoa` | `DaSuaDoi` | Bản ghi không còn tồn tại trong hệ thống, không thể sửa đổi trạng thái. |
| `DangNap` | `DaSuaDoi` | Chỉ văn bản đã có mặt hợp lệ trong kho mới phát sinh trạng thái sửa đổi/bổ sung. |
