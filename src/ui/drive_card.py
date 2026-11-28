"""Persistent widgets: refresh values without rebuilding the card each tick."""
import customtkinter as ctk
from ..core.monitor import format_bytes
from .dashboard import format_duration, format_total_duration

BG = '#1E293B'
BORDER = '#334155'
MUTED = '#94A3B8'
CYAN = '#38BDF8'
ORANGE = '#FB923C'


def label(parent, text='', size=12, color='#F8FAFC', bold=False, **kwargs):
    return ctk.CTkLabel(parent, text=text, anchor='w', justify='left',
                        text_color=color, font=('Segoe UI', size, 'bold' if bold else 'normal'),
                        **kwargs)


class DriveCard(ctk.CTkFrame):
    def __init__(self, parent, is_admin):
        super().__init__(parent, fg_color=BG, border_color=BORDER,
                         border_width=1, corner_radius=12)
        self.grid_columnconfigure(0, weight=1)
        header = ctk.CTkFrame(self, fg_color='transparent')
        header.grid(row=0, column=0, sticky='ew', padx=16, pady=(16, 12))
        header.grid_columnconfigure(0, weight=1)
        self.model = label(header, size=15, bold=True, wraplength=260)
        self.model.grid(row=0, column=0, sticky='w')
        self.identity = label(header, size=11, color=MUTED, wraplength=260)
        self.identity.grid(row=1, column=0, sticky='w')
        badges = ctk.CTkFrame(header, fg_color='transparent')
        badges.grid(row=0, column=1, rowspan=2, sticky='ne', padx=(8, 0))
        self.volumes = label(badges, size=11, color='#93C5FD', fg_color='#1E3A5F', corner_radius=6, wraplength=100)
        self.volumes.pack(anchor='w', fill='x', pady=(0, 5), ipadx=6)
        self.kind = label(badges, size=11, color='#C4B5FD', fg_color='#312E59', corner_radius=6)
        self.kind.pack(anchor='w', fill='x', ipadx=6)
        body = ctk.CTkFrame(self, fg_color='transparent')
        body.grid(row=1, column=0, sticky='nsew', padx=16, pady=(0, 16))
        columns = []
        for i in range(3):
            body.grid_columnconfigure(i * 2, weight=1, uniform='metric')
            col = ctk.CTkFrame(body, fg_color='transparent', width=130)
            col.grid(row=0, column=i * 2, sticky='nsew')
            columns.append(col)
            if i < 2:
                ctk.CTkFrame(body, width=1, fg_color=BORDER).grid(row=0, column=i*2+1, sticky='ns', padx=10)
        live, session, history = columns
        for col, title in zip(columns, ('TỐC ĐỘ TỨC THỜI', 'PHIÊN HIỆN TẠI', 'TÍCH LŨY')):
            label(col, title, size=10, color=MUTED, bold=True).pack(anchor='w', pady=(0, 10))
        self.speeds, self.bars, self.session, self.today = [], [], [], []
        for name, color in (('ĐỌC', CYAN), ('GHI', ORANGE)):
            label(live, name, size=10, color=MUTED).pack(anchor='w')
            value = label(live, '0.00 B/s', size=17, color=color, bold=True)
            value.pack(anchor='w')
            bar = ctk.CTkProgressBar(live, height=4, width=110, progress_color=color, fg_color=BORDER)
            bar.pack(fill='x', pady=(4, 12))
            bar.set(0)
            self.speeds.append(value)
            self.bars.append(bar)
        label(live, 'Thang: 1 GB/s', size=10, color=MUTED).pack(anchor='w')
        self.session_time = label(session, 'Phiên hiện tại (00g 00p 00s)', size=11, color=MUTED, wraplength=130)
        self.session_time.pack(anchor='w', pady=(0, 8))
        for name in ('Đọc phiên:', 'Ghi phiên:'):
            label(session, name, color=MUTED, size=11).pack(anchor='w')
            value = label(session, '0.00 B', size=16, bold=True)
            value.pack(anchor='w', pady=(0, 15))
            self.session.append(value)
        self.today_time = label(history, 'Hôm nay (đã đo 00g 00p):', size=11, color=MUTED, wraplength=130)
        self.today_time.pack(anchor='w', pady=(0, 6))
        for name in ('Đọc:', 'Ghi:'):
            label(history, name, size=11, color=MUTED).pack(anchor='w')
            value = label(history, '0.00 B', size=13, bold=True)
            value.pack(anchor='w', pady=(0, 6))
            self.today.append(value)
        self.total_time = label(history, 'Tổng cộng (0 ngày • 0 giờ):', size=11, color=MUTED, wraplength=130)
        self.total_time.pack(anchor='w', pady=(8, 4))
        self.total_values = label(history, 'Đọc: 0.00 B\nGhi: 0.00 B', size=12, bold=True, wraplength=130)
        self.total_values.pack(anchor='w')
        label(history, 'Trọn đời (SMART):', size=11, color=MUTED).pack(anchor='w', pady=(5, 0))
        self.smart_fallback = 'Chưa có dữ liệu SMART' if is_admin else 'Cần quyền Admin'
        self.smart = label(history, self.smart_fallback, size=11, color=MUTED, wraplength=125)
        self.smart.pack(anchor='w')
        self.bind('<Configure>', self.resize_text)

    def resize_text(self, event):
        width = max(140, event.width - 160)
        self.model.configure(wraplength=width)
        self.identity.configure(wraplength=width)

    def update_values(self, row, health=None):
        reading, session, today = row.reading, row.session, row.today
        self.session_time.configure(text=f'Phiên hiện tại ({format_duration(row.session_seconds)})')
        self.today_time.configure(text=f'Hôm nay (đã đo {format_duration(today[2], compact=True)}):')
        self.total_time.configure(text=f'Tổng cộng ({format_total_duration(row.total[2])}):')
        self.total_values.configure(text=f'Đọc: {format_bytes(row.total[0])}\nGhi: {format_bytes(row.total[1])}')
        self.smart.configure(text=(f'Đọc: {format_bytes(health[0])}\nGhi: {format_bytes(health[1])}' if health is not None else self.smart_fallback))
        disk = reading.sample.disk
        self.model.configure(text=disk.model)
        self.identity.configure(text=f'PhysicalDrive{disk.index} • SN: {disk.serial}')
        self.volumes.configure(text=disk.volumes.replace(':', ':\\') or 'Không có ký tự ổ')
        self.kind.configure(text=disk.kind)
        for i, speed in enumerate((reading.read_speed, reading.write_speed)):
            self.speeds[i].configure(text=f'{format_bytes(speed)}/s')
            load = min(1, max(0, speed / 1_000_000_000))
            self.bars[i].set(load)
            self.bars[i].configure(progress_color=('#0EA5E9' if i == 0 else '#F97316') if load > .7 else (CYAN if i == 0 else ORANGE))
            self.session[i].configure(text=format_bytes(session[i]))
            self.today[i].configure(text=format_bytes(today[i]))

    def reset_session(self):
        for value in self.session:
            value.configure(text='0.00 B')
