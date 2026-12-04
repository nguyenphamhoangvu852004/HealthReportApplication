# Workflow dữ liệu CSV

```mermaid
flowchart TD
    A[Người dùng chọn file .csv trên giao diện] --> B[Frontend kiểm tra phần mở rộng]
    B -->|Không phải CSV| E[Hiển thị lỗi chọn file]
    B -->|Hợp lệ| C[Gửi file tới FastAPI]
    C --> D[Backend kiểm tra tên file và nội dung]
    D -->|File rỗng hoặc sai định dạng| F[Trả lỗi HTTP và thông báo]
    D -->|Đọc được| G[Đọc CSV và kiểm tra header]
    G -->|Thiếu cột hoặc CSV không hợp lệ| F
    G -->|Hợp lệ| H[Chuyển từng dòng thành LabSampleEntity]
    H --> I{Đủ 9 chỉ số cần cho tính tuổi sinh học?}
    I -->|Không| J[Thiếu dữ liệu: liệt kê chỉ số thiếu]
    I -->|Có| K[Kiểm tra đơn vị và quy đổi về đơn vị chuẩn]
    K -->|Đơn vị không được hỗ trợ| L[Cần kiểm tra lại: nêu đơn vị]
    K -->|Đơn vị hợp lệ| M[Kiểm tra miền hợp lý của 9 chỉ số]
    M -->|Có chỉ số ngoài miền| N[Cần kiểm tra lại: nêu chỉ số và lý do]
    M -->|Tất cả hợp lệ| O[Tính tuổi sinh học]
    O --> P[Sẵn sàng]
    J --> Q[Thu thập kết quả và lỗi theo từng hồ sơ]
    L --> Q
    N --> Q
    P --> Q
    Q --> R[Backend trả JSON: danh sách, trạng thái, lý do, tuổi sinh học nếu đủ điều kiện]
    R --> S[Frontend hiển thị bảng hồ sơ và cho mở báo cáo]
    S --> T[In / lưu báo cáo PDF]
```

## Quy tắc phân loại

1. **Thiếu dữ liệu**: thiếu ít nhất một trong chín chỉ số. Trả về danh sách chỉ số thiếu và không tính tuổi sinh học.
2. **Cần kiểm tra lại**: đủ chỉ số nhưng có đơn vị không hỗ trợ hoặc giá trị sau quy đổi nằm ngoài miền hợp lý. Nêu từng nguyên nhân và không tính tuổi sinh học.
3. **Sẵn sàng**: đủ cả chín chỉ số, đơn vị được chấp nhận, mọi giá trị sau quy đổi nằm trong miền hợp lý. Khi đó mới tính tuổi sinh học.

Nếu vừa thiếu dữ liệu vừa có đơn vị hoặc giá trị bất thường, ghi nhận tất cả vấn đề trong `issues`. Trạng thái ưu tiên hiển thị là **Cần kiểm tra lại** khi đã xác định được lỗi cần rà soát; nếu chỉ thiếu thì là **Thiếu dữ liệu**. Không tự sửa dữ liệu gốc.
