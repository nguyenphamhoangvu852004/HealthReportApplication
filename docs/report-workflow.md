# Workflow viết, xem trước và tải báo cáo PDF

## Luồng chính

```mermaid
flowchart TD
    A[Người dùng chọn hồ sơ trong danh sách] --> B{Trạng thái hồ sơ}
    B -->|Sẵn sàng| C[Yêu cầu xem trước báo cáo]
    B -->|Thiếu dữ liệu| X[Thông báo: chưa thể lập báo cáo, liệt kê chỉ số thiếu]
    B -->|Cần kiểm tra lại| Y[Thông báo: cần rà soát hồ sơ, liệt kê lý do]
    C --> D[Backend nạp hồ sơ và kết quả đã chuẩn hóa]
    D --> E[Kiểm tra trạng thái vẫn là Sẵn sàng]
    E -->|Không còn hợp lệ| Z[Trả lỗi và yêu cầu làm mới danh sách]
    E -->|Hợp lệ| F[Tạo nội dung báo cáo theo mẫu mục 4.5]
    F --> G[Render PDF khổ A4, 1 trang, chữ phần thân từ 12 pt]
    G --> H[Trả PDF dạng inline]
    H --> I[Frontend mở màn hình xem trước PDF]
    I --> J{Người dùng chọn thao tác}
    J -->|Quay lại| K[Đóng xem trước, về danh sách]
    J -->|Tải xuống| L[Yêu cầu tải PDF]
    L --> M[Backend xác nhận hồ sơ và tạo PDF]
    M --> N[Trả PDF với tên file an toàn và disposition attachment]
    N --> O[Trình duyệt tải báo cáo xuống]
```

## Quy tắc cho phép lập báo cáo

- Chỉ hồ sơ ở trạng thái **Sẵn sàng** mới được mở xem trước hoặc tải báo cáo.
- Backend phải kiểm tra trạng thái tại cả hai thao tác; không dựa vào việc frontend đã ẩn nút.
- Hồ sơ thiếu dữ liệu hiển thị tên các chỉ số còn thiếu. Hồ sơ cần kiểm tra lại hiển thị đầy đủ lý do. Không tạo PDF khách hàng cho hai trạng thái này.
- Báo cáo lấy dữ liệu từ hồ sơ đã xử lý và giá trị đã quy đổi về đơn vị chuẩn; không tự sửa hay suy đoán giá trị gốc.

## Nội dung và cách viết theo mục 4.5

1. **Tiêu đề:** “Báo cáo kết quả xét nghiệm máu”.
2. **Thông tin khách hàng:** xưng hô “Anh/Chị”; có thể in họ tên của chính khách hàng trên báo cáo. Hiển thị ngày lấy mẫu và mã hồ sơ khi cần.
3. **Tóm tắt:** nêu tuổi sinh học ước tính từ xét nghiệm máu bằng câu ngắn, dễ hiểu. Không ghi tên công thức hay thang đo, ví dụ “PhenoAge”.
4. **Kết quả xét nghiệm:** trình bày 9 chỉ số đã dùng, đơn vị chuẩn và một câu giải thích ngắn cho mỗi chỉ số. Dùng nhãn phổ thông, cỡ chữ phần thân ít nhất 12 pt.
5. **Điều nên trao đổi với bác sĩ:** chỉ đưa các gợi ý được suy ra từ cờ theo mục 4.4; nếu không có cờ thì ghi rõ chưa có mục cần trao đổi được phát hiện theo các ngưỡng của bài tập.
6. **Lưu ý:** ghi “Báo cáo này chỉ mang tính tham khảo, không thay thế tư vấn hoặc chẩn đoán của bác sĩ.”

Không dùng các cụm “trẻ hóa”, “đảo ngược tuổi”, “chống lão hóa”, “anti-aging”; không chẩn đoán bệnh; không hứa hẹn quá mức hoặc dùng câu chữ gây hoang mang. Không so sánh tuổi sinh học với tuổi thật theo cách khẳng định lợi ích hay kết luận y khoa.

## Hành vi giao diện

- Mỗi dòng **Sẵn sàng** có nút **Xem báo cáo**.
- Màn hình xem trước mở PDF inline, kèm **Tải PDF** và **Quay lại danh sách**.
- Tên tệp tải xuống dùng mã khách và ngày lấy mẫu, không dùng họ tên hoặc số điện thoại, ví dụ `BGT-001_2026-11-20.pdf`.
- Khi backend từ chối tạo báo cáo, hiển thị lý do rõ ràng và giữ người dùng ở danh sách.

## Điều kiện nghiệm thu

- PDF đúng một trang A4, không tràn/cắt nội dung; phần thân từ 12 pt.
- Dữ liệu, tuổi sinh học và đơn vị trong PDF khớp hồ sơ đã xử lý.
- Chỉ hồ sơ **Sẵn sàng** tạo được PDF; cả preview và download đều kiểm tra trạng thái ở backend.
- Cách xưng hô, từ ngữ, lưu ý và các cụm bị cấm tuân thủ mục 4.5.
- Preview hiển thị ngay trong trình duyệt; nút tải xuống lưu file PDF với tên an toàn.
