"""Open Explorer only on explicit user request; never create the database here."""
import os
import subprocess
from pathlib import Path


def open_data_location(path):
    path = Path(path).resolve()
    if path.is_file():
        # Windows filenames cannot contain a quote. shell=False; no cmd.exe.
        subprocess.Popen(f'explorer.exe /select,"{path}"')
        return True
    folder = path.parent
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    os.startfile(str(folder))
    return False
