"""预览服务注册。

不在此模块重新实现任何算法。
具体函数由已有算法模块或其薄适配层传入。
"""

from __future__ import annotations

from pro_max.model.preview_jobs import ultra_render_adapter


def preview_services(
    *,
    fit_names=None,
    fit_guides=None,
    constants=None,
    process_render=None,
    parse_title=None,
    default_title=None,
    day_type=None,
    parse_date=None,
    holiday_available=None,
    clean_mad=None,
    demand=None,
    resample=None,
    vector=None,
    provinces=None,
    price_periods=None,
    commit_overrides=None,
    professional=None,
    strategy_manager=None,
    fusion=None,
    desensitize=None,
    auto_k_supported=False,
):
    services = {}

    if fit_names is not None:
        services["preview_fit_names"] = dict(fit_names)

    if fit_guides is not None:
        services["preview_fit_guides"] = dict(fit_guides)

    if constants is not None:
        services["preview_constants"] = dict(constants)

    registered = {
        "preview_parse_title": parse_title,
        "preview_day_type": day_type,
        "preview_parse_date": parse_date,
        "preview_holiday_available": holiday_available,
        "preview_clean_mad": clean_mad,
        "preview_demand": demand,
        "preview_resample": resample,
        "preview_vector": vector,
        "preview_provinces": provinces,
        "price_periods": price_periods,
        "preview_commit_overrides": commit_overrides,
        "preview_professional": professional,
        "preview_strategy_manager": strategy_manager,
        "preview_fusion": fusion,
        "preview_desensitize": desensitize,
    }

    for name, fn in registered.items():
        if fn is not None:
            if not callable(fn):
                raise TypeError(f"{name} 必须是可调用对象")

            services[name] = fn

    render_functions = (
        process_render,
        parse_title,
        default_title,
        day_type,
    )

    if process_render is not None:
        if not all(callable(fn) for fn in render_functions):
            raise ValueError(
                "完整预览渲染必须提供 process_render、"
                "parse_title、default_title 和 day_type"
            )

        services["preview_render_full"] = ultra_render_adapter(
            process_render,
            parse_title,
            default_title,
            day_type,
        )

    services["preview_auto_k_supported"] = bool(
        auto_k_supported
    )

    return services


def curve_fit_metadata():
    """读取已有 curve_fit 模块中保留的原算法注册表。

    如果迁移后的注册表已经改名，返回空字典，
    由启动层显式传入实际注册表。
    """
    from pro_max.analysis import curve_fit

    result = {}

    names = getattr(
        curve_fit,
        "FIT_ALGORITHM_NAMES",
        None,
    )

    guides = getattr(
        curve_fit,
        "FIT_ALGORITHM_GUIDE",
        None,
    )

    if names is not None:
        result["preview_fit_names"] = dict(names)

    if guides is not None:
        result["preview_fit_guides"] = dict(guides)

    return result
