import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
import customtkinter as ctk
from ..core.process_io import CACHED, PHYSICAL, BOTH, ALL, ACTIVITY
from ..core.monitor import format_bytes
from .themes import Colors
from .data_folder import open_data_location


class ProcessView(ctk.CTkFrame):
    def __init__(self, parent, monitor):
        super().__init__(parent)
        self.monitor = monitor
        self.colors = Colors()
        self.pinned = set()
        self.sort_column = 'c3'
        self.desc = True
        self.last = None
        self.locations = {}
        self.entries = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        filters = ctk.CTkFrame(self, fg_color='transparent')
        filters.grid(row=0,column=0,sticky='ew',padx=8,pady=6)
        def menu(values):
            w = ctk.CTkOptionMenu(filters, values=list(values), dynamic_resizing=False,
                                  width=min(232,max(95,max(map(len,values))*7)))
            self.colors.bind(w,fg_color='sub',text_color='text',button_color='border',
                             dropdown_fg_color='sub',dropdown_text_color='text',dropdown_hover_color='border')
            w.pack(side='left',padx=2)
            return w
        self.source = menu([CACHED,PHYSICAL,BOTH] if monitor.admin else [CACHED])
        self.drive = menu([ALL])
        self.activity = menu(ACTIVITY)
        self.query = ctk.CTkEntry(filters,placeholder_text='Tên hoặc PID',width=125)
        self.colors.bind(self.query,fg_color='sub',text_color='text',border_color='border')
        self.query.pack(side='left',padx=3)
        clear = ctk.CTkButton(filters,text='Xóa bộ lọc',width=80,command=self.clear)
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

    def clear(self):
        self.source.set(CACHED)
        self.drive.set(ALL)
        self.activity.set(ACTIVITY[0])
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
                messagebox.showerror('Mở thư mục',str(exc),parent=self)
        menu.add_command(label='Mở thư mục chứa .exe',command=reveal,state='normal' if path else 'disabled')
        menu.add_command(label='Copy tên',command=lambda: copy(name))
        menu.add_command(label='Copy PID',command=lambda: copy(str(key[0])))
        menu.add_command(label='Bỏ ghim' if key in self.pinned else 'Ghim lên đầu',command=pin)
        try:
            menu.tk_popup(event.x_root,event.y_root)
        finally:
            menu.grab_release()

    def refresh(self, disks):
        m = self.monitor
        locations = {r.reading.sample.disk.index:r.reading.sample.disk.volumes or f'Disk {r.reading.sample.disk.index}' for r in disks}
        if locations != self.locations:
            self.locations = locations
            opts = [ALL]+sorted({part.strip() for letters in locations.values() for part in letters.split(',')}
                                | {letter for ranges in m.extents.values() for _,_,letter in ranges})
            self.drive.configure(values=opts)
            if self.drive.get() not in opts:
                self.drive.set(ALL)
        source,drive,activity,query = self.source.get(),self.drive.get(),self.activity.get(),self.query.get().strip()
        state = m.revision,source,drive,activity,query,m.status,tuple(locations.items())
        if state==self.last:
            return
        self.last = state
        cols = ['name','pid','drive']
        titles = ['Tiến trình (.exe)','PID','Ổ đĩa']
        for prefix,enabled,tag in [('p',source!=CACHED,'Ổ thật'),('c',source!=PHYSICAL,'Cached')]:
            if enabled:
                cols.extend(prefix+str(i) for i in range(4))
                titles.extend(f'{label} {tag}' for label in ('Đọc/s','Ghi/s','Tổng đọc','Tổng ghi'))
        with m.lock:
            rows = list(m.ledger.rows(source,drive,activity,query,locations))
        self.note.configure(text=m.status + (' • Cached không có số liệu theo ổ' if drive!=ALL and source!=PHYSICAL else ''))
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
            values = [name,key[0],drives]
            for col in cols[3:]:
                unavailable = (col.startswith('c') and (drive!=ALL or key[0]<0)) or (col.startswith('p') and m.trace is None)
                values.append('—' if unavailable else format_bytes(value(row,col))+('/s' if col[1] in '01' else ''))
            item=self.table.insert('','end',values=values)
            self.entries[item]=key,name,path
