---
type: srs-flows
feature: legal-rag
updated: 2026-12-25
---

# Tra cứu Pháp luật Việt Nam — Flows

## Flow: Quy trình tra cứu và phân tích tình huống pháp lý (Swimlane)
**Trigger**: Người tra cứu nhập câu hỏi hoặc tình huống thực tế và gửi yêu cầu.  
**Related UC**: UC1 (`tra-cuu-dieu-khoan`), UC2 (`phan-tich-tinh-huong`), UC3 (`xem-nguyen-van-trich-dan`), UC5 (`tra-cuu-bo-sung-crag`).  
**Related FR**: `FR-legal-rag-001`, `FR-legal-rag-002`, `FR-legal-rag-003`, `FR-legal-rag-004`, `FR-legal-rag-006`.  
**Related E**: `E-legal-rag-001`, `E-legal-rag-002`, `E-legal-rag-004`, `E-legal-rag-005`.

![Quy trình tra cứu và phân tích tình huống pháp lý](./legal-rag-tra-cuu-tinh-huong-swimlane.svg)

## Flow: Tra cứu và phân tích tình huống pháp lý (Sequence)
**Trigger**: Người dùng nhấn nút **Tra cứu Hybrid RAG** trên giao diện `ChatView`.  
**Related UC**: UC1, UC2, UC3, UC5.  
**Related FR**: `FR-legal-rag-001`, `FR-legal-rag-002`, `FR-legal-rag-003`, `FR-legal-rag-004`, `FR-legal-rag-006`.  
**Related E**: `E-legal-rag-001`, `E-legal-rag-002`, `E-legal-rag-004`, `E-legal-rag-005`.

```mermaid
sequenceDiagram
    actor User as Nguoi tra cuu
    participant FE as Giao dien Web
    participant BE as Backend Pipeline
    participant Retriever as Hybrid Retriever + Reranker
    participant LLM as Dich vu LLM
    participant Portal as Cong luat chinh thong

    User->>FE: Nhap cau hoi hoac tinh huong, chon loc hieu luc & CRAG
    FE->>BE: Gui yeu cau tra cuu (POST /api/chat)
    BE->>BE: Kiem tra hop le & phan loai cau hoi (Query Router)

    opt Tinh huong phuc tap nhieu hanh vi
        BE->>LLM: Tach tinh huong thanh truy van con chuan thuat ngu luat
        LLM-->>BE: Danh sach truy van con
    end

    BE->>Retriever: Truy xuat song song BM25 + Vector (loc con_hieu_luc) & gop RRF
    Retriever->>Retriever: Xep hang lai ung vien va loai trung lap
    Retriever-->>BE: Top dieu khoan kem diem rerank_score

    alt Diem rerank dat nguong tin cay
        BE->>LLM: Tong hop cau tra loi kem ngu canh & ep trich dan [Nguon X]
        LLM-->>BE: Cau tra loi co cau truc va trich dan
        BE-->>FE: Tra ket qua, truy van con, citations & do tre
        FE-->>User: Hien thi cau tra loi + chip trich dan tuong tac
        opt Nguoi dung bam xem nguyen van
            User->>FE: Chon chip [Nguon X]
            FE-->>User: Mo nguyen van dieu khoan + link vbpl.vn
        end
    else Diem thap va nguoi dung bat CRAG
        BE->>Portal: Tra cuu bo sung uu tien vbpl.vn / vanban.chinhphu.vn
        Portal-->>BE: Ket qua tham chieu truc tuyen
        BE-->>FE: Tra loi kem nhan [Nguon tra cuu truc tuyen]
        FE-->>User: Hien thi canh bao va lien ket kiem chung
    else Diem thap va khong bat CRAG (hoac khong thay nguon)
        BE-->>FE: Tu choi tra loi (E-legal-rag-004)
        FE-->>User: Thong bao kho chua du can cu, de xuat nap them van ban
    end
```

## Flow: Nạp văn bản mới và cập nhật trạng thái hiệu lực (Sequence)
**Trigger**: Quản trị viên tải lên văn bản pháp luật mới hoặc đổi trạng thái hiệu lực trên `DocumentsView`.  
**Related UC**: UC6 (`nap-van-ban-moi`), UC7 (`xem-truoc-phan-doan`), UC8 (`cap-nhat-trang-thai-hieu-luc`).  
**Related FR**: `FR-legal-rag-007`, `FR-legal-rag-008`, `FR-legal-rag-009`.  
**Related E**: `E-legal-rag-003`, `E-legal-rag-006`.

```mermaid
sequenceDiagram
    actor Admin as Quan tri vien
    participant FE as Giao dien Quan tri
    participant BE as Backend API
    participant Parser as Parser & Chunker
    participant Store as SQLite & Qdrant

    Admin->>FE: Chon file van ban & nhap metadata (so hieu, hieu luc, source_url)
    FE->>BE: Gui file va metadata (POST /api/documents/upload)
    BE->>Parser: Kiem tra dinh dang & trich xuat van ban (giu bang Markdown)

    alt Trich xuat thanh cong
        Parser-->>BE: Noi dung sach co cau truc
        BE->>Parser: Cat song song structure chunks va fixed chunks
        Parser-->>BE: 2 tap chunks kem metadata cha
        BE->>Store: Luu metadata, chunks va cap nhat chi muc BM25 + Vector
        Store-->>BE: Xac nhan da luu va lap chi muc
        BE-->>FE: Tra thong tin van ban va so luong chunks
        FE-->>Admin: Thong bao thanh cong, cho phep xem truoc chunks
    else File sai dinh dang hoac PDF scan khong co chu
        Parser-->>BE: Loi khong trich xuat duoc van ban (E-legal-rag-003)
        BE-->>FE: Bao loi va khong tao ban ghi rac
        FE-->>Admin: Hien thi huong dan dung DOCX/PDF van ban goc
    end

    opt Cap nhat trang thai hieu luc (thay the van ban cu)
        Admin->>FE: Doi trang thai sang het_hieu_luc & nhap van ban thay the
        FE->>BE: Gui cap nhat trang thai (PATCH /api/documents/{id}/status)
        BE->>Store: Dong bo trang thai trong SQLite va payload Qdrant
        Store-->>BE: Cap nhat thanh cong
        BE-->>FE: Tra thong tin van ban moi
        FE-->>Admin: Hien thi nhan Het hieu luc
    end
```
