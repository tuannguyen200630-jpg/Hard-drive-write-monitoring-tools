# Tiến độ

- [x] Lấy nhánh main hiện có và giữ nguyên requirements.txt.
- [x] Kiến trúc provider độc lập OS, mock chỉ dùng kiểm thử.
- [x] Win32 ctypes, descriptor, PowerShell metadata và WMI fallback.
- [x] Delta integer, reset/disconnect baseline, xử lý khoảng sleep.
- [x] SQLite theo serial/ngày, tích lũy số lớn bằng TEXT integer.
- [x] GUI dark mode, worker I/O riêng, system tray, single-instance mutex.
- [x] Script PyInstaller và tài liệu giới hạn đo đạc.
- [x] Unit test trên Linux.
- [ ] Kiểm chứng ABI/API, GUI/tray và độ chính xác trên Windows thật.
- [ ] Build và smoke-test exe Windows 10/11 trên máy sạch.

## Dashboard UI/UX — 2026-11-29

- [x] Người dùng xác nhận lõi phần cứng hoạt động chính xác trên Windows; lượt này giữ nguyên `src/core/`, `src/storage/` và requirements.txt.
- [x] Cửa sổ 1060x720, resize (tối thiểu 1000x560 để giữ lưới hai cột dễ đọc), nền #0F172A, header và toolbar.
- [x] Thẻ ổ đĩa hai cột, model/serial và badges, ba cột thông số căn trái, màu đọc/ghi và thanh tải tham chiếu 1 GB/s. Thanh tải không đại diện phần trăm công suất thực của ổ.
- [x] Widget thẻ được tái sử dụng khi cập nhật, chỉ tạo/xóa khi danh sách ổ thay đổi.
- [x] Chu kỳ 0.5/1.0/2.0 giây; đây là nhịp mục tiêu, thời gian truy vấn phần cứng có thể dài hơn. Không chạy nhiều truy vấn chồng nhau.
- [x] Reset phiên tách khỏi SQLite, chặn frame cũ sau reset. Reset được worker xác nhận tại mẫu kế tiếp; delta của khoảng cắt qua reset vẫn lưu vào lịch sử nhưng không cộng phiên mới.
- [x] Xuất CSV toàn bộ lịch sử với UTF-8 BOM, ngày, serial và byte nguyên chính xác; có hộp thoại lưu, xác nhận kết quả và báo lỗi.
- [x] Nút thu xuống tray, menu tiếng Việt, nút thoát và đóng worker an toàn. Nếu tray không khả dụng, không ẩn mất cửa sổ.
- [x] main.py truyền trạng thái quyền Admin thực tế cho giao diện.
- [x] Không giả lập SMART: provider hiện chưa cung cấp dữ liệu này. Admin hiển thị “SMART chưa khả dụng” / “Chưa có dữ liệu SMART”; User hiển thị “Cần quyền Admin”. Không lấy tổng SQLite làm số liệu từ xuất xưởng. Loại ổ giữ theo dữ liệu provider, không suy đoán mọi SSD đều là SATA.
- [x] `python -m pytest -q`: 6 passed (gồm reset phiên không thay đổi lịch sử và CSV nhiều ngày/ổ, số lớn, tiếng Việt).
- [x] `python -m compileall src` và `git diff --check`: đạt.
- [ ] Kiểm tra hiển thị, DPI/resize, thao tác toolbar và tray trực tiếp trên Windows; môi trường hiện tại Linux không có display để xác nhận bằng mắt.
- Safe-Stop: không phát sinh vòng retry lỗi; không thay đổi logic đo đạc để phục vụ UI.
