# Physical Disk Monitor

Ứng dụng Python 3.11+ 64-bit dành cho Windows 10/11, CustomTkinter Dark Mode và system tray. Theo dõi bộ đếm đọc/ghi trên từng `\\.\PhysicalDriveN` bằng `IOCTL_DISK_PERFORMANCE`; truy vấn descriptor bằng `IOCTL_STORAGE_QUERY_PROPERTY`. PowerShell Get-Disk/Get-PhysicalDisk/Get-Partition lấy metadata và ánh xạ phân vùng, WMI làm fallback. Loại ổ không xác định được hiển thị Unknown.

## Cài và chạy

Mở Terminal quyền Administrator:

```bat
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
diskperf -y
python -m src.main
```

Khởi động lại Windows nếu bộ đếm chưa khả dụng. Đóng cửa sổ sẽ thu nhỏ xuống tray; chọn Open hoặc Exit trong menu tray. Không cần dịch vụ mạng. Lịch sử SQLite nằm ở `%LOCALAPPDATA%\PhysicalDiskMonitor\history.sqlite3`; sao lưu khi ứng dụng đã thoát. Mỗi serial có thống kê ngày và tổng đã theo dõi. Không cộng bộ đếm có sẵn ở lần lấy mẫu đầu tiên. Thiếu/trùng serial hoặc API lỗi sẽ hiển thị thông báo, không thay bằng dữ liệu giả.

## Kiểm thử và đóng gói

```bat
python -m pytest -q
build.bat
```

Build trên Windows với Python 64-bit; kết quả `dist\PhysicalDiskMonitor.exe` có manifest yêu cầu Administrator. Trên Linux chỉ cài pytest trong virtualenv rồi chạy `python -m pytest -q`; không cài pywin32 hoặc chạy GUI Windows. Mock provider chỉ dùng cho test.

## Ý nghĩa số đo và giới hạn

Đây là byte I/O hoàn tất ở lớp thiết bị Windows, **không phải** byte vật lý bên trong NAND: write amplification, cache firmware, RAID/Storage Spaces, nén và wear leveling không thể được đo chính xác bằng API này. Ổ ảo/RAID có thể đại diện cho một thiết bị logic thay vì từng ổ thành viên. Không tuyên bố đo NAND hay lifetime SMART.

Đơn vị thập phân: KB=1000 B, MB=1000000 B. Delta dùng integer Python, không tràn 32/64-bit. Khi bộ đếm giảm, thiết bị mất kết nối hoặc đổi index, lấy lại baseline. Khoảng lấy mẫu dài hơn 5 giây giữ delta nhưng bỏ tốc độ tức thời để tránh hiểu nhầm sau sleep. Không thể khôi phục lượng I/O trong lúc ứng dụng tắt hoặc giữa lần ghi cuối và crash; reset mà bộ đếm mới đã vượt giá trị cũ không thể nhận diện chắc chắn. Delta đi qua nửa đêm được gán vào ngày kết thúc lấy mẫu, không phân bổ chính xác tới từng ngày. Serial không chuẩn hoặc trùng sẽ không được gộp tùy tiện.

## Xác nhận bắt buộc trên Windows trước phát hành

Kiểm tra NVMe/SATA SSD/HDD thật; đối chiếu Disk Management và Performance Monitor PhysicalDisk Disk Read/Write Bytes/sec, tạo file thử trên ổ đích, kiểm tra sleep/wake, tháo/cắm ổ, đổi cổng, tray, mở lại lịch sử, quyền truy cập và exe trên máy sạch. Các kiểm tra phần cứng/GUI này chưa được thực hiện trong môi trường Linux.
