"""Dashboard. Tk stays on the main thread; hardware and SQLite on one worker."""
import queue
import sqlite3
from .themes import Colors, THEMES, DEFAULT, load_theme, save_theme
from datetime import date
from tkinter import filedialog, messagebox
import customtkinter as ctk
from .drive_card import DriveCard, label
from .tray_icon import Tray
from .runtime import Runtime
from ..core.process_io import ProcessMonitor
from .process_view import ProcessView
from . import startup
from .windows_session import SessionHook
from .dashboard import format_duration
from .history_window import HistoryWindow
from .data_folder import open_data_location


class App(ctk.CTk):
    def __init__(self, provider, path, is_admin=False, minimized=False):
        ctk.set_appearance_mode('dark')
        super().__init__()
        self.withdraw()  # Prevent a visible startup flash, including --minimized.
        self.title('Physical Disk I/O Monitor')
        self.geometry('1060x720')
        self.minsize(1000, 560)
        self.configure(fg_color='#0F172A')
        self.colors = Colors()
        self.is_admin = is_admin
        self.events = queue.Queue()
        self.runtime = Runtime(provider, path)
        self.preferences = self.runtime.db.path.with_name('preferences.sqlite3')
        try:
            self.theme_name = load_theme(self.preferences)
        except sqlite3.Error:
            self.theme_name = DEFAULT
        self.hidden = True
        self.rendered_revision = -1
        self.session_hook = None
        self.history_window = None
        self.cards = {}
        self.closing = False
        self.tray = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        header = ctk.CTkFrame(self, fg_color='transparent')
        header.grid(row=0, column=0, sticky='ew', padx=24, pady=10)
        header.grid_columnconfigure(0, weight=1)
        left = ctk.CTkFrame(header, fg_color='transparent')
        left.grid(row=0, column=0, sticky='w')
        self.colors.bind(label(left, 'Physical Disk I/O Monitor', size=24, bold=True), text_color='text').pack(anchor='w')
        self.permission_badge = label(left, 'Admin • SMART chưa khả dụng' if is_admin else 'Chế độ User thường',
              size=11, color='#4ADE80' if is_admin else '#FBBF24',
              fg_color='#14352B' if is_admin else '#42341B', corner_radius=6)
        self.permission_badge.pack(anchor='w', pady=(6, 0), ipadx=7)
        self.session_clock = label(left, 'Phiên hiện tại (00g 00p 00s)', size=12, color='#CBD5E1')
        self.session_clock.pack(anchor='w', pady=(6, 0))
        controls = ctk.CTkFrame(header, fg_color='transparent')
        controls.grid(row=0, column=1, sticky='e', padx=(12, 0))
        self.colors.bind(label(controls, 'Giao diện:', size=12), text_color='muted').grid(row=1, column=0, padx=4)
        self.theme_menu = self.menu(controls, list(THEMES), self.change_theme, 132, 1)
        self.theme_menu.set(self.theme_name)
        self.colors.bind(label(controls, 'Chu kỳ:', size=12), text_color='muted').grid(row=1, column=2, padx=4)
        self.period = self.menu(controls, ['0.5s', '1.0s', '2.0s'], self.change_interval, 75, 3)
        self.period.set('1.0s')
        self.refresh_button = self.button(controls, 'Làm mới', self.refresh_disks, 4, width=75)
        self.hide_button = self.button(controls, 'Thu xuống Tray', self.hide_to_tray, 5, width=108)
        self.autostart = ctk.CTkSwitch(header, text='Khởi động cùng Windows', command=self.toggle_startup)
        self.autostart.grid(row=1, column=0, sticky='w', pady=(14, 0))
        history_controls = ctk.CTkFrame(header, fg_color='transparent')
        history_controls.grid(row=1, column=1, sticky='e', pady=(14, 0))
        self.button(history_controls, 'Lịch sử ngày', self.open_history, 0, width=110)
        self.button(history_controls, 'Mở thư mục dữ liệu', self.open_data_folder, 1, width=155)
        self.reset_button = self.button(history_controls, 'Reset phiên', self.reset_session, 2)
        self.export_button = self.button(history_controls, 'Xuất CSV', self.choose_export, 3)
        try:
            if startup.enabled():
                self.autostart.select()
        except OSError as exc:
            self.after(0, lambda error=str(exc): messagebox.showerror('Khởi động cùng Windows', error, parent=self))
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
        self.colors.bind(ctk.CTkButton(footer, text='Thoát hẳn', width=85, command=self.quit_app), fg_color='sub', hover_color='border', text_color='text').grid(row=0, column=1, sticky='e')
        self.colors.bind(label(footer, 'I/O lớp thiết bị • Đơn vị thập phân • Thanh tải tham chiếu 1 GB/s, không phải % công suất ổ', size=10), text_color='muted').grid(row=1, column=0, sticky='w', pady=(5, 0))
        for widget in (self.status, self.empty, self.session_clock):
            self.colors.bind(widget, text_color='muted')
        self.colors.bind(self.permission_badge, fg_color='sub', text_color='text')
        self.colors.bind(self.autostart, text_color='text', fg_color='border', progress_color='read',
                         button_color='muted', button_hover_color='text')
        self.colors.bind(self.panel, fg_color='bg', scrollbar_button_color='border',
                         scrollbar_button_hover_color='muted')
        self.process_monitor = ProcessMonitor(is_admin)
        self.process_view = ProcessView(self, self.process_monitor)
        self.process_visible = False
        tabs = ctk.CTkFrame(header, fg_color='transparent')
        tabs.grid(row=2, column=0, columnspan=2, sticky='w', pady=(5, 0))
        self.button(tabs, 'Tổng quan Ổ cứng', lambda: self.switch_view(False), 0, 145)
        self.process_tab = self.button(tabs, 'Tiến trình (Disk I/O)', lambda: self.switch_view(True), 1, 170)
        self.process_count = None
        self.apply_theme()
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
        self.update_idletasks()
        try:
            self.session_hook = SessionHook(self, self.runtime.flush, self.runtime.request_stop,
                                            self.runtime.suspend, self.runtime.resume)
        except Exception as exc:
            messagebox.showwarning('Lưu khi đăng xuất', f'Không cài được hook Windows: {exc}', parent=self)
        self.runtime.start()
        if not minimized or not self.tray:
            self.show_window()
        self.after(100, self.drain)

    def apply_theme(self):
        palette = THEMES[self.theme_name]
        ctk.set_appearance_mode('light' if self.theme_name == 'Trắng tinh gọn' else 'dark')
        self.configure(fg_color=palette.bg)
        self.colors.apply(palette)
        self.process_view.theme(palette)
        for card in self.cards.values():
            card.apply_theme(palette)
        if self.history_window and self.history_window.winfo_exists():
            self.history_window.apply_theme(palette)

    def change_theme(self, name):
        if name == self.theme_name:
            return
        try:
            save_theme(self.preferences, name)
        except (sqlite3.Error, OSError) as exc:
            self.theme_menu.set(self.theme_name)
            messagebox.showerror('Không lưu được giao diện', str(exc), parent=self)
            return
        self.theme_name = name
        self.apply_theme()

    def menu(self, parent, choices, callback, width, column):
        menu = ctk.CTkOptionMenu(parent, values=choices, command=callback, height=28, width=width)
        self.colors.bind(menu, fg_color='sub', button_color='border', button_hover_color='sub',
                         text_color='text', dropdown_fg_color='card', dropdown_text_color='text',
                         dropdown_hover_color='border')
        menu.grid(row=1, column=column, padx=3)
        return menu

    def button(self, parent, text, command, column, width=95):
        button = ctk.CTkButton(parent, text=text, command=command, width=width,
                              fg_color='#334155', hover_color='#475569', corner_radius=8)
        self.colors.bind(button, fg_color='sub', hover_color='border', text_color='text')
        button.grid(row=1, column=column, padx=3)
        return button

    def change_interval(self, value):
        self.runtime.set_interval(float(value[:-1]))

    def toggle_startup(self):
        desired = bool(self.autostart.get())
        try:
            startup.set_enabled(desired)
        except OSError as exc:
            self.autostart.deselect() if desired else self.autostart.select()
            messagebox.showerror('Khởi động cùng Windows', str(exc), parent=self)

    def refresh_disks(self):
        self.process_monitor.refresh_requested.set()
        self.refresh_button.configure(state='disabled')
        self.runtime.command('refresh')

    def reset_session(self):
        self.reset_button.configure(state='disabled')
        self.runtime.command('reset')

    def choose_export(self):
        path = filedialog.asksaveasfilename(parent=self, title='Xuất toàn bộ lịch sử theo ngày',
                                          defaultextension='.csv', filetypes=[('CSV', '*.csv')],
                                          initialfile=f'disk-history-{date.today().isoformat()}.csv')
        if path:
            self.export_button.configure(state='disabled')
            self.runtime.command('export', path)

    def open_history(self):
        if self.history_window is None or not self.history_window.winfo_exists():
            self.history_window = HistoryWindow(self, self.runtime.db)
        else:
            self.history_window.refresh()
            self.history_window.deiconify()
            self.history_window.lift()

    def open_data_folder(self):
        try:
            if not open_data_location(self.runtime.db.path):
                messagebox.showinfo('Database chưa được tạo',
                                    f'Ứng dụng đang giữ dữ liệu trong RAM. File sẽ được tạo khi có sự kiện lưu:\n{self.runtime.db.path}', parent=self)
        except OSError as exc:
            messagebox.showerror('Không mở được thư mục', str(exc), parent=self)

    def hide_to_tray(self):
        if self.tray:
            self.hidden = True
            self.withdraw()
        else:
            messagebox.showwarning('Tray không khả dụng',
                                   'Cửa sổ được giữ mở. Dùng Thoát hẳn để đóng ứng dụng.', parent=self)

    def show_window(self):
        self.hidden = False
        self.deiconify()
        self.lift()
        self.render_latest(force=True)

    def switch_view(self, processes):
        self.process_visible = processes
        if processes:
            self.panel.grid_remove()
            self.process_view.grid(row=1,column=0,sticky='nsew',padx=16)
        else:
            self.process_view.grid_remove()
            self.panel.grid()
        self.render_latest(force=True)

    def render_latest(self, force=False):
        if self.hidden:
            return
        revision, (rows, status, health, elapsed) = self.runtime.latest()
        with self.process_monitor.lock:
            count = len(self.process_monitor.ledger.prev)
        if count != self.process_count:
            self.process_count = count
            self.process_tab.configure(text=f'Tiến trình (Disk I/O) · {count}')
        if self.process_visible:
            self.process_view.refresh(rows)
        if force or revision != self.rendered_revision:
            self.session_clock.configure(text=f'Phiên hiện tại ({format_duration(elapsed)})')
            if not self.process_visible:
                self.render(rows, status, health)
            self.rendered_revision = revision

    def drain(self):
        if self.closing:
            return
        while not self.events.empty():
            kind, _ = self.events.get_nowait()
            if kind == 'show':
                self.show_window()
            elif kind == 'exit':
                self.quit_app()
                if self.closing:
                    return
        # Hidden mode performs no widget updates/dialogs, and keeps only one
        # current RAM snapshot. There is no per-sample GUI event backlog.
        if not self.hidden:
            while not self.runtime.events.empty():
                kind, data = self.runtime.events.get_nowait()
                if kind == 'done':
                    button = {'reset': self.reset_button, 'export': self.export_button,
                              'refresh': self.refresh_button}[data]
                    button.configure(state='normal')
                elif kind == 'exported':
                    target, count = data
                    messagebox.showinfo('Xuất CSV', f'Đã xuất {count} dòng lịch sử.\n{target}', parent=self)
                elif kind == 'command_error':
                    name, error = data
                    {'reset': self.reset_button, 'export': self.export_button,
                     'refresh': self.refresh_button}[name].configure(state='normal')
                    messagebox.showerror('Không hoàn tất thao tác', error, parent=self)
                elif kind == 'fatal':
                    messagebox.showerror('Lỗi chạy ngầm', data, parent=self)
            self.render_latest()
        self.after(250 if self.hidden else 100, self.drain)

    def render(self, rows, status, health):
        self.permission_badge.configure(text=('Admin • SMART sẵn sàng' if health else 'Admin • SMART chưa khả dụng')
                                        if self.is_admin else 'Chế độ User thường')
        self.status.configure(text=status)
        active = {row.reading.sample.disk.serial for row in rows}
        for serial in list(self.cards):
            if serial not in active:
                self.cards.pop(serial).destroy()
        if rows:
            self.empty.grid_remove()
        else:
            self.empty.configure(text='Chưa có dữ liệu ổ đĩa. Xem trạng thái bên dưới.')
            self.empty.grid()
        for index, row in enumerate(sorted(rows, key=lambda x: x.reading.sample.disk.index)):
            serial = row.reading.sample.disk.serial
            if serial not in self.cards:
                self.cards[serial] = DriveCard(self.panel, self.is_admin, THEMES[self.theme_name])
            card = self.cards[serial]
            card.grid(row=index // 2, column=index % 2, sticky='nsew', padx=8, pady=8)
            card.update_values(row, health.get(serial))

    def quit_app(self):
        if self.closing:
            return
        try:
            self.runtime.request_stop()
        except Exception as exc:
            self.show_window()
            messagebox.showerror('Chưa lưu được dữ liệu',
                                 f'{exc}\nDữ liệu còn trong RAM. Sửa lỗi rồi bấm Thoát hẳn để thử lưu lại.', parent=self)
            return
        self.closing = True
        if not self.hidden:
            self.status.configure(text='Đang đóng an toàn…')
        self.after(100, self.finish)

    def finish(self):
        if self.runtime.worker.is_alive():
            self.after(100, self.finish)
            return
        try:
            self.runtime.close()
        except Exception as exc:
            self.closing = False
            self.show_window()
            messagebox.showerror('Chưa lưu được dữ liệu', str(exc), parent=self)
            self.after(100, self.drain)
            return
        if self.session_hook:
            self.session_hook.close()
        if self.tray:
            self.tray.stop()
        self.process_monitor.close()
        self.destroy()
