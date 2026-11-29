from ..core.interfaces import Notice


DEFAULT_LANGUAGE = 'en'
LANGUAGES = {'vi': 'Tiếng Việt', 'en': 'English'}

_MESSAGES = {
    'smart_ready': ('Admin • SMART sẵn sàng', 'Admin • SMART ready'),
    'smart_unavailable': ('Admin • SMART chưa khả dụng', 'Admin • SMART unavailable'),
    'standard_user': ('Chế độ User thường', 'Standard user mode'),
    'session': ('Phiên hiện tại', 'Current session'),
    'session_clock': ('Phiên hiện tại ({duration})', 'Current session ({duration})'),
    'startup': ('Khởi động cùng Windows', 'Start with Windows'),
    'theme': ('Giao diện', 'Theme'),
    'theme_pink': ('Hồng cam tối', 'Dark Rose & Orange'),
    'theme_gray': ('Xám hiện đại', 'Modern Gray'),
    'theme_white': ('Trắng tinh gọn', 'Minimal White'),
    'theme_blue': ('Xanh đêm', 'Midnight Blue'),
    'interval': ('Chu kỳ', 'Interval'),
    'language': ('Ngôn ngữ', 'Language'),
    'refresh': ('Làm mới', 'Refresh'),
    'minimize': ('Thu xuống Tray', 'Minimize to Tray'),
    'history': ('Lịch sử ngày', 'Daily History'),
    'data_folder': ('Mở thư mục dữ liệu', 'Open Data Folder'),
    'reset': ('Reset phiên', 'Reset Session'),
    'export': ('Xuất CSV', 'Export CSV'),
    'overview': ('Tổng quan Ổ cứng', 'Drive Overview'),
    'processes': ('Tiến trình (Disk I/O)', 'Processes (Disk I/O)'),
    'speed': ('Tốc độ tức thời', 'Real-time Speed'),
    'read': ('Đọc', 'Read'),
    'write': ('Ghi', 'Write'),
    'session_read': ('Đọc phiên', 'Session Read'),
    'session_write': ('Ghi phiên', 'Session Write'),
    'today': ('Hôm nay', 'Today'),
    'total': ('Tổng', 'Total'),
    'lifetime': ('Trọn đời (SMART)', 'Lifetime (SMART)'),
    'hdd_unsupported': ('Không hỗ trợ (HDD)', 'Not supported (HDD)'),
    'hdd_details': ('{details} (HDD không đếm TB ghi)', '{details} (HDD lacks a lifetime write counter)'),
    'power_on': ('Bật {hours} giờ', 'Powered on for {hours} h'),
    'no_data': ('Chưa có dữ liệu', 'No data yet'),
    'admin_required': ('Cần quyền Admin', 'Admin rights required'),
    'unknown': ('Chưa xác định', 'Unknown'),
    'disk': ('Ổ đĩa {index}', 'Disk {index}'),
    'duration_short': ('{hours:02d}g {minutes:02d}p', '{hours:02d}h {minutes:02d}m'),
    'duration_full': ('{hours:02d}g {minutes:02d}p {seconds:02d}s', '{hours:02d}h {minutes:02d}m {seconds:02d}s'),
    'duration_days': ('{days} ngày • {hours} giờ', '{days} days • {hours} h'),
    'duration_day': ('{days} ngày • {hours} giờ', '{days} day • {hours} h'),
    'physical': ('Ổ đĩa thật (Physical - ETW)', 'Physical Disk (ETW)'),
    'cached': ('Hệ thống (Cached)', 'System (Cached)'),
    'both': ('Hiển thị song song cả 2', 'Show Both'),
    'all_drives': ('Tất cả ổ', 'All Drives'),
    'active_io': ('Có phát sinh Đọc/Ghi (> 0 B)', 'Active I/O (> 0 B)'),
    'current_io': ('Đang hoạt động tức thời (> 0 B/s)', 'Currently Active (> 0 B/s)'),
    'writers': ('Chỉ tiến trình có Ghi (> 0 B)', 'Writing Processes (> 0 B)'),
    'all_processes': ('Tất cả tiến trình', 'All Processes'),
    'name_or_pid': ('Tên hoặc PID', 'Name or PID'),
    'clear_filters': ('Xóa bộ lọc', 'Clear Filters'),
    'process_name': ('Tiến trình (.exe)', 'Process (.exe)'),
    'drive': ('Ổ đĩa', 'Drive'),
    'read_rate': ('Đọc/s', 'Read/s'),
    'write_rate': ('Ghi/s', 'Write/s'),
    'total_read': ('Tổng đọc', 'Total Read'),
    'total_write': ('Tổng ghi', 'Total Write'),
    'physical_tag': ('Ổ thật', 'Physical'),
    'cached_tag': ('Cached', 'Cached'),
    'cached_drive': ('Cached không có số liệu theo ổ', 'Cached I/O has no per-drive data'),
    'etw_starting': ('Đang mở ETW…', 'Starting ETW…'),
    'etw_admin': ('Cần quyền Admin để đo I/O ổ thật (ETW). Đang hiển thị I/O hệ thống (Cached).',
                  'Admin rights are required for physical disk I/O (ETW). Showing system I/O (Cached).'),
    'etw_live': ('ETW trực tiếp • DiskIo', 'Live ETW • DiskIo'),
    'etw_unavailable': ('ETW không khả dụng: {error}. Đang dùng Cached.', 'ETW unavailable: {error}. Using Cached I/O.'),
    'process_error': ('Lỗi theo dõi tiến trình: {error}', 'Process monitoring error: {error}'),
    'open_folder': ('Mở thư mục', 'Open Folder'),
    'reveal_exe': ('Mở thư mục chứa .exe', 'Open Executable Folder'),
    'copy_name': ('Sao chép tên', 'Copy Name'),
    'copy_pid': ('Sao chép PID', 'Copy PID'),
    'pin': ('Ghim lên đầu', 'Pin to Top'),
    'unpin': ('Bỏ ghim', 'Unpin'),
    'history_title': ('Lịch sử ngày — Physical Disk I/O Monitor', 'Daily History — Physical Disk I/O Monitor'),
    'history_ram': ('Lịch sử ngày • Bao gồm dữ liệu đang giữ trong RAM', 'Daily History • Includes data held in RAM'),
    'date': ('Ngày', 'Date'),
    'tracked_time': ('Thời gian đo', 'Tracked Time'),
    'drive_name': ('Tên ổ cứng', 'Drive Name'),
    'refresh_table': ('Cập nhật bảng', 'Refresh Table'),
    'history_count': ('{count} bản ghi • Xem lịch sử không lưu xuống đĩa. Bản ghi cũ thiếu thời gian đo hiển thị 0.',
                      '{count} records • Viewing history does not write to disk. Older records without tracked time show 0.'),
    'tray_open': ('Mở giao diện', 'Open'),
    'exit': ('Thoát', 'Exit'),
    'starting': ('Đang khởi động…', 'Starting…'),
    'scanning': ('Đang tìm ổ đĩa và đọc bộ đếm…', 'Scanning drives and reading counters…'),
    'no_drives': ('Chưa có dữ liệu ổ đĩa. Xem trạng thái bên dưới.', 'No drive data yet. See the status below.'),
    'device_note': ('I/O lớp thiết bị • Đơn vị thập phân • Thanh tải tham chiếu 1 GB/s, không phải % công suất ổ',
                    'Device I/O • Decimal units • Load bars are scaled to 1 GB/s'),
    'tray_error': ('Không thể khởi động tray: {error}', 'Could not start the system tray icon: {error}'),
    'tray_unavailable': ('Tray không khả dụng', 'System Tray Unavailable'),
    'tray_keep_open': ('Cửa sổ được giữ mở. Dùng Thoát để đóng ứng dụng.', 'The window stays open. Select Exit to close the app.'),
    'logoff': ('Lưu khi đăng xuất', 'Save on Sign-out'),
    'hook_error': ('Không cài được hook Windows: {error}', 'Could not install the Windows hook: {error}'),
    'theme_save_error': ('Không lưu được giao diện', 'Could Not Save Theme'),
    'language_save_error': ('Không lưu được ngôn ngữ', 'Could Not Save Language'),
    'export_title': ('Xuất toàn bộ lịch sử theo ngày', 'Export All Daily History'),
    'export_done': ('Đã xuất {count} dòng lịch sử.\n{path}', 'Exported {count} history rows.\n{path}'),
    'database_missing': ('Database chưa được tạo', 'Database Has Not Been Created'),
    'database_in_ram': ('Dữ liệu đang ở trong RAM. File sẽ được tạo khi có sự kiện lưu:\n{path}',
                        'Data is held in RAM. The file will be created when data is saved:\n{path}'),
    'folder_error': ('Không mở được thư mục', 'Could Not Open Folder'),
    'command_error': ('Không hoàn tất thao tác', 'Could Not Complete Action'),
    'background_error': ('Lỗi chạy ngầm', 'Background Error'),
    'save_error': ('Chưa lưu được dữ liệu', 'Could Not Save Data'),
    'retry_exit': ('{error}\nDữ liệu còn trong RAM. Sửa lỗi rồi bấm Thoát để thử lưu lại.',
                   '{error}\nData is still in RAM. Resolve the error and select Exit to retry.'),
    'closing': ('Đang đóng an toàn…', 'Closing safely…'),
    'before_sleep_error': ('Không lưu được trước khi ngủ: {error}', 'Could not save before sleep: {error}'),
    'monitored_drives': ('{count} ổ đang theo dõi • {time}', 'Monitoring {count} drives • {time}'),
    'ram_only': ('Chế độ RAM-Only • Chỉ lưu khi Ngủ / Tắt máy', 'RAM-Only Mode • Saves on sleep / shutdown'),
    'metadata_error': ('Không quét được metadata: {error}. Bấm Làm mới.', 'Could not scan metadata: {error}. Select Refresh.'),
    'pending_save_error': ('Chưa lưu được: {error}', 'Save pending: {error}'),
    'discovery_error': ('Không quét được ổ: {error}. Bấm Làm mới để thử lại.',
                        'Could not scan drives: {error}. Select Refresh to retry.'),
    'counter_error': ('Lỗi bộ đếm: {error}', 'Counter error: {error}'),
    'disk_error': ('Ổ đĩa {index}: {error}', 'Disk {index}: {error}'),
    'disk_serial_error': ('Bỏ qua ổ đĩa {index} vì thiếu hoặc trùng số sê-ri.',
                          'Skipped disk {index} because its serial number is missing or duplicated.'),
    'disk_unavailable': ('Ổ đĩa {index} không khả dụng. Bấm Làm mới.', 'Disk {index} unavailable. Select Refresh.'),
    'disk_retry': ('Ổ đĩa {index}: {error}. Bấm Làm mới.', 'Disk {index}: {error}. Select Refresh.'),
    'invalid_counter': ('Phản hồi bộ đếm không hợp lệ', 'Invalid performance counter response'),
    'database_recovery': ('Database có WAL/journal chưa xử lý. Hãy phục hồi/sao lưu bằng SQLite trước khi mở chế độ RAM-Only.',
                          'The database has an unprocessed WAL or journal. Recover or back it up with SQLite before opening RAM-Only mode.'),
}

TRANSLATIONS = {
    'vi': {key: vietnamese for key, (vietnamese, _) in _MESSAGES.items()},
    'en': {key: english for key, (_, english) in _MESSAGES.items()},
}


class Locale:
    def __init__(self, language=DEFAULT_LANGUAGE):
        self.language = language if language in LANGUAGES else DEFAULT_LANGUAGE

    def __call__(self, key, **values):
        return TRANSLATIONS[self.language][key].format(**values)

    def render(self, value):
        if isinstance(value, tuple):
            return ' • '.join(self.render(item) for item in value)
        if isinstance(value, Notice):
            return self(value.key, **{key: self.render(item) for key, item in value.values.items()})
        if isinstance(value, Exception):
            if value.args and isinstance(value.args[0], Notice):
                return self.render(value.args[0])
            return str(value)
        return value


class TextBindings:
    def __init__(self, locale):
        self.locale = locale
        self.bindings = []

    def bind(self, widget, key, option='text'):
        self.bindings.append((widget, key, option))
        widget.configure(**{option: self.locale(key)})
        return widget

    def refresh(self):
        for widget, key, option in self.bindings:
            widget.configure(**{option: self.locale(key)})
