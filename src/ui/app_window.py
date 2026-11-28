"""Dashboard. Tk stays on the main thread; hardware and SQLite on one worker."""
import queue
import threading
import time
from datetime import date
from tkinter import filedialog, messagebox
import customtkinter as ctk
from ..core.monitor import Monitor
from ..storage.database import Database
from .dashboard import SessionTotals, export_history
from .drive_card import DriveCard, label
from .tray_icon import Tray


class App(ctk.CTk):
    def __init__(self, provider, path, is_admin=False):
        ctk.set_appearance_mode('dark')
        super().__init__()
        self.title('Physical Disk I/O Monitor')
        self.geometry('1060x720')
        self.minsize(1000, 560)
        self.configure(fg_color='#0F172A')
        self.is_admin = is_admin
        self.events = queue.Queue()
        self.commands = queue.Queue()
        self.stopping = threading.Event()
        self.wake = threading.Event()
        self.settings_lock = threading.Lock()
        self.interval = 1.0
        self.reset_generation = 0
        self.cards = {}
        self.closing = False
        self.tray = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        header = ctk.CTkFrame(self, fg_color='transparent')
        header.grid(row=0, column=0, sticky='ew', padx=24, pady=20)
        header.grid_columnconfigure(0, weight=1)
        left = ctk.CTkFrame(header, fg_color='transparent')
        left.grid(row=0, column=0, sticky='w')
        label(left, 'Physical Disk I/O Monitor', size=24, bold=True).pack(anchor='w')
        label(left, 'Admin • SMART chưa khả dụng' if is_admin else 'Chế độ User thường',
              size=11, color='#4ADE80' if is_admin else '#FBBF24',
              fg_color='#14352B' if is_admin else '#42341B', corner_radius=6).pack(anchor='w', pady=(6, 0), ipadx=7)
        controls = ctk.CTkFrame(header, fg_color='transparent')
        controls.grid(row=0, column=1, sticky='e', padx=(12, 0))
        label(controls, 'Chu kỳ cập nhật', size=11, color='#94A3B8').grid(row=0, column=0, sticky='w', pady=(0, 4))
        self.period = ctk.CTkOptionMenu(controls, values=['0.5s', '1.0s', '2.0s'], width=85, command=self.change_interval)
        self.period.set('1.0s')
        self.period.grid(row=1, column=0, padx=(0, 6))
        self.reset_button = self.button(controls, 'Reset phiên', self.reset_session, 1)
        self.export_button = self.button(controls, 'Xuất CSV', self.choose_export, 2)
        self.hide_button = self.button(controls, 'Thu xuống Tray', self.hide_to_tray, 3, width=115)
        self.panel = ctk.CTkScrollableFrame(self, fg_color='transparent')
        self.panel.grid(row=1, column=0, sticky='nsew', padx=16)
        for col in (0, 1):
            self.panel.grid_columnconfigure(col, weight=1, uniform='drive')
        self.empty = label(self.panel, 'Đang tìm ổ đĩa và đọc bộ đếm…', size=15, color='#94A3B8')
        self.empty.grid(row=0, column=0, columnspan=2, sticky='w', padx=12, pady=30)
        footer = ctk.CTkFrame(self, fg_color='transparent')
        footer.grid(row=2, column=0, sticky='ew', padx=24, pady=12)
        footer.grid_columnconfigure(0, weight=1)
        self.status = label(footer, 'Đang khởi động…', size=11, color='#94A3B8', wraplength=850)
        self.status.grid(row=0, column=0, sticky='w')
        ctk.CTkButton(footer, text='Thoát', width=65, fg_color='#334155', command=self.quit_app).grid(row=0, column=1, sticky='e')
        label(footer, 'I/O lớp thiết bị • Đơn vị thập phân • Thanh tải tham chiếu 1 GB/s, không phải % công suất ổ', size=10, color='#64748B').grid(row=1, column=0, sticky='w', pady=(5, 0))
        try:
            self.tray = Tray(self.events)
            self.tray.start()
        except Exception as exc:
            if self.tray:
                self.tray.stop()
            self.tray = None
            self.hide_button.configure(state='disabled')
            self.status.configure(text=f'Không thể khởi động tray: {exc}')
        self.protocol('WM_DELETE_WINDOW', self.hide_to_tray)
        self.worker = threading.Thread(target=self.collect, args=(provider, path), daemon=True)
        self.worker.start()
        self.after(100, self.drain)

    @staticmethod
    def button(parent, text, command, column, width=95):
        button = ctk.CTkButton(parent, text=text, command=command, width=width,
                              fg_color='#334155', hover_color='#475569', corner_radius=8)
        button.grid(row=1, column=column, padx=3)
        return button

    def change_interval(self, value):
        with self.settings_lock:
            self.interval = float(value[:-1])
        self.wake.set()

    def reset_session(self):
        with self.settings_lock:
            self.reset_generation += 1
        for card in self.cards.values():
            card.reset_session()
        self.status.configure(text='Đã reset phiên; lịch sử SQLite được giữ nguyên.')
        self.wake.set()

    def choose_export(self):
        path = filedialog.asksaveasfilename(parent=self, title='Xuất toàn bộ lịch sử theo ngày',
                                          defaultextension='.csv', filetypes=[('CSV', '*.csv')],
                                          initialfile=f'disk-history-{date.today().isoformat()}.csv')
        if path:
            self.export_button.configure(state='disabled')
            self.commands.put(('export', path))
            self.wake.set()

    def hide_to_tray(self):
        if self.tray:
            self.withdraw()
        elif messagebox.askyesno('Tray không khả dụng', 'Thoát ứng dụng?', parent=self):
            self.quit_app()

    def collect(self, provider, path):
        db = None
        initialized = False
        try:
            import pythoncom
            pythoncom.CoInitialize()
            initialized = True
            db = Database(path)
            monitor = Monitor()
            session = SessionTotals()
            generation = 0
            while not self.stopping.is_set():
                self.wake.clear()
                started = time.monotonic()
                try:
                    readings = monitor.update(provider.sample(), time.monotonic())
                    with self.settings_lock:
                        requested = self.reset_generation
                    reset = generation != requested
                    if reset:
                        session.reset()
                        generation = requested
                    cards = []
                    day = date.today().isoformat()
                    for reading in readings:
                        disk = reading.sample.disk
                        db.add(disk.serial, day, reading.read_delta, reading.write_delta)
                        totals = (0, 0) if reset else session.add(reading)
                        cards.append((reading, totals, db.total(disk.serial, day)))
                    status = '\n'.join(provider.errors) or f'{len(cards)} ổ đang theo dõi • Cập nhật {time.strftime("%H:%M:%S")}'
                    self.events.put(('data', (cards, status, generation)))
                except Exception as exc:
                    monitor.previous.clear()
                    self.events.put(('error', str(exc)))
                while not self.commands.empty():
                    _, target = self.commands.get_nowait()
                    try:
                        count = export_history(db.connection, target)
                        self.events.put(('exported', (target, count)))
                    except Exception as exc:
                        self.events.put(('export_error', str(exc)))
                with self.settings_lock:
                    interval = self.interval
                self.wake.wait(max(0.05, interval - (time.monotonic() - started)))
        except Exception as exc:
            self.events.put(('fatal', str(exc)))
        finally:
            if db:
                db.close()
            if initialized:
                pythoncom.CoUninitialize()

    def drain(self):
        if self.closing:
            return
        while not self.events.empty():
            kind, data = self.events.get_nowait()
            if kind == 'show':
                self.deiconify()
                self.lift()
            elif kind == 'exit':
                self.quit_app()
                return
            elif kind in ('error', 'fatal'):
                self.render([], f'Lỗi: {data}')
                if kind == 'fatal':
                    self.export_button.configure(state='disabled')
                    self.reset_button.configure(state='disabled')
                    self.period.configure(state='disabled')
            elif kind == 'data':
                cards, status, generation = data
                if generation == self.reset_generation:
                    self.render(cards, status)
            elif kind in ('exported', 'export_error'):
                self.export_button.configure(state='normal')
                if kind == 'exported':
                    target, count = data
                    messagebox.showinfo('Xuất CSV', f'Đã xuất {count} dòng lịch sử.\n{target}', parent=self)
                else:
                    messagebox.showerror('Không thể xuất CSV', data, parent=self)
        self.after(100, self.drain)

    def render(self, rows, status):
        self.status.configure(text=status)
        active = {r.sample.disk.serial for r, _, _ in rows}
        for serial in list(self.cards):
            if serial not in active:
                self.cards.pop(serial).destroy()
        if rows:
            self.empty.grid_remove()
        else:
            self.empty.configure(text='Chưa có dữ liệu ổ đĩa. Xem trạng thái bên dưới.')
            self.empty.grid()
        for index, (reading, session, today) in enumerate(sorted(rows, key=lambda x: x[0].sample.disk.index)):
            serial = reading.sample.disk.serial
            if serial not in self.cards:
                self.cards[serial] = DriveCard(self.panel, self.is_admin)
            card = self.cards[serial]
            card.grid(row=index // 2, column=index % 2, sticky='nsew', padx=8, pady=8)
            card.update_values(reading, session, today)

    def quit_app(self):
        if self.closing:
            return
        self.closing = True
        self.stopping.set()
        self.wake.set()
        self.status.configure(text='Đang đóng an toàn…')
        for widget in (self.period, self.reset_button, self.export_button, self.hide_button):
            widget.configure(state='disabled')
        self.after(100, self.finish)

    def finish(self):
        if self.worker.is_alive():
            self.after(100, self.finish)
        else:
            if self.tray:
                self.tray.stop()
            self.destroy()
