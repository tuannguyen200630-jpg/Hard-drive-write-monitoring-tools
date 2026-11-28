# Physical Disk Monitor

Ứng dụng Python 3.11+ 64-bit dành cho Windows 10/11, CustomTkinter Dark Mode và system tray. Theo dõi bộ đếm đọc/ghi trên từng `\\.\PhysicalDriveN` bằng `IOCTL_DISK_PERFORMANCE`; truy vấn descriptor bằng `IOCTL_STORAGE_QUERY_PROPERTY`. PowerShell Get-Disk/Get-PhysicalDisk/Get-Partition lấy metadata và ánh xạ phân vùng, WMI làm fallback. Loại ổ không xác định được hiển thị Unknown.

## Cài và chạy

Mở Terminal quyền Administrator:

```bat
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
diskperf -y
python -B -m src.main
```

Khởi động lại Windows nếu bộ đếm chưa khả dụng. Đóng cửa sổ sẽ thu nhỏ xuống tray; chọn Mở dashboard hoặc Exit — Thoát hẳn trong menu tray. Không cần dịch vụ mạng. Lịch sử SQLite nằm ở `%LOCALAPPDATA%\PhysicalDiskMonitor\history.sqlite3`; sao lưu khi ứng dụng đã thoát. Mỗi serial có thống kê ngày và tổng đã theo dõi. Không cộng bộ đếm có sẵn ở lần lấy mẫu đầu tiên. Thiếu/trùng serial hoặc API lỗi sẽ hiển thị thông báo, không thay bằng dữ liệu giả.

## Kiểm thử và đóng gói

```bat
python -m pytest -q
build.bat
```

Build trên Windows với Python 64-bit; kết quả `dist\PhysicalDiskMonitor.exe` chạy theo quyền người dùng hiện tại (không ép UAC để hỗ trợ HKCU Run); có thể chọn Run as administrator khi cần. Trên Linux chỉ cài pytest trong virtualenv rồi chạy `python -m pytest -q`; không cài pywin32 hoặc chạy GUI Windows. Mock provider chỉ dùng cho test.

## Ý nghĩa số đo và giới hạn

Đây là byte I/O hoàn tất ở lớp thiết bị Windows, **không phải** byte vật lý bên trong NAND: write amplification, cache firmware, RAID/Storage Spaces, nén và wear leveling không thể được đo chính xác bằng API này. Ổ ảo/RAID có thể đại diện cho một thiết bị logic thay vì từng ổ thành viên. Không tuyên bố đo NAND. Dữ liệu trọn đời NVMe, nếu driver hỗ trợ, lấy từ Health Log của controller và là Data Units do controller báo cáo, không phải lượng ghi NAND; một controller nhiều namespace có thể báo tổng dùng chung.

Đơn vị thập phân: KB=1000 B, MB=1000000 B. Delta dùng integer Python, không tràn 32/64-bit. Khi bộ đếm giảm, thiết bị mất kết nối hoặc đổi index, lấy lại baseline. Khoảng lấy mẫu dài hơn 5 giây giữ delta nhưng bỏ tốc độ tức thời để tránh hiểu nhầm sau sleep. Không thể khôi phục lượng I/O trong lúc ứng dụng tắt hoặc giữa lần ghi cuối và crash; reset mà bộ đếm mới đã vượt giá trị cũ không thể nhận diện chắc chắn. Delta đi qua nửa đêm được gán vào ngày kết thúc lấy mẫu, không phân bổ chính xác tới từng ngày. Serial không chuẩn hoặc trùng sẽ không được gộp tùy tiện.

## Xác nhận bắt buộc trên Windows trước phát hành

Kiểm tra NVMe/SATA SSD/HDD thật; đối chiếu Disk Management và Performance Monitor PhysicalDisk Disk Read/Write Bytes/sec, tạo file thử trên ổ đích, kiểm tra sleep/wake, tháo/cắm ổ, đổi cổng, tray, mở lại lịch sử, quyền truy cập và exe trên máy sạch. Các kiểm tra phần cứng/GUI này chưa được thực hiện trong môi trường Linux.

## Chế độ RAM-Only và chạy ngầm

- Vòng đo 0.5/1/2 giây chỉ truy vấn `IOCTL_DISK_PERFORMANCE` trên handle giữ sẵn (`dwDesiredAccess=0`) và cộng RAM. Không quét PowerShell/WMI, mở lại handle, ghi log hoặc commit SQL mỗi giây.
- Metadata chỉ quét lúc khởi động và khi bấm **Làm mới**. Sau khi cắm/rút ổ, thay đổi phân vùng hoặc một handle bị lỗi, hãy bấm nút này. Handle lỗi ngừng bị truy vấn; tất cả handle được đóng khi kết thúc worker. Làm mới tạo baseline mới, không cộng sai phần chênh giữa thiết bị cũ và mới.
- NVMe Health dùng `IOCTL_STORAGE_QUERY_PROPERTY` riêng lúc khởi động, sau đó không sớm hơn 15 phút/lần. Đếm 128-bit, mỗi Data Unit = 512000 byte. SATA/USB/driver không hỗ trợ sẽ hiển thị chưa có dữ liệu, không fallback sang truy vấn SMART WMI liên tục. Bấm Làm mới không vượt giới hạn 15 phút của Health.
- SQLite không có timer lưu định kỳ. Khi khởi động, database hiện có chỉ được đọc immutable/read-only vào RAM; nếu chưa có file thì không tạo file/thư mục. Vòng đo, UI và lịch sử đều dùng RAM. Chỉ flush khi Sleep/Hibernate, shutdown/restart/logoff, atexit hoặc thao tác Reset phiên/Xuất CSV/Thoát hẳn. Tổng Hôm nay và Tổng cộng trên UI gồm cả dữ liệu chưa flush.
- Cấu hình SQLite: `journal_mode=MEMORY`, `synchronous=NORMAL`, `temp_store=MEMORY`. Không tạo WAL/journal trên đĩa trong hoạt động mới; chỉ mở kết nối ghi khi flush. Nếu phát hiện WAL/journal cũ có dữ liệu, app báo cần phục hồi trước thay vì tự ghi để recovery lúc startup. Không xóa thủ công các file này.
- Khi flush lỗi, RAM được giữ nguyên, UI báo lỗi và dừng tự thử ghi lặp lại; sửa quyền/dung lượng đĩa rồi dùng Reset/Xuất CSV/Thoát hẳn để thử lưu lại. Không xác nhận thoát thành công khi flush lỗi.
- Dấu **X** chỉ ẩn xuống tray. Nút **Thoát hẳn** hoặc menu **Exit — Thoát hẳn** mới đóng ứng dụng. Khi ẩn, worker vẫn đo nhưng không cập nhật/vẽ widget; chỉ một snapshot mới nhất được giữ, không tích hàng đợi frame. Mở lại cửa sổ vẽ snapshot ngay.

Khởi động trực tiếp vào tray:

```bat
python -B -m src.main --minimized
rem Hoặc bản đóng gói:
PhysicalDiskMonitor.exe --minimized
```

Switch **Khởi động cùng Windows** tạo/xóa duy nhất giá trị `PhysicalDiskIOMonitor` tại `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. Lệnh có đường dẫn tuyệt đối, quote đúng khoảng trắng, kèm `--minimized`; bản nguồn ưu tiên `pythonw.exe -B` để không tạo bytecode cache. Giữ vị trí exe/virtualenv cố định, hoặc tắt/bật lại switch sau khi di chuyển. Đây là autostart khi người dùng đăng nhập, không phải Windows service; không tự nâng quyền. `diskperf -y` cần Administrator một lần; quyền đọc cụ thể còn phụ thuộc driver/chính sách Windows.

### Giới hạn độ bền và xác nhận hiệu quả

Ứng dụng flush đồng bộ khi nhận `WM_POWERBROADCAST / PBT_APMSUSPEND` trước Sleep/Hibernate và dừng nhận mẫu đến Resume. `PBT_APMRESUMEAUTOMATIC` (cùng thông báo resume thủ công) xóa baseline cũ, không cộng thời gian ngủ hay delta qua ngủ. Mẫu đang chạy dở từ trước suspend cũng bị loại. App cũng flush khi nhận `WM_QUERYENDSESSION`; `WM_ENDSESSION` thực sự kết thúc phiên sẽ ngừng nhận mẫu và flush. `atexit` là lớp dự phòng khi Python thoát bình thường. Không có bảo đảm khi mất điện, Task Manager End task, OS cưỡng bức kết thúc hoặc driver bị treo. Có thể mất **toàn bộ dữ liệu kể từ lần lưu theo sự kiện gần nhất**, không còn giới hạn 5 phút; journal trong RAM còn làm tăng rủi ro hỏng database nếu crash trong lúc commit. Đây là đánh đổi có chủ đích của cấu hình ít ghi được yêu cầu.

Không cam kết ghi vật lý đúng 0: vẫn có ghi tại các sự kiện cho phép, CSV/Registry theo thao tác, cache/paging của OS, hoạt động driver và giải nén PyInstaller onefile khi khởi động. Linux tests kiểm chứng cấu trúc lời gọi, không lưu theo timer và lưu theo sự kiện; cần đo lại trên Windows bằng Resource Monitor/Process Monitor qua ít nhất 10 phút để xác nhận mức ghi của ứng dụng và `Service Host: Windows Event Log`. Không sửa hoặc tắt dịch vụ Event Log của Windows.


## Thời gian đo và lịch sử ngày

- Header hiển thị `Phiên hiện tại (01g 24p 15s)`; mỗi thẻ có thời gian đo riêng của ổ. Reset phiên đặt số byte và đồng hồ phiên về 0 sau khi lưu lịch sử thành công.
- Đồng hồ cộng các khoảng giữa hai mẫu hợp lệ liên tiếp bằng thời gian monotonic, gồm cả lúc ổ không phát sinh I/O. Không cộng khoảng ngủ, lúc không có mẫu, reset counter, đổi epoch hoặc khoảng gián đoạn quá 5 giây. Đồng hồ Header không nhân lên theo số ổ.
- `Hôm nay (đã đo …)` và `Tổng cộng (X ngày • Y giờ)` gắn byte với tổng **thời gian có đo**, không phải số ngày theo lịch từ lúc cài. Một ngày tổng cộng là 24 giờ đo. Thời gian được chia theo nửa đêm giờ địa phương; byte của khoảng cắt qua nửa đêm vẫn gán vào ngày kết thúc mẫu vì không thể biết chính xác byte được chuyển lúc nào trong khoảng đó.
- Schema thêm `tracked_seconds` (REAL, cộng dồn phần giây) và `model`. Schema cũ chỉ được migrate vào lần flush được phép, không ghi khi startup. Byte lịch sử được giữ nguyên; ngày cũ chưa có thời gian đo giữ 0, không ước đoán. Vì vậy thời gian hiển thị chỉ bao gồm các khoảng được ghi nhận từ bản nâng cấp này.
- **Lịch sử ngày** mở bảng Ngày / Thời gian đo / Tên ổ cứng / Serial / Tổng Đọc / Tổng Ghi, gồm dữ liệu cũ và dữ liệu còn trong RAM. Nút Cập nhật bảng chỉ đọc RAM. CSV có thêm `TrackedSeconds` và `Model`.
- **Mở thư mục dữ liệu** mở Explorer chọn đúng `%LOCALAPPDATA%\PhysicalDiskMonitor\history.sqlite3` (giữ tên file cũ để không mất lịch sử). Nếu chưa có lần flush nào, app mở thư mục cha hiện có và báo file chưa được tạo; thao tác này không ép lưu database.
