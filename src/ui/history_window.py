"""Read-only history view of the RAM snapshot, including unflushed measurements."""
from tkinter import ttk
import customtkinter as ctk
from ..core.monitor import format_bytes
from .dashboard import format_duration
from .drive_card import label


class HistoryWindow(ctk.CTkToplevel):
    def __init__(self, parent, database):
        super().__init__(parent)
        self.database = database
        self.title('Lịch sử theo ngày — Physical Disk I/O Monitor')
        self.geometry('1040x520')
        self.minsize(750, 350)
        self.configure(fg_color='#0F172A')
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(self, fg_color='transparent')
        top.grid(row=0, column=0, sticky='ew', padx=16, pady=12)
        top.grid_columnconfigure(0, weight=1)
        label(top, 'Lịch sử ngày • Bao gồm dữ liệu đang giữ trong RAM', size=16, bold=True).grid(row=0, column=0, sticky='w')
        ctk.CTkButton(top, text='Cập nhật bảng', width=120, command=self.refresh).grid(row=0, column=1)
        frame = ctk.CTkFrame(self, fg_color='#1E293B')
        frame.grid(row=1, column=0, sticky='nsew', padx=16)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        style = ttk.Style(self)
        style.configure('History.Treeview', background='#1E293B', fieldbackground='#1E293B',
                        foreground='#F8FAFC', rowheight=30, font=('Segoe UI', 11))
        style.configure('History.Treeview.Heading', font=('Segoe UI', 11, 'bold'))
        style.map('History.Treeview', background=[('selected', '#1D4ED8')], foreground=[('selected', 'white')])
        columns = ('day', 'time', 'model', 'serial', 'read', 'write')
        self.table = ttk.Treeview(frame, columns=columns, show='headings', style='History.Treeview')
        for name, title, width in zip(columns, ('Ngày', 'Thời gian đo', 'Tên ổ cứng', 'Serial', 'Tổng Đọc', 'Tổng Ghi'),
                                       (100, 145, 260, 180, 125, 125)):
            self.table.heading(name, text=title, anchor='w')
            self.table.column(name, width=width, minwidth=80, anchor='w')
        self.table.grid(row=0, column=0, sticky='nsew')
        vertical = ttk.Scrollbar(frame, orient='vertical', command=self.table.yview)
        vertical.grid(row=0, column=1, sticky='ns')
        horizontal = ttk.Scrollbar(frame, orient='horizontal', command=self.table.xview)
        horizontal.grid(row=1, column=0, sticky='ew')
        self.table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.note = label(self, '', size=11, color='#94A3B8', wraplength=950)
        self.note.grid(row=2, column=0, sticky='w', padx=16, pady=12)
        self.refresh()
        self.after(100, self.lift)

    def refresh(self):
        rows = self.database.history()
        self.table.delete(*self.table.get_children())
        for row in reversed(rows):
            self.table.insert('', 'end', values=(row['day'], format_duration(row['tracked_seconds']),
                                                row['model'], row['serial'], format_bytes(row['read']), format_bytes(row['write'])))
        self.note.configure(text=f'{len(rows)} bản ghi • Xem lịch sử không lưu xuống đĩa. Dữ liệu cũ chưa có thời gian đo được giữ là 0, không suy đoán.')
