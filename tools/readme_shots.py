# -*- coding: utf-8 -*-
"""README / docs 首屏截图（当前 1.0 Beta UI）。

用法（真窗口 + 175% 缩放，得到 ~1960 宽的实拍图）：
    set QT_QPA_PLATFORM=windows & set QT_SCALE_FACTOR=1.75
    python tools/readme_shots.py pro      # pro-main / pro-mapping / pro-preview / pro-done
    python tools/readme_shots.py promax   # promax-professional

Pro 的输入用 landing 目录里的 wide_96.xlsx（fx.make_wide(tmp) 生成后拷过去），
输出写进同一 landing 目录的 输出/，避免截图里出现 Temp 随机路径。
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tests'))

LAND = r'D:\DSwork\负荷数据样例\_landing_shots'
UA_DIR = os.path.join(ROOT, 'build_release', 'readme_shots')


def shot_pro(app, out_dir):
    from ui_review_shots import Shooter, _click_text, _fixtures
    from e2e_pro import EngineBundle

    os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='lg_readme_pro_')
    from services import config as _cfgmod
    _cfgmod.Config.FILE = os.path.join(tmp, 'column_mapping_config.json')
    _cfgmod.Config.BACKUP_DIR = os.path.join(tmp, 'config_backups')

    fx = _fixtures()
    case = fx.make_wide(tmp)
    mapping = case['mapping']
    os.makedirs(LAND, exist_ok=True)
    xlsx = os.path.join(LAND, 'wide_96.xlsx')
    shutil.copyfile(case['path'], xlsx)
    outdir = os.path.join(LAND, '输出')
    os.makedirs(outdir, exist_ok=True)

    sh = Shooter(app, out_dir)
    bundle = EngineBundle()
    bridge = bundle.bridge
    root = bundle.engine.rootObjects()[0]
    sh.pump(40)

    req = {'token': None, 'kind': None, 'payload': None}

    def on_dialog(token, kind, payload):
        req['token'], req['kind'], req['payload'] = token, kind, payload

    bridge.dialogRequested.connect(on_dialog)
    bridge.addFiles([xlsx])
    bridge.startWithOutput(outdir)

    done_mapping = done_preview = done_confirm = False
    t0 = time.time()
    while time.time() - t0 < 240:
        app.processEvents()
        st = bridge.state
        if st == 'mapping' and not done_mapping and req['kind'] == 'mapping':
            dlg = _find_child(root, 'MappingDialog')
            if dlg is not None:
                sh.pump(40)
                sh.save_window(root, 'pro-mapping.png', '配置字段映射（自动识别）')
                sheets = req['payload'].get('sheets') or ['Sheet1']
                bridge.answer(req['token'], {
                    'mapping': dict(mapping), 'sheet': sheets[0],
                    'apply_all_sheets': True, 'apply_all_files': False,
                })
                done_mapping = True
        if st == 'preview' and not done_preview:
            w = sh.find_top('负荷曲线预览与设置')
            if w is not None and bridge.preview.active:
                sh.pump(40)
                sh.save_window(w, 'pro-preview.png', '负荷曲线预览')
                done_preview = True
                if not _click_text(w, '生成图表'):
                    bridge.preview.finish(True)
        if st == 'confirm' and not done_confirm and bundle.export_confirm.totalCount > 0:
            w = sh.find_top('生成确认清单')
            if w is not None:
                sh.pump(30)
                sh.save_window(w, 'pro-confirm.png', '导出确认清单')
                done_confirm = True
                if not _click_text(w, '确定生成'):
                    from PySide6.QtCore import QMetaObject
                    QMetaObject.invokeMethod(w, 'acceptGeneration')
        if st in ('done', 'failed', 'cancelled'):
            break
        time.sleep(0.03)

    sh.pump(40)
    nd = None
    for o in root.findChildren(__import__('PySide6.QtCore', fromlist=['QObject']).QObject):
        try:
            if o.property('visible') is True and str(o.property('title') or '') == '生成完成':
                nd = o
                break
        except Exception:
            continue
    if nd is not None:
        sh.save_window(root, 'pro-done.png', '生成完成')
        for o in nd.findChildren(__import__('PySide6.QtCore', fromlist=['QObject']).QObject):
            try:
                if o.property('text') == '关闭' and o.property('visible') is True:
                    from PySide6.QtCore import QPointF, Qt
                    from PySide6.QtTest import QTest
                    p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                    QTest.mouseClick(root, Qt.MouseButton.LeftButton,
                                     Qt.KeyboardModifier.NoModifier, p.toPoint())
                    break
            except Exception:
                continue
        sh.pump(30)
    sh.save_window(root, 'pro-main.png', '主工作台（完成态）')

    print('state after:', bridge.state)
    try:
        bundle.close()
    except Exception:
        pass
    return sh.manifest


def _find_child(root, cls_sub):
    from PySide6.QtCore import QObject
    for o in root.findChildren(QObject):
        try:
            if o.property('visible') is True and cls_sub in o.metaObject().className():
                return o
        except Exception:
            continue
    return None


def shot_promax(app, out_dir):
    import ui_review_shots_promax as upm
    tmp_out = os.path.join(UA_DIR, '_promax_all')
    os.makedirs(tmp_out, exist_ok=True)
    upm.run(app, tmp_out, 'deep', False, None)
    src = os.path.join(tmp_out, 'pro_max_04_professional.png')
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, 'promax-professional.png')
    shutil.copyfile(src, dst)
    print('copied', dst)
    return []


def main(argv):
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])
    which = argv[1] if len(argv) > 1 else 'pro'
    if which == 'pro':
        m = shot_pro(app, UA_DIR)
        print('pro shots:', len(m))
    elif which == 'promax':
        shot_promax(app, UA_DIR)
    else:
        print('usage: readme_shots.py [pro|promax]')
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))