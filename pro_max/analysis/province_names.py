"""省份名规范化：把 UI/配置里的展示名映射到 `tariff_data` 的规范键。

UI 省份名单来自 `services.tou.PROVINCE_TOU`（如 “浙江省”“上海市”“冀北”
“河北南网”“内蒙古（蒙西）”“内蒙古（蒙东）”），而 `pro_max.analysis.tariff_data`
的键是短名（“浙江”“上海”“河北”“蒙西”“蒙东”）。所有电价查询都必须先经过
本模块的 canonical 解析，禁止各层直接 `.get(省名)`。

规则：精确命中优先（见 tariff.py 的查找顺序），未命中时按别名表 + 去行政后缀
归一。别名表只收录语义明确的一一映射：冀北 / 河北南网 → 河北，
内蒙古（蒙西）→ 蒙西，内蒙古（蒙东）→ 蒙东。
不把含义模糊的 “内蒙古自治区” 猜成蒙西或蒙东。
"""

from __future__ import annotations


TARIFF_PROVINCE_ALIASES = {
    "冀北": "河北",
    "河北南网": "河北",
    "内蒙古（蒙西）": "蒙西",
    "内蒙古（蒙东）": "蒙东",
    "内蒙古(蒙西)": "蒙西",
    "内蒙古(蒙东)": "蒙东",
    "内蒙古蒙西": "蒙西",
    "内蒙古蒙东": "蒙东",
    "广西壮族自治区": "广西",
    "宁夏回族自治区": "宁夏",
    "新疆维吾尔自治区": "新疆",
    "西藏自治区": "西藏",
}

_ADMIN_SUFFIXES = (
    "壮族自治区",
    "回族自治区",
    "维吾尔自治区",
    "特别行政区",
    "自治区",
    "省",
    "市",
)


def _strip_admin_suffix(text: str) -> str:
    for suffix in _ADMIN_SUFFIXES:
        if text.endswith(suffix) and len(text) > len(suffix):
            return text[: -len(suffix)]
    return text


def canonical_tariff_name(province) -> str:
    """返回 tariff_data 口径的省份规范名；未知名称原样（去空白/统一括号）返回。"""
    text = str(province or "").strip().replace(" ", "").replace("\u3000", "")
    if not text:
        return ""

    text = text.replace("（", "(").replace("）", ")")

    if text in TARIFF_PROVINCE_ALIASES:
        return TARIFF_PROVINCE_ALIASES[text]

    stripped = _strip_admin_suffix(text)
    if stripped in TARIFF_PROVINCE_ALIASES:
        return TARIFF_PROVINCE_ALIASES[stripped]
    if stripped in ("内蒙古",):
        # 蒙西/蒙东是两套电价，通用称呼不猜测。
        return text
    return stripped or text


__all__ = ["TARIFF_PROVINCE_ALIASES", "canonical_tariff_name"]
