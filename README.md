# Health Report

## Cài đặt — chọn một trong hai cách

Dùng **một** trong hai lựa chọn dưới đây; không cần chạy cả hai.

### Cách A (Recommended): CLI (Bash trên Linux hoặc Git Bash trên Windows)

Cần có Git và Python 3. Mở Bash hoặc Git Bash rồi chạy:

```bash
curl -fsSL https://raw.githubusercontent.com/nguyenphamhoangvu852004/HealthReportApplication/main/run.sh | bash
```

Lệnh clone repo, cài dependency, bật backend/frontend và mở giao diện. Giữ terminal chạy; nhấn `Ctrl+C` để dừng.

### Cách B: Docker Compose

Cần Git, Docker Engine và Docker Compose. Clone repo rồi chạy Compose bên trong thư mục dự án:

```bash
cd ~ && git clone https://github.com/nguyenphamhoangvu852004/HealthReportApplication.git
cd HealthReportApplication
docker compose up --build -d
```

Mở <http://127.0.0.1:5500>. Dừng ứng dụng bằng `docker compose down`.

## Sử dụng phần mềm

1. Chọn **Nhập CSV**, chọn file `.csv` và tải lên.
2. Trong danh sách, chọn **Xem báo cáo** ở hồ sơ **Sẵn sàng** để xem trước PDF.
3. Chọn **Tải PDF** để lưu báo cáo về máy.

Chạy test từ thư mục dự án: `backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt && backend/.venv/bin/python -m pytest`. Trên Windows Git Bash, thay `bin/python` bằng `Scripts/python.exe`.
