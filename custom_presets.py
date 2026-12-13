"""Personal prompt cards for the desktop workspace."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock

PATH = Path(__file__).with_name('custom-presets.json')
LOCK = RLock()


def read():
    try:
        data = json.loads(PATH.read_text('utf8'))
        if not isinstance(data, dict) or not all(
            isinstance(entries, dict) and all(isinstance(s, str) and s.strip()
            for pair in entries.items() for s in pair) for entries in data.values()
        ):
            raise ValueError()
        return data
    except FileNotFoundError:
        return {}
    except ValueError:
        raise ValueError('请先备份并检查 custom-presets.json，原文件未修改。') from None


def change(base, key, old, name, words, delete=False):
    with LOCK:
        data = read()
        items = data.setdefault(key, {})
        if key not in base or (old and old not in items) or (delete and not old):
            raise ValueError('预设已变化，请重新打开工作台。')
        if old:
            del items[old]
        if not delete:
            name, words = name.strip(), words.strip()
            if not 1 <= len(name) <= 32 or ' · ' in name or not 1 <= len(words) <= 800:
                raise ValueError('请填写名称（最多 32 字，避开分隔符）及描述（最多 800 字）。')
            if name.casefold() in {s.casefold() for s in (*items, *base[key], '不使用',
                    '__proto__', 'constructor', 'prototype')}:
                raise ValueError('名称已使用或保留，请换个名字。')
            items[name] = words
        with NamedTemporaryFile('w', encoding='utf8', dir=PATH.parent, delete=False,
                                prefix=PATH.name, suffix='.tmp') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(f.name, PATH)
        return data
