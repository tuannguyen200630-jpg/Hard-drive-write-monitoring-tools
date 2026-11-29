"""Read-only history view of the RAM snapshot, including unflushed measurements."""
from tkinter import ttk
import customtkinter as ctk
from ..core.monitor import format_bytes
from .dashboard import format_duration
from .drive_card import label
from .i18n import TextBindings
from .themes import Colors, THEMES


class HistoryWindow(ctk.CTkToplevel):
    def __init__(self, parent, database):
        super().__init__(parent)
        self.database = database
        self.colors = Colors()
        self.locale = parent.locale
        self.texts = TextBindings(self.locale)
        self.geometry('1040x520')
        self.minsize(750, 350)
        self.configure(fg_color='#0F172A')
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(self, fg_color='transparent')
        top.grid(row=0, column=0, sticky='ew', padx=16, pady=12)
        top.grid_columnconfigure(0, weight=1)
        heading = self.texts.bind(label(top, size=16, bold=True), 'history_ram')
        self.colors.bind(heading, text_color='text').grid(row=0, column=0, sticky='w')
        button = self.texts.bind(ctk.CTkButton(top, width=120, command=self.refresh), 'refresh_table')
        self.colors.bind(button, fg_color='sub', hover_color='border', text_color='text').grid(row=0, column=1)
        frame = ctk.CTkFrame(self, fg_color='#1E293B')
        frame.grid(row=1, column=0, sticky='nsew', padx=16)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        self.colors.bind(frame, fg_color='card')
        self.style = ttk.Style(self)
        self.style.theme_use('clam')
        columns = ('day', 'time', 'model', 'read', 'write')
        self.table = ttk.Treeview(frame, columns=columns, show='headings', style='History.Treeview')
        for name, width in zip(columns, (100, 145, 320, 125, 125)):
            self.table.heading(name, anchor='w')
            self.table.column(name, width=width, minwidth=80, anchor='w')
        self.table.grid(row=0, column=0, sticky='nsew')
        vertical = ttk.Scrollbar(frame, orient='vertical', style='History.Vertical.TScrollbar', command=self.table.yview)
        vertical.grid(row=0, column=1, sticky='ns')
        horizontal = ttk.Scrollbar(frame, orient='horizontal', style='History.Horizontal.TScrollbar', command=self.table.xview)
        horizontal.grid(row=1, column=0, sticky='ew')
        self.table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.note = label(self, '', size=11, color='#94A3B8', wraplength=950)
        self.note.grid(row=2, column=0, sticky='w', padx=16, pady=12)
        self.colors.bind(self.note, text_color='muted')
        self.apply_theme(THEMES[parent.theme_name])
        self.refresh_language()
        self.after(100, self.lift)

    def apply_theme(self, p):
        self.configure(fg_color=p.bg)
        self.colors.apply(p)
        self.style.configure('History.Treeview', background=p.card, fieldbackground=p.card,
                             foreground=p.text, bordercolor=p.border, rowheight=30)
        self.style.map('History.Treeview', background=[('selected', p.border)], foreground=[('selected', p.text)])
        self.style.configure('History.Treeview.Heading', background=p.sub, foreground=p.text,
                             font=('Segoe UI', 11, 'bold'))
        self.style.map('History.Treeview.Heading', background=[('active', p.border)])
        for direction in ('Vertical', 'Horizontal'):
            self.style.configure(f'History.{direction}.TScrollbar', background=p.border,
                                 troughcolor=p.bg, arrowcolor=p.text, bordercolor=p.bg)
        self.table.tag_configure('alternate', background=p.sub)

    def refresh_language(self):
        self.title(self.locale('history_title'))
        self.texts.refresh()
        for column, key in zip(self.table['columns'], ('date', 'tracked_time', 'drive_name', 'read', 'write')):
            self.table.heading(column, text=self.locale(key))
        self.refresh()

    def refresh(self):
        rows = self.database.history()
        self.table.delete(*self.table.get_children())
        previous_day = None
        alternate = False
        for row in reversed(rows):
            if row["day"] != previous_day:
                previous_day = row["day"]
                alternate = not alternate
            self.table.insert('', 'end', values=(row['day'], format_duration(row['tracked_seconds'], locale=self.locale),
                                                row['model'], format_bytes(row['read']), format_bytes(row['write'])),
                              tags=('alternate',) if alternate else ())
        self.note.configure(text=self.locale('history_count', count=len(rows)))
