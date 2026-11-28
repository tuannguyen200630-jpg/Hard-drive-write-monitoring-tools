import queue
import threading
import time
from datetime import date
import customtkinter as ctk
from ..core.monitor import Monitor, format_bytes
from ..storage.database import Database
from .tray_icon import Tray
class App(ctk.CTk):
    def __init__(self, provider, path):
        ctk.set_appearance_mode('dark')
        super().__init__()
        self.title('Physical Disk Monitor')
        self.geometry('900x650')
        self.events = queue.Queue()
        self.stopping = threading.Event()
        self.status = ctk.CTkLabel(self,text='Loading…',wraplength=850)
        self.status.pack()
        self.panel = ctk.CTkScrollableFrame(self)
        self.panel.pack(fill='both',expand=True)
        self.tray = Tray(self.events)
        self.tray.start()
        self.protocol('WM_DELETE_WINDOW',self.withdraw)
        self.worker = threading.Thread(target=self.collect,args=(provider,path),daemon=True)
        self.worker.start()
        self.after(200,self.drain)
    def collect(self, provider, path):
        import pythoncom
        pythoncom.CoInitialize()
        db = None
        try:
            db = Database(path)
            monitor = Monitor()
            while not self.stopping.is_set():
                try:
                    cards=[]
                    for r in monitor.update(provider.sample(),time.monotonic()):
                        d=r.sample.disk
                        day=date.today().isoformat()
                        db.add(d.serial,day,r.read_delta,r.write_delta)
                        today=db.total(d.serial,day)
                        total=db.total(d.serial)
                        cards.append(f'{d.model} | {d.kind} | PhysicalDrive{d.index} | {d.volumes}\nSerial: {d.serial}\nRead {format_bytes(r.read_speed)}/s • Write {format_bytes(r.write_speed)}/s\nToday read/write: {format_bytes(today[0])} / {format_bytes(today[1])}\nTracked read/write: {format_bytes(total[0])} / {format_bytes(total[1])}')
                    self.events.put(('data',(cards,'\n'.join(provider.errors) or 'Monitoring device I/O')))
                except Exception as exc:
                    monitor.previous.clear()
                    self.events.put(('data',([],str(exc))))
                self.stopping.wait(1)
        except Exception as exc:
            self.events.put(('data',([],str(exc))))
        finally:
            if db: db.close()
            pythoncom.CoUninitialize()
    def drain(self):
        while not self.events.empty():
            kind,data=self.events.get_nowait()
            if kind=='show': self.deiconify()
            elif kind=='exit':
                self.stopping.set()
                self.after(100,self.finish)
                return
            else:
                cards,status=data
                self.status.configure(text=status)
                for child in self.panel.winfo_children(): child.destroy()
                for text in cards:
                    ctk.CTkLabel(self.panel,text=text,justify='left',fg_color='#203148',corner_radius=12).pack(fill='x',padx=12,pady=12,ipady=12)
        self.after(200,self.drain)
    def finish(self):
        if self.worker.is_alive(): self.after(100,self.finish)
        else:
            self.tray.stop()
            self.destroy()
