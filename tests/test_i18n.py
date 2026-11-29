from string import Formatter

from src.core.interfaces import Notice
from src.ui.dashboard import format_duration, format_total_duration
from src.ui.i18n import DEFAULT_LANGUAGE, LANGUAGES, TRANSLATIONS, Locale
from src.ui.themes import DEFAULT, load_language, load_theme, save_language, save_theme


def test_catalogs_have_matching_keys_and_placeholders():
    assert TRANSLATIONS.keys() == LANGUAGES.keys()
    vietnamese, english = TRANSLATIONS['vi'], TRANSLATIONS['en']
    assert vietnamese and vietnamese.keys() == english.keys()
    formatter = Formatter()
    for key, first in vietnamese.items():
        second = english[key]
        assert first.strip() and second.strip(), key
        assert sorted(field for _, field, _, _ in formatter.parse(first) if field) == sorted(
            field for _, field, _, _ in formatter.parse(second) if field
        ), key


def test_current_language_formats_existing_notices_and_durations():
    locale = Locale('vi')
    status = (
        Notice('disk_retry', index=2, error=ValueError(Notice('invalid_counter'))),
        Notice('ram_only'),
    )
    assert 'Ổ đĩa 2: Phản hồi bộ đếm không hợp lệ' in locale.render(status)
    assert format_duration(3661, locale=locale) == '01g 01p 01s'
    locale.language = 'en'
    assert 'Disk 2: Invalid performance counter response' in locale.render(status)
    assert 'RAM-Only Mode' in locale.render(status)
    assert format_duration(3661, locale=locale) == '01h 01m 01s'
    assert format_total_duration(90000, locale=locale) == '1 day • 1 h'


def test_language_preference_defaults_without_writes_and_coexists_with_theme(tmp_path):
    path = tmp_path / 'preferences.sqlite3'
    assert load_language(path) == DEFAULT_LANGUAGE == Locale().language == 'en'
    assert not path.exists()
    save_theme(path, DEFAULT)
    assert load_language(path) == DEFAULT_LANGUAGE
    save_language(path, 'en')
    assert load_language(path) == 'en'
    assert load_theme(path) == DEFAULT
    save_language(path, 'vi')
    assert load_language(path) == 'vi'
