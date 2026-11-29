import tkinter as tk
import customtkinter as ctk
from ..core.win32_disk import AtaHealth
from ..core.monitor import format_bytes
from .dashboard import format_duration, format_total_duration
from .i18n import TextBindings
from .themes import Colors


def label(parent, text='', size=12, color='#F8FAFC', bold=False, **kwargs):
    return ctk.CTkLabel(parent, text=text, anchor='w', justify='left', height=18,
                        text_color=color, font=('Segoe UI', size, 'bold' if bold else 'normal'), **kwargs)


class DriveCard(ctk.CTkFrame):
    def __init__(self, parent, is_admin, palette, locale):
        super().__init__(parent, corner_radius=12, border_width=1)
        self.colors = Colors()
        self.texts = TextBindings(locale)
        self.locale = locale
        self.colors.bind(self, fg_color='card', border_color='border')
        self.is_admin = is_admin
        self.points = ()
        self.grid_columnconfigure((0, 1), weight=1, uniform='metric')
        head = ctk.CTkFrame(self, fg_color='transparent')
        head.grid(row=0, column=0, columnspan=2, sticky='ew', padx=12, pady=(10, 6))
        head.grid_columnconfigure(0, weight=1)
        self.model = self.caption(head, '', 'text', 15, True)
        self.model.grid(row=0, column=0, sticky='w')
        self.identity = self.caption(head, '', 'muted', 11)
        self.identity.grid(row=1, column=0, sticky='w')
        self.badge = self.caption(head, '', 'read', 12, True)
        self.badge.grid(row=0, column=1, sticky='e')
        live = self.box(1, 0)
        session = self.box(1, 1)
        self.speeds, self.bars, self.amounts = [], [], []
        self.texts.bind(self.caption(live, '', 'muted', 11), 'speed').pack(anchor='w')
        self.texts.bind(self.caption(session, '', 'muted', 11), 'session').pack(anchor='w')
        for role in ('read', 'write'):
            speed = self.caption(live, '', role)
            speed.configure(font=('Consolas', 16, 'bold'))
            speed.pack(anchor='w')
            bar = self.colors.bind(ctk.CTkProgressBar(live, height=3, width=90),
                                   fg_color='border', progress_color=role)
            bar.pack(fill='x', pady=(1, 3))
            self.speeds.append(speed)
            self.bars.append(bar)
            self.texts.bind(self.caption(session, '', 'muted', 11), f'session_{role}').pack(anchor='w')
            amount = self.caption(session, '', role, 16, True)
            amount.pack(anchor='w')
            self.amounts.append(amount)
        self.wave = tk.Canvas(live, width=80, height=36, highlightthickness=0, bd=0)
        self.wave.pack(fill='x')
        self.wave.bind('<Configure>', lambda _: self.draw_wave())
        summary = self.box(2, 0, 2)
        self.lines = []
        for i in range(3):
            line = self.caption(summary, '', 'text', 12)
            line.pack(anchor='w')
            self.lines.append(line)
        self.apply_theme(palette)

    def caption(self, parent, text, role, size=12, bold=False):
        return self.colors.bind(label(parent, text, size=size, bold=bold), text_color=role)

    def box(self, r, col, span=1):
        frame = self.colors.bind(ctk.CTkFrame(self, corner_radius=8, border_width=1),
                                 fg_color='sub', border_color='border')
        frame.grid(row=r, column=col, columnspan=span, sticky='nsew',
                   padx=(10 if col == 0 else 3, 10 if col or span == 2 else 3), pady=(0, 7))
        content = ctk.CTkFrame(frame, fg_color='transparent')
        content.pack(fill='both', expand=True, padx=9, pady=6)
        return content

    def apply_theme(self, palette):
        self.palette = palette
        self.colors.apply(palette)
        self.wave.configure(bg=palette.sub)
        self.draw_wave()

    def draw_wave(self):
        self.wave.delete('all')
        if len(self.points) < 2:
            return
        width = max(2, self.wave.winfo_width()) - 2
        peak = max(1, *(max(pair) for pair in self.points))
        for channel, color in enumerate((self.palette.read, self.palette.write)):
            coords = []
            for i, pair in enumerate(self.points, 30-len(self.points)):
                coords.extend((1 + i*width/29, 34 - 32*pair[channel]/peak))
            self.wave.create_line(*coords, fill=color, width=1.5)

    def update_values(self, row, health=None):
        tr = self.locale
        disk = row.reading.sample.disk
        self.model.configure(text=disk.model)
        self.identity.configure(text=f'PhysicalDrive{disk.index} • SN: {disk.serial}')
        kind = tr('unknown') if disk.kind.upper() == 'UNKNOWN' else disk.kind
        self.badge.configure(text=f'{disk.volumes}  ·  {kind}')
        read_title, write_title = tr('read'), tr('write')
        for i, (title, speed) in enumerate(zip((read_title, write_title), (row.reading.read_speed, row.reading.write_speed))):
            self.speeds[i].configure(text=f'{title}  {format_bytes(speed)}/s')
            self.bars[i].set(min(1, speed / 1e9))
            share = row.session[i] / (sum(row.session) or 1)
            self.amounts[i].configure(text=f'{format_bytes(row.session[i])}  ·  {share:.0%}')
        self.points = row.wave
        self.draw_wave()
        def pair(values):
            read, write = (format_bytes(value) if value is not None else '—' for value in values[:2])
            return f'{read_title}: {read}  |  {write_title}: {write}'
        if disk.kind.upper() == 'HDD':
            details = []
            if isinstance(health, AtaHealth):
                if health.hours is not None:
                    details.append(tr('power_on', hours=health.hours))
                if health.temperature is not None:
                    details.append(f'{health.temperature}°C')
            smart = tr('hdd_details', details=' • '.join(details)) if details else tr('hdd_unsupported')
        elif isinstance(health, AtaHealth):
            smart = pair((health.read, health.write))
        else:
            smart = pair(health) if health else tr('no_data' if self.is_admin else 'admin_required')
        today = format_duration(row.today[2], compact=True, locale=tr)
        total = format_total_duration(row.total[2], locale=tr)
        for widget, text in zip(self.lines, (
            f"{tr('today')} ({today}):  {pair(row.today)}",
            f"{tr('total')} ({total}):  {pair(row.total)}",
            f"{tr('lifetime')}:  {smart}",
        )):
            widget.configure(text=text)
