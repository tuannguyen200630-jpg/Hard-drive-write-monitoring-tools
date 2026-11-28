import pystray
from PIL import Image
class Tray:
    def __init__(self, events):
        self.icon = pystray.Icon('DiskMonitor', Image.new('RGB',(64,64),'steelblue'), 'Disk Monitor', pystray.Menu(pystray.MenuItem('Open',lambda: events.put(('show',None))),pystray.MenuItem('Exit',lambda: events.put(('exit',None)))))
    def start(self): self.icon.run_detached()
    def stop(self): self.icon.stop()
