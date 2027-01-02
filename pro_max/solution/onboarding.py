
# -*- coding: utf-8 -*-
"""一键方案 · 新手引导：术语表、收资清单模板、示例文件、上手步骤。"""
from __future__ import annotations

import os

__all__ = ["GLOSSARY", "STEPS", "glossary", "sample_files", "write_collect_template"]

GLOSSARY: list[dict[str, str]] = [
    {"term": "储能一体柜", "desc": "把电池簇、PCS（变流器）、BMS、消防、空调、箱体集成在一起的柜式设备（如 125kW/261.248kWh）。"},
    {"term": "kW / kWh", "desc": "kW 是功率（充放快慢），kWh 是容量（能装多少电）。125kW/261kWh ≈ 满功率可充放约 2 小时。"},
    {"term": "SOC", "desc": "电池荷电状态（剩余电量百分比）；DOD 是放电深度，如 0.95 表示可用 95% 的容量。"},
    {"term": "充放循环", "desc": "一次「充满再放完」叫一次等效循环；如 2.5 次/日表示每天等效 2.5 个满充满放。"},
    {"term": "峰谷价差", "desc": "高峰电价与低谷电价之差；储能低买高卖赚差价的基础。"},
    {"term": "尖峰/峰/平/谷/深谷", "desc": "分时电价的五个档位；通常谷段充电、尖峰/峰段放电。"},
    {"term": "需量 / 需量电费", "desc": "按最大需量（kW）计收的基本电费，如 40 元/kW·月；储能削峰可降低需量电费。"},
    {"term": "EPC", "desc": "工程总承包：设备 + 设计 + 施工 + 调试的总价；本方案默认 0.71 元/Wh。"},
    {"term": "NPV / IRR", "desc": "净现值（把未来钱折现到今天）与内部收益率（年化回报率），资方看这两个指标。"},
    {"term": "LCOS", "desc": "平准化储能成本（元/kWh）：把投资+运维摊到全生命周期放电量上。"},
    {"term": "回收期", "desc": "累计收益覆盖投资所需年数；分静态（不折现）与动态（折现）。"},
    {"term": "EMC", "desc": "合同能源管理：投资方出资建储能，与业主按比例分享收益。"},
    {"term": "反送 / 防逆流", "desc": "用户侧电向电网倒送叫反送；不允许反送时需装防逆流装置。"},
    {"term": "变压器容量", "desc": "kVA；储能充电会增加负载，需确认变压器不超载（一般看 90% 负载）。"},
]

STEPS: list[str] = [
    "1. 准备三样东西：最近 12 个月电费单（PDF 或「月度电费汇总」xlsx）、近 12 个月 15 分钟负荷 xlsx、项目名称。",
    "2. 没有文件？先点「下载收资模板」给客户填；或点「载入示例数据」体验一遍。",
    "3. 选好电费单与负荷文件 →「开始分析」：程序识别户号/电量/需量/负荷曲线，并给出候选配置。",
    "4. 在候选表里点一行选台数（★ 是推荐）→ 需要的话展开「假设与接入条件」改 EPC/折现率/年限/变压器容量等。",
    "5. 点「生成方案」：得到 PPTX / 收益测算 xlsx（含现金流、敏感性、数据校核）/ 工程量清单 / 技术协议 / HTML 报告 / 曲线 / 项目 JSON。",
]


def glossary() -> list[dict[str, str]]:
    return [dict(item) for item in GLOSSARY]


def sample_files() -> dict[str, str]:
    """仓库自带的联星示例夹具路径（bill PDF / 负荷 xlsx / 电费汇总 xlsx）。"""
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    fix = os.path.join(root, "tests", "fixtures", "solution")
    return {
        "bill": os.path.join(fix, "bill.pdf"),
        "billSummary": os.path.join(fix, "bill_summary.xlsx"),
        "load": os.path.join(fix, "load.xlsx"),
    }


def write_collect_template(path: str) -> str:
    """生成《储能项目收资清单模板》xlsx（基本信息 / 电费与负荷 / 现场条件）。"""
    import openpyxl
    from openpyxl.styles import Font

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "基本信息"
    ws.append(["字段", "填写", "说明"])
    for c in ws[1]:
        c.font = Font(bold=True)
    for row in (
        ("项目名称", "", "如：XX 工业园储能项目"),
        ("用电户号", "", "电费单上的户号"),
        ("用电户名", "", "与电费单一致"),
        ("省份", "", "用于套用省收益模型（福建有模板；其他省按分时电价推导）"),
        ("用电类别", "", "如：大工业用电"),
        ("电压等级", "", "如：交流 10kV"),
    ):
        ws.append(list(row))

    ws2 = wb.create_sheet("电费与负荷")
    ws2.append(["资料", "要求", "是否提供", "备注"])
    for c in ws2[1]:
        c.font = Font(bold=True)
    for row4 in (
        ("最近 12 个月电费单", "PDF（带书签）或「月度电费汇总」xlsx", "", "包含户号/户名/电量/电费/需量/分时比例"),
        ("近 12 个月负荷数据", "xlsx：时间 + 有功功率 列；或 日期 × 时刻 宽表", "", "15 分钟粒度，至少 1 个月"),
        ("光伏数据（如有）", "xlsx：时间 + 发电功率", "", "光储联合时提供"),
    ):
        ws2.append(list(row4))

    ws3 = wb.create_sheet("现场条件")
    ws3.append(["字段", "填写", "单位", "说明"])
    for c in ws3[1]:
        c.font = Font(bold=True)
    for row4 in (
        ("transformer_capacity_kva", "", "kVA", "变压器额定容量（用于校核需量 ≤ 90% 容量）"),
        ("area_m2", "", "㎡", "可用设备场地面积（按 2 ㎡/台估算）"),
        ("fire_distance_m", "", "m", "储能系统与建筑/其他设备的防火间距（≥3m 或设防火墙）"),
        ("export_allowed", "", "是/否", "是否允许余电反送（否则需防逆流）"),
        ("breaker_spare", "", "是/否", "并网柜/配电柜是否有可用开关间隔"),
        ("ground_resistance", "", "Ω", "接地电阻（≤4Ω）"),
        ("cable_length_m", "", "m", "并网点电缆路径长度（估）"),
    ):
        ws3.append(list(row4))

    for sheet in (ws, ws2, ws3):
        for col, w in (("A", 28), ("B", 30), ("C", 16), ("D", 50)):
            sheet.column_dimensions[col].width = w
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path
