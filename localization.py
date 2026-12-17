import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from string import Formatter

SOURCE = Path(__file__).resolve().parent
ROOT = Path(sys.executable).parent if getattr(sys, "frozen", False) else SOURCE
LANG = Path(os.environ.get("ACCESS_CUBE_LANG_DIR", ROOT / "lang"))
PREFERENCE = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "Access Cube" / "language.txt"


def read_catalog(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def fields(text):
    return Counter(
        (name, spec, conversion)
        for _, name, spec, conversion in Formatter().parse(text)
        if name is not None
    )


def merge_catalog(defaults, translated):
    result = defaults.copy()
    for key, base in defaults.items():
        value = translated.get(key)
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            continue
        try:
            if fields(value) == fields(base):
                result[key] = value
        except ValueError:
            continue
    return result


def available(folder):
    choices = {"en": "English"}
    for path in sorted(folder.glob("*.json")):
        if re.fullmatch(r"[A-Za-z0-9_-]+", path.stem):
            data = read_catalog(path)
            name = data.get("_name", path.stem)
            if data and isinstance(name, str) and name.strip():
                choices[path.stem] = name
    return choices


def selected(choices, path=PREFERENCE):
    try:
        code = path.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError):
        return "en"
    return code if code in choices else "en"


def save(code, path=None):
    if path is None:
        path = PREFERENCE
    if code not in LANGUAGES:
        raise ValueError(code)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(code, encoding="utf8")
    temp.replace(path)


LANGUAGES = available(LANG)
CURRENT = selected(LANGUAGES)
DEFAULTS = read_catalog(SOURCE / "lang" / "en.json")
ENGLISH = merge_catalog(DEFAULTS, read_catalog(LANG / "en.json"))
MESSAGES = merge_catalog(ENGLISH, read_catalog(LANG / (CURRENT + ".json")))


def activate(code):
    global LANGUAGES, CURRENT, ENGLISH, MESSAGES
    choices = available(LANG)
    if code not in choices:
        raise ValueError(code)
    english = merge_catalog(DEFAULTS, read_catalog(LANG / "en.json"))
    messages = merge_catalog(english, read_catalog(LANG / (code + ".json")))
    LANGUAGES, CURRENT, ENGLISH, MESSAGES = choices, code, english, messages


def tr(key, *values):
    return MESSAGES[key].format(*values)
