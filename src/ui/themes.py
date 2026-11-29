"""Dashboard palettes and an independent, user-initiated preference store."""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from .i18n import DEFAULT_LANGUAGE, LANGUAGES


@dataclass(frozen=True)
class Palette:
    bg: str
    card: str
    sub: str
    border: str
    text: str
    muted: str
    read: str
    write: str


DEFAULT = 'Hồng cam tối'
THEMES = {
    DEFAULT: Palette('#140F14', '#1F1720', '#291E2B', '#422E44', '#FDF2F8', '#C9A7BC', '#F472B6', '#FB923C'),
    'Xám hiện đại': Palette('#18181B', '#232327', '#2D2D32', '#3F3F46', '#F4F4F5', '#A1A1AA', '#38BDF8', '#FBBF24'),
    'Trắng tinh gọn': Palette('#F1F5F9', '#FFFFFF', '#F8FAFC', '#CBD5E1', '#0F172A', '#475569', '#0284C7', '#EA580C'),
    'Xanh đêm': Palette('#0F172A', '#1E293B', '#263349', '#334155', '#F8FAFC', '#94A3B8', '#38BDF8', '#FB923C'),
}
THEME_LABELS = {
    DEFAULT: 'theme_pink',
    'Xám hiện đại': 'theme_gray',
    'Trắng tinh gọn': 'theme_white',
    'Xanh đêm': 'theme_blue',
}


def load_preference(path, key, choices, default):
    path = Path(path).resolve()
    if path.exists():
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            row = db.execute('SELECT value FROM preferences WHERE name=?', (key,)).fetchone()
            if row and row[0] in choices:
                return row[0]
    return default


def save_preference(path, key, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS preferences(name TEXT PRIMARY KEY,value TEXT)')
        db.execute('INSERT OR REPLACE INTO preferences VALUES (?,?)', (key, value))


def load_theme(path):
    return load_preference(path, 'theme', THEMES, DEFAULT)


def save_theme(path, name):
    if name not in THEMES:
        raise ValueError(name)
    save_preference(path, 'theme', name)


def load_language(path):
    return load_preference(path, 'language', LANGUAGES, DEFAULT_LANGUAGE)


def save_language(path, language):
    if language not in LANGUAGES:
        raise ValueError(language)
    save_preference(path, 'language', language)


class Colors:
    """Record semantic widget colours so changing a palette preserves widget state."""
    def __init__(self):
        self.bindings = []

    def bind(self, widget, **roles):
        self.bindings.append((widget, roles))
        return widget

    def apply(self, palette):
        for widget, roles in self.bindings:
            widget.configure(**{option: getattr(palette, role) for option, role in roles.items()})
