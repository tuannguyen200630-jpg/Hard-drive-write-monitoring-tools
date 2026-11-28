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

## Ultra low-write / background runtime — 2026-11-29

- [x] Kiểm tra nguyên nhân trong code: sample() cũ quét metadata và mở/đóng PhysicalDrive mỗi tick. Tách refresh() chỉ gọi lúc khởi động hoặc nút Làm mới.
- [x] sample() mới chỉ IOCTL_DISK_PERFORMANCE trên handle cache, desired access=0. Giữ ownership handle đến khi worker thoát; handle lỗi được cách ly cho đến Làm mới. Không gọi WMI/PowerShell/subprocess/pywin32 trong sample().
- [x] Kiểm tra monitor.py: thuần tính toán delta trên RAM, không có OS I/O. Epoch thay đổi khi refresh bảo vệ baseline.
- [x] NVMe Health qua ctypes IOCTL_STORAGE_QUERY_PROPERTY tách khỏi sample, lúc startup và tối đa mỗi 900 giây; kiểm tra descriptor/offset, đọc Data Units 128-bit. Không thêm SMART polling WMI. SATA/USB/driver không hỗ trợ vẫn hiển thị không khả dụng.
- [x] Database.add/total chỉ RAM, cache lịch sử nạp một lần; flush mỗi 300 giây, bỏ qua delta zero, một transaction cho tất cả serial/ngày. Giữ pending nếu commit lỗi; không tự lặp ghi lỗi mỗi tick.
- [x] SQLite MEMORY journal / NORMAL synchronous / MEMORY temp_store. Không WAL hoặc disk journal trong hoạt động mới; giữ nguyên requirements.txt.
- [x] Flush khi reset phiên, trước CSV, Thoát hẳn, WM_QUERYENDSESSION, WM_ENDSESSION thực sự kết thúc, và atexit. Khóa đồng bộ ngăn nhận mẫu sau final flush. Lỗi lưu được báo, không im lặng bỏ dữ liệu RAM.
- [x] Runtime tách Tk; hidden mode không render/cập nhật widget và không tích hàng đợi snapshot. Mở lại dashboard hiển thị snapshot mới nhất ngay.
- [x] X chỉ ẩn, menu Exit — Thoát hẳn / nút Thoát hẳn mới đóng. Nếu tray không có, giữ cửa sổ để tránh mất quyền điều khiển.
- [x] --minimized không mở cửa sổ lúc startup; switch HKCU Run với đường dẫn tuyệt đối, quote khoảng trắng và pythonw khi chạy nguồn. Bỏ --uac-admin khỏi build để autostart chế độ User khả dụng; vẫn có thể Run as administrator thủ công.
- [x] Giữ dashboard hai cột và màu Đọc/Ghi; thêm Làm mới và switch startup, hiển thị SMART NVMe thật khi có.
- [x] 18 pytest passed: ABI Windows 88 byte, hot path 100 samples không inventory/open/close, lỗi handle không retry, throttle SMART và descriptor không hợp lệ, SQL-free ticks, flush 300 giây/zero skip, rollback giữ pending, reset/export/exit/atexit, snapshot bounded, Registry scoped và shutdown/cancel callbacks.
- [x] python -m compileall src và git diff --check đạt.
- [ ] Kiểm chứng thực tế Windows 10/11: mức ghi Event Log trước/sau (ít nhất 10 phút), shutdown/logoff thật, tray/--minimized, autostart, driver NVMe/SATA và build exe. Linux tests dùng API giả có kiểm soát, chưa thay thế kiểm tra phần cứng thật.
- Đánh đổi đã ghi README: mất điện/kill cưỡng bức có thể mất RAM chưa flush; MEMORY journal có nguy cơ hỏng DB khi crash giữa commit. Không cam kết vật lý 0 B/s hoặc vô hiệu hóa Windows Event Log.
- Safe-Stop: không retry thao tác lỗi quá 3 lần; không có lỗi test hoặc vòng retry trong lượt này. Không còn bước triển khai bị chặn; phần đo lường Windows cần thực hiện trên máy thật.
