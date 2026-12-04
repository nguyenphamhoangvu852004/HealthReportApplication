# Health Report

## 1. Cài đặt bằng CLI

Cần có Git, Python 3 và Bash. Trên Linux dùng Bash; trên Windows mở **Git Bash** rồi chạy:

```bash
curl -fsSL https://raw.githubusercontent.com/nguyenphamhoangvu852004/HealthReportApplication/main/run.sh | bash
```

Lệnh clone repo, cài dependency, bật backend/frontend và mở giao diện. Giữ terminal chạy; nhấn `Ctrl+C` để dừng.

## 2. Cài đặt bằng Docker Compose

Cần Docker Engine và Docker Compose:

```bash
docker compose up --build -d
```

Mở <http://127.0.0.1:5500>. Dừng ứng dụng bằng `docker compose down`.

## 3. Sử dụng phần mềm

1. Chọn **Nhập CSV**, chọn file `.csv` và tải lên.
2. Trong danh sách, chọn **Xem báo cáo** ở hồ sơ **Sẵn sàng** để xem trước PDF.
3. Chọn **Tải PDF** để lưu báo cáo về máy.
