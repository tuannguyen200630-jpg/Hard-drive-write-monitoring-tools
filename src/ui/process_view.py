import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
import customtkinter as ctk
from ..core.process_io import CACHED, PHYSICAL, BOTH, ALL, ACTIVITY
from ..core.monitor import format_bytes
from .themes import Colors
from .data_folder import open_data_location
from .i18n import TextBindings


class ProcessView(ctk.CTkFrame):
    def __init__(self, parent, monitor):
        super().__init__(parent)
        self.monitor = monitor
        self.locale = parent.locale
        self.texts = TextBindings(self.locale)
        self.colors = Colors()
        self.pinned = set()
        self.sort_column = 'c3'
        self.desc = True
        self.last = None
        self.options = {}
        self.entries = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        filters = ctk.CTkFrame(self, fg_color='transparent')
        filters.grid(row=0,column=0,sticky='ew',padx=8,pady=6)
        def menu(values, width):
            w = ctk.CTkOptionMenu(filters, dynamic_resizing=False, width=width)
            self.colors.bind(w,fg_color='sub',text_color='text',button_color='border',
                             dropdown_fg_color='sub',dropdown_text_color='text',dropdown_hover_color='border')
            w.pack(side='left',padx=2)
            self.set_options(w, {value: self.locale(value) for value in values})
            return w
        self.sources = (CACHED, PHYSICAL, BOTH) if monitor.admin else (CACHED,)
        self.source = menu(self.sources, 205)
        self.drive = menu((ALL,), 110)
        self.activity = menu(ACTIVITY, 250)
        self.query = self.texts.bind(ctk.CTkEntry(filters, width=125), 'name_or_pid', 'placeholder_text')
        self.colors.bind(self.query,fg_color='sub',text_color='text',border_color='border')
        self.query.pack(side='left',padx=3)
        clear = self.texts.bind(ctk.CTkButton(filters, width=95, command=self.clear), 'clear_filters')
        self.colors.bind(clear,fg_color='sub',text_color='text',hover_color='border')
        clear.pack(side='left')
        self.note = ctk.CTkLabel(self,text='',anchor='w')
        self.colors.bind(self.note,text_color='muted')
        self.note.grid(row=1,column=0,sticky='ew',padx=10)
        self.table = ttk.Treeview(self,show='headings',style='Process.Treeview')
        self.table.grid(row=2,column=0,sticky='nsew')
        for orient,row,col in [('horizontal',3,0),('vertical',2,1)]:
            bar = ttk.Scrollbar(self,orient=orient,command=self.table.xview if col==0 else self.table.yview)
            bar.grid(row=row,column=col,sticky='ew' if col==0 else 'ns')
            self.table.configure(**{('xscrollcommand' if col==0 else 'yscrollcommand'):bar.set})
        self.table.bind('<Button-3>',self.context)

    def set_options(self, widget, labels):
        previous = self.options.get(widget, {})
        if labels == previous:
            return
        selected = self.selection(widget) if previous else None
        self.options[widget] = labels
        widget.configure(values=list(labels.values()))
        widget.set(labels.get(selected, next(iter(labels.values()))))

    def selection(self, widget):
        selected = widget.get()
        return next(key for key, label in self.options[widget].items() if label == selected)

    def drive_label(self, drive):
        index = drive.removeprefix('Disk ')
        return self.locale('disk', index=index) if index != drive and index.isdecimal() else drive

    def refresh_language(self, disks):
        self.texts.refresh()
        self.set_options(self.source, {value: self.locale(value) for value in self.sources})
        self.set_options(self.activity, {value: self.locale(value) for value in ACTIVITY})
        self.last = None
        self.refresh(disks)

    def clear(self):
        for widget, key in ((self.source, CACHED), (self.drive, ALL), (self.activity, ACTIVITY[0])):
            widget.set(self.options[widget][key])
        self.query.delete(0,'end')

    def theme(self,p):
        self.configure(fg_color=p.card)
        self.colors.apply(p)
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('Process.Treeview',foreground=p.text,background=p.card,fieldbackground=p.card,font=('Consolas',10))
        style.configure('Process.Treeview.Heading',foreground=p.text,background=p.sub)
        style.map('Process.Treeview',background=[('selected',p.border)],foreground=[('selected',p.text)])

    def sort(self,col):
        self.desc = not self.desc if col==self.sort_column else col not in ('name','drive')
        self.sort_column = col
        self.last = None

    def context(self,event):
        item = self.table.identify_row(event.y)
        if item not in self.entries:
            return
        key,name,path = self.entries[item]
        menu = tk.Menu(self,tearoff=False)
        def copy(value):
            self.clipboard_clear()
            self.clipboard_append(value)
        def pin():
            if key in self.pinned:
                self.pinned.remove(key)
            else:
                self.pinned.add(key)
            self.last = None
        def reveal():
            try:
                open_data_location(Path(path))
            except OSError as exc:
                messagebox.showerror(self.locale('open_folder'), str(exc), parent=self)
        menu.add_command(label=self.locale('reveal_exe'), command=reveal, state='normal' if path else 'disabled')
        menu.add_command(label=self.locale('copy_name'), command=lambda: copy(name))
        menu.add_command(label=self.locale('copy_pid'), command=lambda: copy(str(key[0])))
        menu.add_command(label=self.locale('unpin' if key in self.pinned else 'pin'), command=pin)
        try:
            menu.tk_popup(event.x_root,event.y_root)
        finally:
            menu.grab_release()

    def refresh(self, disks):
        m = self.monitor
        tr = self.locale
        locations = {r.reading.sample.disk.index:r.reading.sample.disk.volumes or f'Disk {r.reading.sample.disk.index}' for r in disks}
        drives = {part.strip() for letters in locations.values() for part in letters.split(',')}
        drives.update(letter for ranges in m.extents.values() for _, _, letter in ranges)
        self.set_options(self.drive, {ALL: tr(ALL), **{drive: self.drive_label(drive) for drive in sorted(drives)}})
        source, drive, activity = (self.selection(widget) for widget in (self.source, self.drive, self.activity))
        query = self.query.get().strip()
        state = m.revision,source,drive,activity,query,m.status,tuple(locations.items())
        if state==self.last:
            return
        self.last = state
        cols = ['name','pid','drive']
        titles = [tr('process_name'), 'PID', tr('drive')]
        for prefix, enabled, tag in [('p', source != CACHED, 'physical_tag'), ('c', source != PHYSICAL, 'cached_tag')]:
            if enabled:
                cols.extend(prefix+str(i) for i in range(4))
                titles.extend(f'{tr(key)} {tr(tag)}' for key in ('read_rate', 'write_rate', 'total_read', 'total_write'))
        with m.lock:
            rows = list(m.ledger.rows(source, drive, activity, query, locations, unknown=tr('unknown')))
        status = tr.render(m.status)
        if drive != ALL and source != PHYSICAL:
            status += f" • {tr('cached_drive')}"
        self.note.configure(text=status)
        self.table.configure(columns=cols)
        for col,title in zip(cols,titles):
            self.table.heading(col,text=title,command=lambda col=col:self.sort(col))
            self.table.column(col,width=180 if col=='name' else 105,minwidth=80,anchor='w')
        def value(row,col):
            key,name,path,drives,v=row
            if col=='name': return name.casefold()
            if col=='pid': return key[0]
            if col=='drive': return drives
            return v[int(col[1])+(4 if col.startswith('c') else 0)]
        order = self.sort_column if self.sort_column in cols else cols[-1]
        rows.sort(key=lambda row:value(row,order),reverse=self.desc)
        rows.sort(key=lambda row:row[0] not in self.pinned)
        self.table.delete(*self.table.get_children())
        self.entries.clear()
        for row in rows:
            key,name,path,drives,v = row
            values = [name, key[0], ', '.join(map(self.drive_label, drives.split(', ')))]
            for col in cols[3:]:
                unavailable = (col.startswith('c') and (drive!=ALL or key[0]<0)) or (col.startswith('p') and m.trace is None)
                values.append('—' if unavailable else format_bytes(value(row,col))+('/s' if col[1] in '01' else ''))
            item=self.table.insert('','end',values=values)
            self.entries[item]=key,name,path
