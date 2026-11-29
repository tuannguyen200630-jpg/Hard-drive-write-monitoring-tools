# Tiến độ

- [x] Lấy nhánh main hiện có và giữ nguyên requirements.txt.
- [x] Kiến trúc provider độc lập OS, mock chỉ dùng kiểm thử.
- [x] Win32 ctypes, descriptor, PowerShell metadata và WMI fallback.
- [x] Delta integer, reset/disconnect baseline, xử lý khoảng sleep.
- [x] SQLite theo serial/ngày, tích lũy số lớn bằng TEXT integer.
- [x] GUI dark mode, worker I/O riêng, system tray, single-instance mutex.
- [x] Script PyInstaller và tài liệu giới hạn đo đạc.
- [x] Unit test trên Linux.
- [x] Kiểm chứng ABI/API và GUI/tray trên Windows 10 thật. Đọc được bộ đếm Win32 và SMART qua driver trên máy hiện tại.
- [ ] Smoke-test exe trên bản cài Windows sạch, gồm Windows 11.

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
- [x] Kiểm tra giao diện Tk ở 96 DPI và resize 1200×780 trên Windows 10. Đổi theme, ngôn ngữ, mở lịch sử và thu/khôi phục từ tray.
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
- [x] Xác nhận driver NVMe/SATA thật và build exe trên Windows 10. Kiểm tra hook cho logoff bằng thông điệp gửi vào cửa sổ kiểm thử.
- [ ] Kiểm chứng autostart qua đăng nhập thật và hành vi khi hệ thống shutdown/logoff thật. Lượt này giữ nguyên phiên Windows đang dùng.
- Đánh đổi đã ghi README: mất điện/kill cưỡng bức có thể mất RAM chưa flush; MEMORY journal có nguy cơ hỏng DB khi crash giữa commit. Không cam kết vật lý 0 B/s hoặc vô hiệu hóa Windows Event Log.
- Safe-Stop: không retry thao tác lỗi quá 3 lần; không có lỗi test hoặc vòng retry trong lượt này. Không còn bước triển khai bị chặn; phần đo lường Windows cần thực hiện trên máy thật.

## RAM-Only, thời gian đo và lịch sử ngày — 2026-11-29

Mốc này thay thế cơ chế flush mỗi 5 phút ở phiên bản trước.

- [x] Xóa hoàn toàn timer/flush_if_due/FLUSH_SECONDS. Vòng đo chỉ cập nhật RAM; lỗi worker cũng không tự lưu ngoài các sự kiện cho phép.
- [x] Không tạo database hoặc thư mục dữ liệu lúc startup. Database cũ đọc immutable/read-only rồi đóng kết nối; chỉ mở writable ở flush. Nếu có WAL/journal cần phục hồi, báo rõ thay vì tự recovery ghi khi khởi động.
- [x] WM_POWERBROADCAST/PBT_APMSUSPEND lưu đồng bộ và ngừng lấy mẫu. Resume automatic/manual xóa baseline; generation token loại mẫu đang chạy dở qua sleep, không tính thời gian ngủ hoặc delta nhảy sau wake.
- [x] Giữ flush theo shutdown/restart/logoff, atexit, Thoát hẳn, Reset phiên và Xuất CSV. Lỗi lưu giữ pending RAM và báo lỗi.
- [x] Status: “Chế độ RAM-Only • Chỉ lưu khi Ngủ / Tắt máy”. README nêu đầy đủ các thao tác thủ công cũng lưu.
- [x] Đồng hồ Header và từng thẻ cộng thời gian giữa các mẫu hợp lệ, gồm khoảng không phát sinh byte. Reset phiên đặt cả thời gian và byte về 0; không sửa lịch sử. Header không nhân thời gian theo số ổ.
- [x] Thêm tracked_seconds và model theo ngày/serial; migrate schema cũ chỉ tại flush được phép. Giữ byte cũ; thời gian cũ không biết được giữ 0, không suy đoán. Thời gian cắt qua nửa đêm được chia theo ngày.
- [x] Thẻ hiển thị Hôm nay (đã đo giờ/phút), Tổng cộng (ngày/giờ đo thực) và tổng byte từ lịch sử + RAM, tách khỏi số liệu SMART.
- [x] Nút Lịch sử ngày mở bảng read-only RAM với ngày, thời gian đo, model, serial, đọc/ghi; CSV thêm TrackedSeconds và Model.
- [x] Nút Mở thư mục dữ liệu chọn đúng history.sqlite3 trong Explorer; nếu chưa tạo file, mở thư mục cha và thông báo, không ép flush. Giữ đường dẫn cũ để bảo toàn lịch sử.
- [x] Khởi chạy nguồn autostart thêm -B, main tắt ghi bytecode cho các import sau entry; README hướng dẫn python -B khi chạy module.
- [x] 29 pytest passed: hơn 2 giờ mô phỏng không timer flush; không SQL/file creation trong vòng RAM; migrate trì hoãn và bảo toàn byte; sleep/resume và mẫu đang dở; chuyển ngày; header nhiều ổ; reset/export/exit/atexit; worker lỗi không flush; hook power/session; Explorer không tạo file.
- [x] python -m compileall src, git diff --check đạt; requirements.txt giữ nguyên.
- [x] Kiểm tra bảng, thẻ ổ và luồng suspend/resume/logoff qua thông điệp Win32 mô phỏng, gửi riêng tới cửa sổ kiểm thử.
- [ ] Kiểm chứng Sleep/Hibernate, shutdown/logoff thật và đo I/O vật lý bằng Process Monitor.
- Giới hạn cập nhật: khi mất điện/kill có thể mất toàn bộ dữ liệu từ lần lưu theo sự kiện gần nhất, không còn giới hạn 5 phút. MEMORY journal vẫn có rủi ro crash giữa commit; OS paging, filesystem metadata và giải nén PyInstaller nằm ngoài cam kết không ghi SQLite của vòng đo.
- Safe-Stop: không có retry lỗi lặp lại hoặc kiểm thử thất bại trong lượt này.

## Bốn giao diện và dashboard gọn hơn

- Bổ sung Hồng cam tối (mặc định), Xám hiện đại, Trắng tinh gọn và Xanh đêm. Menu đổi màu ngay trên dashboard và bảng lịch sử đang mở. Thao tác chọn giao diện lưu vào preferences.sqlite3 bên cạnh database lịch sử.
- Header có hai hàng điều khiển căn phải. Mỗi thẻ có ba khung bo góc, tốc độ dùng Consolas, biểu đồ hai đường giữ 30 mẫu gần nhất và tỷ lệ đọc/ghi phiên. Khung tích lũy chiếm cả chiều rộng để mỗi kỳ nằm trên một dòng.
- Lịch sử có năm cột và nền xen kẽ theo ngày. Đồng hồ phiên chung nằm trên Header.
- 29 kiểm thử pytest đạt và compileall src thành công. Kiểm thử Tk trên Linux với cửa sổ 1920×1010, bốn ổ giả lập và bảng lịch sử đang mở đã kiểm tra cả bốn palette, hai đường biểu đồ, lựa chọn lưu trong SQLite, độ rộng các dòng và mép dưới của thẻ thứ tư. Kích thước thẻ đo được là 917×248 pixel. DPI và font Windows cần xác nhận trên máy thật.

## Theo dõi tiến trình

- Bộ lấy mẫu Win32 giữ delta GetProcessIoCounters trong RAM theo PID và thời điểm tạo. Giữ tổng của tiến trình đã kết thúc, ngừng tính tốc độ của nó.
- Admin mở Kernel DiskIo qua binding ctypes pywintrace ở chế độ real-time, không đặt đường dẫn ETL. Khi logger đang thuộc công cụ khác, hiển thị lý do và tiếp tục nguồn Cached. Khi thoát, đóng phiên do app mở.
- Đối chiếu DiskNumber/ByteOffset với extent phân vùng. Hiển thị Disk N cho phạm vi chưa ánh xạ. PID/thread không khớp mẫu Toolhelp ghi vào nhóm chưa xác định. Cached có thể bao gồm cả thiết bị và mạng. Ghi qua cache manager có thể được Windows quy cho tiến trình hệ thống.
- Tab có lọc nguồn, ổ, hoạt động, tìm kiếm, sắp xếp và ghim. Luồng nền duy trì bộ đếm khi ẩn bảng. Dữ liệu tiến trình chỉ nằm trên RAM.
- Kiểm thử Linux bao phủ delta, tái sử dụng PID, bộ lọc và phạm vi phân vùng. ETW thực tế, quyền truy cập, hiệu năng và lượng Event Log cần xác nhận trên Windows.

## ATA SMART cho SATA SSD và HDD

- Khi chạy Admin, quét ATA ở startup và Làm mới. Handle mở riêng để gửi SMART READ DATA (command B0h, feature D0h), đóng ngay sau truy vấn. Dùng SMART_RCV_DRIVE_DATA trước, ATA_PASS_THROUGH data-in nếu cần. Bộ đếm hiệu năng vẫn dùng handle query-only.
- Kiểm tra kích thước và checksum trang SMART, giải mã raw48. F1/F2 dùng sector 512 byte theo quy ước mặc định; profile Z400s 128 GB dùng GiB theo smartmontools drivedb. F6/F5 là fallback sector; cách diễn giải phụ thuộc firmware. Không suy ra byte ghi host từ chỉ số hao mòn AD/E9 hay đổi đơn vị chỉ dựa vào độ lớn.
- Thử Get-StorageReliabilityCounter một lần khi startup nếu driver không trả trang ATA. Chỉ lấy ReadBytesTotal/WriteBytesTotal nếu provider cung cấp và khớp serial. HDD hiển thị giờ bật và nhiệt độ khi có, nếu thiếu cả hai hiển thị Không hỗ trợ (HDD).
- Kiểm thử parser và mô phỏng AHCI fallback trên Linux. Cần đối chiếu CrystalDiskInfo/smartctl trên từng firmware, đặc biệt đơn vị host writes của Dahua C800 lite. Chưa đo Event Log hoặc kiểm thử driver Windows thật.

## Giải mã ATA SMART cho SSD SATA — 2026-11-30

- [x] Tra hệ số cho SMART 0xF1 và 0xF2 theo model SSD SATA: 1 GiB, 32 MiB hoặc 512 B.
- [x] Dùng giờ bật máy và dung lượng vật lý để kiểm tra từng bộ đếm đọc/ghi. Dung lượng lấy từ Get-Disk hoặc WMI.
- [x] 5 bài kiểm thử ATA SMART đạt, gồm Dahua, SanDisk, Samsung và các ngưỡng chuyển hệ số. `python -m compileall src` đạt.
- Bộ kiểm thử đầy đủ có 36 bài đạt và 1 lỗi ở `test_runtime_reset_export_and_shutdown_flush`. Lỗi cũng tái hiện trên mã trước thay đổi.

## Khởi động lại session ETW — 2026-11-30

- [x] Gọi ControlTraceW với EVENT_TRACE_CONTROL_STOP trước mỗi lần StartTraceW.
- [x] Ưu tiên PhysicalDiskMonitor_KernelIO với EVENT_TRACE_SYSTEM_LOGGER_MODE và cờ DiskIo. Dọn NT Kernel Logger trước khi dùng session này làm dự phòng.
- [x] Kiểm thử luồng session riêng và fallback khi gặp WinError 183. `python -m compileall src` đạt.
- Bộ kiểm thử đầy đủ có 38 bài đạt và 1 lỗi reset phiên đã tái hiện trên mã trước thay đổi. Kiểm thử ETW dùng Win32 API giả lập.

## Giao diện Tiếng Việt và English — 2026-11-30

- [x] Thêm bộ dịch cho dashboard, thẻ ổ đĩa, tiến trình, lịch sử, trạng thái, hộp thoại và menu khay hệ thống.
- [x] Đổi ngôn ngữ trực tiếp từ thanh điều khiển. Giữ bộ lọc và giao diện màu đang chọn. Các cửa sổ đang mở cập nhật ngay.
- [x] English là mặc định cho lần mở đầu. Lưu mã ngôn ngữ vào kho tùy chọn SQLite hiện có khi người dùng đổi ngôn ngữ.
- [x] 42 bài pytest đạt, gồm kiểm tra khóa dịch, tham số định dạng và tương thích với tùy chọn giao diện màu đã lưu. `python -m compileall src` đạt.
- [x] Kiểm tra Tk trên Windows với dữ liệu giả lập, xác nhận đổi ngôn ngữ tại chỗ và tải lại tùy chọn khi mở ứng dụng. Kiểm tra nhãn menu tray bằng pystray với cập nhật biểu tượng được giả lập.
- [x] Cố định đồng hồ trong bài kiểm thử reset/xuất/thoát để các mẫu liên tiếp luôn có thời điểm khác nhau.

## Kiểm chứng trên Windows 10 — 2026-11-30

- [x] Bật lại `python -m pytest -q` trong `build.bat`. 42 bài đạt, `python -m compileall src` đạt và PyInstaller tạo `dist\PhysicalDiskMonitor.exe`.
- [x] Hồ sơ mới mở bằng English. Đổi qua Tiếng Việt rồi về English cập nhật cả bảng lịch sử đang mở. Sửa thứ tự khởi tạo Tk để cửa sổ chế độ thường hiển thị khi vào vòng lặp giao diện.
- [x] Windows 10 22H2, build 19045. `DISK_PERFORMANCE` đúng 88 byte. Đọc được bộ đếm thực trên 4 ổ, gồm 2 SATA SSD, 1 NVMe và 1 USB.
- [x] Truy vấn thành công SMART NVMe và các trang ATA 512 byte của cả 2 ổ SATA SSD trong ba vòng. Số handle tiến trình sau mỗi lần đóng provider đều là 200.
- [x] `PhysicalDiskMonitor_KernelIO` khởi tạo và đóng thành công qua hai vòng. Truy vấn live xác nhận mode system logger và cờ DiskIo `0x100`.
- [x] Gửi thông điệp Win32 tới HWND kiểm thử. Suspend, resume, query kết thúc phiên, hủy kết thúc và kết thúc phiên gọi đúng callback. Phiên Windows thật không bị gián đoạn.
- [x] Đo Windows Event Log trong 600,7 giây khi ứng dụng chạy nền. `Application` có 2 bản ghi trong 10 phút trước đó và 0 trong lúc đo. `System` tương ứng 1 và 0. Ứng dụng thoát sau khi đo.
- [x] Chạy `python -B -m src.main` và exe mới ở cả chế độ thường lẫn `--minimized`, dùng hồ sơ ứng dụng thử nghiệm. Bản thu nhỏ khởi động ẩn, hiện lại qua tray, hiển thị `Admin • SMART ready` và đọc được 4 ổ. Cả ba lần thử thoát bằng Exit với mã 0. Truy vấn ETW sau khi thoát trả mã 4201, xác nhận session không còn chạy.
- [x] Nút mở thư mục dữ liệu gọi Explorer và chọn được file lịch sử thử nghiệm.

## Đề xuất mục tiêu tính năng tiếp theo (Chưa triển khai)

- [ ] Hiển thị nhiệt độ thời gian thực (°C), Health %, Power-On Hours và Power Cycle Count từ SMART trên từng thẻ ổ cứng.
- [ ] Nâng cấp Khởi động cùng Windows từ Registry `HKCU\Run` sang Task Scheduler với trigger `ONLOGON` và quyền `HIGHEST`, để ứng dụng chạy ngầm ở chế độ Administrator sau khi tác vụ đã được đăng ký.
- [ ] Cảnh báo qua System Tray hoặc Windows Notification khi nhiệt độ SSD vượt ngưỡng, tiến trình ghi bất thường kéo dài hoặc tuổi thọ SSD xuống thấp.
- [ ] Thêm biểu đồ cột/đường theo 7 và 30 ngày trong Lịch sử ngày, mức ghi trung bình (GB/ngày) và ước tính thời gian sử dụng còn lại dựa trên TBW.
- [ ] Thêm quy tắc ghim hoặc ẩn tiến trình trong tab Tiến trình (Disk I/O) và thống kê các tiến trình ghi nhiều dữ liệu nhất trong phiên trên RAM.
