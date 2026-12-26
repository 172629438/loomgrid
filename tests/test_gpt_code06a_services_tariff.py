# -*- coding: utf-8 -*-
"""GPT 写代码批 6a（services：tou / config / tariff_ledger / timeline）落地后的锁测 —— 2026-12-26。

SRV-01 备份恢复跳过结构异常的备份 /
SRV-02 无版本号的历史配置必须进入迁移链 /
SRV-03 save() 前做 Schema 校验、坏配置不落盘 /
SRV-04 timeline 校验失败不留下半改的输入 /
SRV-05 并发数脏值不崩、回退默认 /
SRV-06 跨午夜区间：非法端点报错、零长度片段剔除 /
SRV-07 stale() 接受 datetime / 非法 today 保守判 stale。
"""
from __future__ import annotations

import datetime
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


@pytest.fixture()
def temp_config(tmp_path, monkeypatch):
    from services.config import Config

    monkeypatch.setattr(Config, 'FILE', str(tmp_path / 'cfg.json'))
    monkeypatch.setattr(Config, 'BACKUP_DIR', str(tmp_path / 'bk'))
    return Config


def test_srv01_restore_skips_invalid_backup(temp_config, tmp_path):
    Config = temp_config
    # 主配置存在但结构非法 → 走备份恢复
    (tmp_path / 'cfg.json').write_text('[]', encoding='utf-8')
    bk = tmp_path / 'bk'
    bk.mkdir()
    (bk / 'config_20261105_120000_000001.json').write_text('[]', encoding='utf-8')
    good = {'config_version': 14, 'price_strategies': {}, 'app_settings': {}}
    (bk / 'config_20261104_120000_000001.json').write_text(
        json.dumps(good), encoding='utf-8')
    c = Config()
    assert c.restored_from_backup is True
    assert c.cfg.get('config_version') == 14


def test_srv02_unversioned_legacy_config_is_migrated(temp_config, tmp_path):
    Config = temp_config
    legacy = {
        'price_strategies': {
            '江苏旧策略': {'1': [{'start': 0, 'end': 6, 'type': 'charge'}]},
        },
        'active_strategy': '江苏旧策略',
    }
    (tmp_path / 'cfg.json').write_text(json.dumps(legacy, ensure_ascii=False), encoding='utf-8')
    c = Config()
    assert c.cfg['config_version'] == Config.CONFIG_VERSION
    strat = c.cfg['price_strategies'].get('江苏旧策略', {})
    assert 'groups' in strat, '无版本号旧策略应被迁移成 groups 结构'
    assert c.cfg.get('active_province') == '江苏旧策略'


def test_srv03_save_rejects_invalid_schema(temp_config, tmp_path):
    Config = temp_config
    c = Config()
    cfg_path = tmp_path / 'cfg.json'
    before = cfg_path.read_bytes() if cfg_path.exists() else None
    c.cfg['app_settings'] = None
    assert c.save() is False
    after = cfg_path.read_bytes() if cfg_path.exists() else None
    assert after == before


def test_srv05_worker_count_dirty_value_falls_back(temp_config):
    Config = temp_config
    c = Config()
    c.cfg['app_settings']['scan_workers'] = 'abc'
    n = c.get_scan_workers()
    assert isinstance(n, int) and 1 <= n <= 8
    c.cfg['app_settings']['scan_workers'] = 999
    assert c.get_scan_workers() == 8


def test_srv04_timeline_invalid_input_no_partial_mutation():
    from services.timeline import unify_time_resolution

    md = {
        '2026-07': {'load_array': [[1.0, 2.0, 3.0]], 'time_labels': ['01:00', '02:00', '03:00']},
        '2026-08': {'load_array': [[1.0, 1.0]], 'time_labels': ['00:00', '00:00']},
    }
    with pytest.raises(ValueError):
        unify_time_resolution(md, timestamp_position='end')
    assert md['2026-07']['time_labels'] == ['01:00', '02:00', '03:00']


def test_srv06_merge_intervals_rejects_invalid_and_drops_zero():
    from services.tou import _merge_intervals

    assert _merge_intervals([(24.0, 0.0)]) == []
    with pytest.raises(ValueError):
        _merge_intervals([(0.0, 25.0)])
    with pytest.raises(ValueError):
        _merge_intervals([(True, 3.0)])
    # 正常跨午夜仍拆成两段再合回跨午夜形式 (22, 6)
    assert _merge_intervals([(22.0, 6.0)]) == [(22.0, 6.0)]


def test_srv07_stale_accepts_datetime():
    from services.tariff_ledger import stale

    assert stale('江苏', today=datetime.datetime(2026, 1, 1)) in (True, False)
    assert stale('江苏', today='not-a-date') is True
