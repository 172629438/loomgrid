# -*- coding: utf-8 -*-
"""Pro Max 映射历史存储（F-MAP-01：对齐 Pro 的 LocalMappingConfig 语义）。

MappingSession 的 cfg 需要 recommend / last_map / set_last_map / add_map 四个方法。
Pro Max 的 AppBridge._mappings 只有「本次会话内 文件→映射」；这里用 QSettings 补持久层。
"""
from __future__ import annotations

import fnmatch
import json
import os

from PySide6.QtCore import QSettings


class LocalMappingMemory:
    def __init__(self, settings=None):
        self.settings = settings or QSettings("LoomGrid", "LoomGridProMax")

    def _read(self, key, default):
        raw = self.settings.value(key, "")
        if not raw:
            return default
        try:
            return json.loads(str(raw))
        except (TypeError, ValueError):
            return default

    def _write(self, key, value):
        self.settings.setValue(key, json.dumps(value, ensure_ascii=False))
        self.settings.sync()
        return self.settings.status() == QSettings.Status.NoError

    def last_map(self):
        return self._read("mapping/last", None)

    def set_last_map(self, value):
        return self._write("mapping/last", value)

    def add_map(self, pattern, sheet, value):
        records = self._read("mapping/records", []) or []
        records = [r for r in records if not (r.get("pattern") == pattern and r.get("sheet") == sheet)]
        records.append({"pattern": pattern, "sheet": sheet, "mapping": value})
        return self._write("mapping/records", records)

    def recommend(self, fp, sheet, columns):
        records = self._read("mapping/records", []) or []
        name = os.path.basename(fp)
        for record in reversed(records):
            if record.get("sheet") != sheet:
                continue
            if fnmatch.fnmatch(name, record.get("pattern", "")):
                return record.get("mapping")
        return None
