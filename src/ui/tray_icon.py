"""Tray callbacks enqueue commands; never access Tk from the tray thread."""
import pystray
from PIL import Image, ImageDraw


class Tray:
    def __init__(self, events, locale):
        image = Image.new('RGBA', (64, 64), '#0F172A')
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((10, 10, 54, 54), radius=9, fill='#1E293B', outline='#38BDF8', width=3)
        draw.line((20, 26, 44, 26), fill='#38BDF8', width=4)
        draw.line((20, 38, 36, 38), fill='#FB923C', width=4)
        self.icon = pystray.Icon('DiskMonitor', image, 'Physical Disk I/O Monitor', pystray.Menu(
            pystray.MenuItem(lambda _: locale('tray_open'), lambda: events.put(('show', None)), default=True),
            pystray.MenuItem(lambda _: locale('exit'), lambda: events.put(('exit', None)))))

    def refresh_language(self):
        self.icon.update_menu()

    def start(self):
        self.icon.run_detached()

    def stop(self):
        self.icon.stop()
