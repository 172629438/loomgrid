"""Ultra v3.2.10 典型日拟合、聚类及评价。

矩阵约定：
    load_array.shape == (n_days, n_points)

传统拟合：
    _compute_fits(x, y, types) 对 y 的 axis=0 均值拟合。
"""

from __future__ import annotations

import logging
import re

import numpy as np


log = logging.getLogger(__name__)


FIT_ALGORITHM_NAMES = {
    "none": "不使用拟合",
    "percentile": "分位数包络 (P90)",
    "kmedoids": "K-medoids 聚类",
    "gmm": "高斯混合模型 (GMM)",
    "svd": "SVD 分解重构",
    "dtw_kmedoids": "DTW + K-medoids",
    "ahc_dtw": "层次聚类 + DTW",
}

FIT_ALGORITHM_GUIDE = {
    "none": "",
    "percentile": (
        "🎯 适用: 保守容量规划 / 首轮快速评估\n"
        "📊 原理: 取每天同一时刻的 P50(中位数)和 P90(上包络),不做任何平滑\n"
        "✅ 优势: 零假设,峰谷原样保留;P90 天然对应\"覆盖90%天数\"\n"
        "⚠️ 注意: 样本<5天时不稳定;拼接曲线可能非真实日"
    ),
    "kmedoids": (
        "🎯 适用: 区分工作日/周末模式 / 发现多类用电规律\n"
        "📊 原理: 聚类后选真实日作为每类代表,峰谷不丢失\n"
        "✅ 优势: 质心是真实存在的日曲线,可追溯原数据\n"
        "⚠️ 注意: 需>=9天数据(每簇>=3天);k太大会过拟合"
    ),
    "gmm": (
        "🎯 适用: 期望值容量规划 / 软分类场景(一天的负荷可能60%像工作日,40%像周末)\n"
        "📊 原理: 高斯混合模型EM迭代,每个分量输出均值曲线+权重\n"
        "✅ 优势: 概率框架,可做加权期望容量;学术界储能配置验证有效\n"
        "⚠️ 注意: 需>=15天数据;参数多,小样本极易过拟合"
    ),
    "svd": (
        "🎯 适用: 探索性分析 / 想知道数据有几种主要变异模式\n"
        "📊 原理: 奇异值分解,前k个主成分重构典型曲线\n"
        "✅ 优势: 不需预设簇数;自动提取方差最大的模式\n"
        "⚠️ 注意: 成分>天数/2会拟合噪声;结果解释性不如聚类"
    ),
    "dtw_kmedoids": (
        "🎯 适用: 峰谷时间偏移场景(如周末晚高峰推迟1~2小时)\n"
        "📊 原理: DTW对齐时间轴后再K-medoids聚类\n"
        "✅ 优势: 对峰谷横移不敏感;识别形状相似但时间偏差的曲线\n"
        "⚠️ 注意: 计算量大(O(n2));大数据集建议先用K-medoids验证"
    ),
    "ahc_dtw": (
        "🎯 适用: 初次分析不确定簇数 / 需要更稳定的聚类结果\n"
        "📊 原理: 凝聚层次聚类+DTW距离,自底向上合并\n"
        "✅ 优势: 无随机初始化,结果可复现;学术验证优于K-medoids\n"
        "⚠️ 注意: 需>=9天数据;计算量比K-medoids大"
    ),
}

_COLORS_3 = ("#4A7FB5", "#C8815A", "#5A9E6F")
_COLORS_5 = (*_COLORS_3, "#9B6FB5", "#5A9EB5")

FIT_ALGORITHM_COLORS = {
    "percentile": _COLORS_3,
    "kmedoids": _COLORS_5,
    "gmm": _COLORS_5,
    "svd": _COLORS_3,
    "dtw_kmedoids": _COLORS_5,
}

MIN_DAYS_CLUSTER = 9
MIN_DAYS_GMM = 15
MIN_DAYS_PERCENTILE = 5


def _compute_fits(x, y, types):
    """传统多项式、移动平均、高斯平滑和样条拟合。"""
    x = np.asarray(x)
    y = np.asarray(y)

    res = {}
    avg = np.nanmean(y, axis=0)
    n = y.shape[1]

    try:
        from scipy import interpolate, ndimage
    except ImportError:
        interpolate = None
        ndimage = None

    for key, degree, label in (
        ("poly2", 2, "二次拟合"),
        ("poly3", 3, "三次拟合"),
    ):
        if key not in types or n < degree + 1:
            continue

        valid = ~np.isnan(avg)

        if valid.sum() < degree + 1:
            continue

        try:
            coef = np.polyfit(x[valid], avg[valid], degree)
            res[key] = (np.poly1d(coef)(x), label)
        except Exception as exc:
            log.debug("%s不可用: %s", label, exc)

    # 保留 Ultra 旧联动口径，不单独依据 moving_avg 启用。
    if ("poly2" in types or "poly3" in types) and n >= 5:
        window = min(5, n // 4)

        if window >= 2:
            res["moving_avg"] = (
                np.convolve(
                    avg,
                    np.ones(window) / window,
                    mode="same",
                ),
                f"移动平均({window})",
            )

    if "gaussian" in types and ndimage is not None:
        try:
            res["gaussian"] = (
                ndimage.gaussian_filter1d(avg, 1.0),
                "高斯平滑",
            )
        except Exception as exc:
            log.debug("高斯平滑不可用: %s", exc)

    if "spline" in types and interpolate is not None and n >= 4:
        valid = ~np.isnan(avg)

        if valid.sum() >= 4:
            try:
                tck = interpolate.splrep(
                    x[valid],
                    avg[valid],
                    s=len(x) * 0.1,
                )

                res["spline"] = (
                    interpolate.splev(x, tck),
                    "样条插值",
                )
            except Exception as exc:
                log.debug("样条插值不可用: %s", exc)

    return res


def _fit_percentile_envelope(load_array, percentile=90.0):
    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2 or arr.shape[0] < 2:
        return []

    p50 = np.nanpercentile(arr, 50, axis=0)
    results = [(p50, "P50 中位数日")]

    if percentile != 50:
        env = np.nanpercentile(arr, percentile, axis=0)
        results.append((env, f"P{int(percentile)} 上包络"))

    return results


def _euclidean_distance_matrix(arr):
    """保持 Ultra 的逐行 nansum 欧氏距离定义。"""
    n = len(arr)
    distances = np.zeros((n, n))

    for i in range(n):
        diff = arr[i] - arr
        distances[i] = np.sqrt(np.nansum(diff * diff, axis=1))

    return distances


def _nearest_curve_labels(arr, curves):
    centers = np.asarray([curve for curve, _ in curves])

    return np.argmin(
        np.asarray(
            [
                np.nansum((arr - center) ** 2, axis=1)
                for center in centers
            ]
        ).T,
        axis=1,
    )


def _medoids_from_distances(
    arr,
    distances,
    k,
    max_iter,
    random_state,
    prefix,
):
    """供欧氏 K-medoids 和 DTW-KM 共用原始更新逻辑。"""
    n_days = len(arr)
    rng = np.random.RandomState(random_state)

    medoids = rng.choice(
        n_days,
        size=k,
        replace=False,
    ).tolist()

    best_cost = np.inf
    best_medoids = medoids[:]
    best_labels = None

    for _ in range(max_iter):
        labels = np.argmin(distances[:, medoids], axis=1)
        new_medoids = []

        for ci in range(k):
            members = np.where(labels == ci)[0]

            if len(members) == 0:
                all_md = distances[:, medoids].sum(axis=1)
                new_medoids.append(int(np.argmax(all_md)))
            else:
                intra = distances[members][:, members].sum(axis=1)
                best_local = members[np.argmin(intra)]
                new_medoids.append(int(best_local))

        new_distances = distances[:, new_medoids]
        new_labels = np.argmin(new_distances, axis=1)

        cost = np.sum(
            new_distances[np.arange(n_days), new_labels]
        )

        if cost < best_cost:
            best_cost = cost
            best_medoids = new_medoids[:]
            best_labels = new_labels

        if set(new_medoids) == set(medoids):
            break

        medoids = new_medoids

    if best_labels is not None:
        sizes = [
            (best_labels == ci).sum()
            for ci in range(k)
        ]

        order = sorted(
            range(k),
            key=lambda ci: sizes[ci],
            reverse=True,
        )
    else:
        sizes = [1] * k
        order = range(k)

    results = []

    for rank, ci in enumerate(order):
        curve = arr[best_medoids[ci]]
        n_members = sizes[ci]

        results.append(
            (curve, f"{prefix} 簇{rank + 1} ({n_members}天)")
        )

    return results


def _fit_kmedoids(
    load_array,
    k=3,
    max_iter=100,
    random_state=42,
):
    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2 or arr.shape[0] < 2:
        return []

    k = min(k, len(arr))

    if k < 1:
        return []

    distances = _euclidean_distance_matrix(arr)

    return _medoids_from_distances(
        arr,
        distances,
        k,
        max_iter,
        random_state,
        "K-medoids",
    )


def _fit_gmm(
    load_array,
    k=3,
    max_iter=100,
    random_state=42,
    reg_covar=1e-6,
):
    """NumPy EM，使用对角协方差与 Ultra 原初始化顺序。"""
    arr = np.array(load_array, dtype=np.float64, copy=True)

    if arr.ndim != 2 or arr.shape[0] < 2:
        return []

    n_days, n_points = arr.shape
    k = min(k, n_days)

    if k < 2:
        return [(np.nanmean(arr, axis=0), "GMM 均值")]

    # v3.2.31fix: NaN 填充必须在 k-means++ 初始化之前（原在其后：RNG 抽中
    # 全 NaN 行时 probs 全 0 → ValueError，且是否报错取决于随机种子）。
    nan_rows = np.all(np.isnan(arr), axis=1)

    if nan_rows.any():
        col_means = np.nanmean(arr, axis=0)
        arr[nan_rows] = col_means

        log.debug(
            "GMM: %d 个全 NaN 行已用列均值填充",
            nan_rows.sum(),
        )

    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)

    rng = np.random.RandomState(random_state)

    means = np.zeros((k, n_points))
    means[0] = arr[rng.randint(n_days)].copy()

    for ci in range(1, k):
        dists = np.min(
            [
                np.nansum((arr - means[j]) ** 2, axis=1)
                for j in range(ci)
            ],
            axis=0,
        )
        total = float(dists.sum())

        if total <= 1e-12:
            # 常量/重复日：距离全 0，均匀挑一个尚未作为中心的点。
            unused = [
                idx for idx in range(n_days)
                if not any(np.allclose(arr[idx], means[j]) for j in range(ci))
            ]
            pick = unused[0] if unused else int(rng.randint(n_days))
            means[ci] = arr[pick].copy()
        else:
            means[ci] = arr[
                rng.choice(n_days, p=dists / total)
            ].copy()

    weights = np.ones(k) / k

    vars_diag = (
        np.ones((k, n_points))
        * max(np.nanvar(arr), 1.0)
        * 0.5
        + reg_covar
    )

    resp = np.zeros((n_days, k))

    for _ in range(max_iter):
        for ci in range(k):
            diff = arr - means[ci]

            log_prob = -0.5 * np.nansum(
                diff * diff / (vars_diag[ci] + 1e-16),
                axis=1,
            )

            log_prob -= 0.5 * np.nansum(
                np.log(
                    2 * np.pi * (vars_diag[ci] + 1e-16)
                )
            )

            log_prob += np.log(weights[ci] + 1e-16)
            resp[:, ci] = log_prob

        resp -= resp.max(axis=1, keepdims=True)
        resp = np.exp(resp)

        zero_rows = np.all(resp == 0, axis=1)

        if zero_rows.any():
            resp[zero_rows] = 1.0 / k

        resp /= resp.sum(axis=1, keepdims=True) + 1e-16

        nk = resp.sum(axis=0) + 1e-16
        weights = nk / n_days

        new_means = np.zeros_like(means)
        new_vars = np.zeros_like(vars_diag)
        mean_change = 0.0

        for ci in range(k):
            component_resp = resp[:, ci:ci + 1]

            new_means[ci] = (
                np.nansum(component_resp * arr, axis=0)
                / nk[ci]
            )

            diff = arr - new_means[ci]

            new_vars[ci] = (
                np.nansum(
                    component_resp * diff * diff,
                    axis=0,
                )
                / nk[ci]
                + reg_covar
            )

            mean_change = max(
                mean_change,
                np.max(np.abs(new_means[ci] - means[ci])),
            )

        means, vars_diag = new_means, new_vars

        if mean_change < 1e-6:
            break

    sorted_idx = np.argsort(-weights)

    return [
        (
            means[ci],
            f"GMM 分量{rank + 1} ({weights[ci]:.2%})",
        )
        for rank, ci in enumerate(sorted_idx)
    ]


def _equal_weights(curves):
    return [1.0 / len(curves)] * len(curves) if curves else []


def _gmm_component_weights_from_labels(load_array, curves):
    """兼容补全：从 GMM 展示标签提取分量百分比。"""
    if not curves:
        return []

    weights = []

    for _, label in curves:
        match = re.search(r"(\d+(?:\.\d+)?)\s*%", label)

        if match is None:
            return _equal_weights(curves)

        weights.append(float(match.group(1)) / 100.0)

    total = sum(weights)

    if total <= 0:
        return _equal_weights(curves)

    return [weight / total for weight in weights]


def _fit_svd_reconstruct(load_array, n_components=0.90):
    """SVD 主成分与重构均值曲线。"""
    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2 or arr.shape[0] < 2:
        return []

    n_days, n_points = arr.shape

    mean_curve = np.nanmean(arr, axis=0)
    centered = arr - mean_curve

    nan_mask = np.isnan(centered)
    col_means = np.nanmean(centered, axis=0)

    for j in range(n_points):
        col_nan = nan_mask[:, j]

        if col_nan.any():
            centered[col_nan, j] = (
                col_means[j] if not np.isnan(col_means[j]) else 0.0
            )

    u, singular, vt = np.linalg.svd(
        centered,
        full_matrices=False,
    )

    total_var = np.sum(singular ** 2)

    if isinstance(n_components, float) and 0 < n_components <= 1:
        var_ratio = np.cumsum(singular ** 2) / total_var
        n_comp = int(np.searchsorted(var_ratio, n_components) + 1)
        n_comp = max(1, min(n_comp, len(singular)))
    else:
        n_comp = max(1, min(int(n_components), len(singular)))

    pc1_curve = mean_curve + singular[0] / np.sqrt(n_days) * vt[0]
    var1 = singular[0] ** 2 / total_var * 100

    results = [
        (pc1_curve, f"SVD PC1 ({var1:.0f}%方差)")
    ]

    if n_comp > 1:
        recon = mean_curve + (
            u[:, :n_comp]
            @ np.diag(singular[:n_comp])
            @ vt[:n_comp, :]
        ).mean(axis=0)

        cum_var = (
            np.sum(singular[:n_comp] ** 2)
            / total_var
            * 100
        )

        results.append(
            (
                recon,
                f"SVD 重构({n_comp}成分, {cum_var:.0f}%方差)",
            )
        )

    return results


def _dtw_distance(s1, s2, window=None):
    """绝对差代价的动态时间规整距离。"""
    n, m = len(s1), len(s2)

    if window is None:
        window = max(n, m)

    window = max(window, abs(n - m))

    dtw = np.full((n + 1, m + 1), np.inf)
    dtw[0, 0] = 0

    for i in range(1, n + 1):
        j_start = max(1, i - window)
        j_end = min(m, i + window) + 1

        for j in range(j_start, j_end):
            cost = abs(s1[i - 1] - s2[j - 1])

            dtw[i, j] = cost + min(
                dtw[i - 1, j],
                dtw[i, j - 1],
                dtw[i - 1, j - 1],
            )

    return dtw[n, m]


def _dtw_distance_matrix(arr, window):
    n_days = len(arr)
    distances = np.zeros((n_days, n_days))

    for i in range(n_days):
        for j in range(i + 1, n_days):
            distance = _dtw_distance(
                arr[i],
                arr[j],
                window=window,
            )

            distances[i, j] = distance
            distances[j, i] = distance

    return distances


def _downsample_step(n_days):
    # 原版 201~399 天时 n_days // 200 == 1，
    # 会递归传回相同矩阵；此处仅修复不收敛问题。
    return max(2, n_days // 200)


def _fit_dtw_kmedoids(
    load_array,
    k=3,
    max_iter=100,
    random_state=42,
    window_ratio=0.1,
):
    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2 or arr.shape[0] < 2:
        return []

    n_days, n_points = arr.shape
    k = min(k, n_days)

    if k < 1:
        return []

    if n_days > 200:
        step = _downsample_step(n_days)
        sample = arr[::step]

        log.warning(
            "DTW-Kmedoids: %d 天数据量过大,已降采样至 %d 天",
            n_days,
            len(sample),
        )

        curves = _fit_dtw_kmedoids(
            sample,
            k,
            max_iter,
            random_state,
            window_ratio,
        )

        return [
            (curve, f"{label} (降采样 {step}:1)")
            for curve, label in curves
        ]

    window = max(1, int(n_points * window_ratio))
    distances = _dtw_distance_matrix(arr, window)

    return _medoids_from_distances(
        arr,
        distances,
        k,
        max_iter,
        random_state,
        "DTW-KM",
    )


def _greedy_ahc_labels(distances, k):
    """无 SciPy 时保留 Ultra 的平均距离贪心凝聚。"""
    n_days = len(distances)
    clusters = [[i] for i in range(n_days)]

    while len(clusters) > k:
        best_i = -1
        best_j = -1
        best_d = np.inf

        for a in range(len(clusters)):
            for b in range(a + 1, len(clusters)):
                distance = np.mean(
                    [
                        distances[i, j]
                        for i in clusters[a]
                        for j in clusters[b]
                    ]
                )

                if distance < best_d:
                    best_i, best_j, best_d = a, b, distance

        clusters[best_i].extend(clusters[best_j])
        clusters.pop(best_j)

    labels = np.zeros(n_days, dtype=int)

    for ci, cluster in enumerate(clusters):
        for idx in cluster:
            labels[idx] = ci

    return labels


def _fit_ahc_dtw(
    load_array,
    k=3,
    window_ratio=0.1,
    linkage="average",
):
    arr = np.array(
        load_array,
        dtype=np.float64,
        copy=True,
    )

    if arr.ndim != 2 or arr.shape[0] < 2:
        return []

    # Ultra 原算法：含 NaN 的整行替换为列均值曲线。
    nan_rows = np.any(np.isnan(arr), axis=1)

    if nan_rows.any():
        col_means = np.nanmean(arr, axis=0)
        col_means[np.isnan(col_means)] = 0.0
        arr[nan_rows] = col_means

        log.debug(
            "AHC-DTW: %d 个含 NaN 行已用列均值填充",
            nan_rows.sum(),
        )

    n_days, n_points = arr.shape
    k = min(k, n_days)

    if k < 1:
        return []

    if n_days > 200:
        step = _downsample_step(n_days)
        sample = arr[::step]

        log.warning(
            "AHC-DTW: %d 天数据量过大,已降采样至 %d 天",
            n_days,
            len(sample),
        )

        curves = _fit_ahc_dtw(
            sample,
            k,
            window_ratio,
            linkage,
        )

        return [
            (curve, f"{label} (降采样 {step}:1)")
            for curve, label in curves
        ]

    window = max(1, int(n_points * window_ratio))
    distances = _dtw_distance_matrix(arr, window)

    try:
        from scipy.cluster.hierarchy import fcluster
        from scipy.cluster.hierarchy import linkage as scipy_linkage

        condensed = distances[
            np.triu_indices(n_days, k=1)
        ]

        z = scipy_linkage(condensed, method=linkage)
        labels = fcluster(z, k, criterion="maxclust") - 1

    except ImportError:
        log.warning(
            "scipy 未安装,AHC-DTW 回退至贪心凝聚算法."
            "聚类结果可能与标准 linkage 有差异."
        )

        labels = _greedy_ahc_labels(distances, k)

    results = []

    for li in sorted(set(labels)):
        members = np.where(labels == li)[0]

        if not len(members):
            continue

        intra = distances[members][:, members].sum(axis=1)
        best_local = members[np.argmin(intra)]

        results.append(
            (
                len(members),
                arr[best_local],
                f"AHC-DTW 簇{li + 1} ({len(members)}天)",
            )
        )

    results.sort(key=lambda item: item[0], reverse=True)

    return [
        (curve, label)
        for _, curve, label in results
    ]


def _silhouette_score(load_array, labels):
    """Ultra 轮廓系数，单样本簇得分为 0。"""
    arr = np.asarray(load_array, dtype=np.float64)
    labels = np.asarray(labels)

    n = arr.shape[0]
    unique_labels = np.unique(labels)

    if len(unique_labels) < 2:
        return 0.0

    distances = _euclidean_distance_matrix(arr)
    scores = np.zeros(n)

    for i in range(n):
        li = labels[i]
        same_cluster = np.where(labels == li)[0]

        if len(same_cluster) <= 1:
            continue

        a_i = np.mean(
            distances[i, same_cluster[same_cluster != i]]
        )

        b_i = np.inf

        for other_label in unique_labels:
            if other_label == li:
                continue

            other_cluster = np.where(labels == other_label)[0]
            candidate = np.mean(distances[i, other_cluster])
            b_i = min(b_i, candidate)

        denominator = max(a_i, b_i)

        scores[i] = (
            (b_i - a_i) / denominator
            if denominator > 0
            else 0.0
        )

    return float(np.mean(scores))


def _davies_bouldin_index(load_array, labels):
    """Ultra Davies-Bouldin 指数。"""
    arr = np.asarray(load_array, dtype=np.float64)
    labels = np.asarray(labels)

    unique_labels = np.unique(labels)
    k = len(unique_labels)

    if k < 2:
        return 0.0

    centroids = np.array(
        [
            np.nanmean(arr[labels == li], axis=0)
            for li in unique_labels
        ]
    )

    intra_dists = np.zeros(k)

    for idx, li in enumerate(unique_labels):
        members = arr[labels == li]

        if len(members) <= 1:
            continue

        diff = members - centroids[idx]

        intra_dists[idx] = np.mean(
            np.sqrt(np.nansum(diff * diff, axis=1))
        )

    dbi = 0.0

    for i in range(k):
        max_ratio = 0.0

        for j in range(k):
            if i == j:
                continue

            centroid_dist = np.sqrt(
                np.nansum(
                    (centroids[i] - centroids[j]) ** 2
                )
            )

            # 保留旧版 i 簇离散度为 0 时不计比值的行为。
            if centroid_dist > 0 and intra_dists[i] > 0:
                ratio = (
                    intra_dists[i] + intra_dists[j]
                ) / centroid_dist

                max_ratio = max(max_ratio, ratio)

        dbi += max_ratio

    return float(dbi / k)


def _auto_select_k(
    load_array,
    max_k=8,
    algorithm="kmedoids",
    metric="silhouette",
):
    """扫描 k=2..min(max_k, n_days-1, 10)。"""
    arr = np.asarray(load_array, dtype=np.float64)
    n_days = arr.shape[0]

    max_k = min(max_k, n_days - 1, 10)

    if max_k < 2:
        return 2, {}

    best_k = 2
    best_score = -1.0 if metric == "silhouette" else 1e9
    scores = {}

    for k in range(2, max_k + 1):
        try:
            if algorithm == "kmedoids":
                curves = _fit_kmedoids(
                    arr,
                    k=k,
                    max_iter=50,
                )
            elif algorithm == "gmm":
                curves = _fit_gmm(
                    arr,
                    k=k,
                    max_iter=50,
                )
            else:
                continue

            if not curves:
                continue

            labels = _nearest_curve_labels(arr, curves)

            if metric == "silhouette":
                score = _silhouette_score(arr, labels)
                scores[k] = score

                if score > best_score:
                    best_score = score
                    best_k = k

            else:
                score = _davies_bouldin_index(arr, labels)
                scores[k] = score

                if score < best_score:
                    best_score = score
                    best_k = k

        except Exception as exc:
            log.debug(
                "自动选 k=%d 时算法失败: %s,跳过",
                k,
                exc,
            )

    return best_k, scores


def _fit_guardrails(algorithm, n_days, kwargs):
    """小样本告警及用户指定聚类数限制。"""
    # v3.2.31fix: 三个最少天数门槛改读高级模式参数（默认仍是 9 / 15 / 5）。
    from core.advanced_params import get_param
    min_days_cluster = int(get_param("CURVE_MIN_DAYS_CLUSTER"))
    min_days_gmm = int(get_param("CURVE_MIN_DAYS_GMM"))
    min_days_percentile = int(get_param("CURVE_MIN_DAYS_PERCENTILE"))
    warnings = []

    if n_days < 5:
        warnings.append(
            f"仅 {n_days} 天数据,拟合结果统计不可靠(建议 >= 10 天)"
        )

    if algorithm in ("kmedoids", "dtw_kmedoids", "ahc_dtw"):
        if n_days < min_days_cluster:
            warnings.append(
                f"仅 {n_days} 天数据,不建议使用聚类"
                f"(最少需 {min_days_cluster} 天),建议先用分位数包络"
            )

        max_k = max(1, n_days // 3)
        k_user = kwargs.get("fit_n_clusters", 3)

        if k_user > max_k:
            kwargs["fit_n_clusters"] = max_k

            warnings.append(
                f"聚类数从 {k_user} 自动降至 {max_k}"
                f"(每簇至少需 3 个样本,共 {n_days} 天)"
            )

    elif algorithm == "gmm":
        if n_days < min_days_gmm:
            warnings.append(
                f"仅 {n_days} 天数据,不建议使用 GMM"
                f"(最少需 {min_days_gmm} 天),"
                "建议先用 K-medoids 或分位数包络"
            )

        max_k = max(1, n_days // 5)
        k_user = kwargs.get("fit_n_clusters", 3)

        if k_user > max_k:
            kwargs["fit_n_clusters"] = max_k

            warnings.append(
                f"GMM 聚类数从 {k_user} 自动降至 {max_k}"
                f"(GMM 参数多,每簇至少需 5 个样本,共 {n_days} 天)"
            )

    elif algorithm == "svd":
        # 原源码条件 nc_user > max_comp and nc_user < 1
        # 在 max_comp >= 1 时不会命中；保留其实际无裁剪行为。
        pass

    elif algorithm == "percentile":
        if n_days < min_days_percentile:
            warnings.append(
                f"仅 {n_days} 天数据,分位数包络可能不稳定"
                f"(最少需 {min_days_percentile} 天)"
            )

    for warning in warnings:
        log.warning(
            "拟合算法 [%s] 过拟合警告: %s",
            algorithm,
            warning,
        )

    return warnings


def _cluster_metadata(arr, curves):
    if len(curves) < 2:
        return None, None

    labels = _nearest_curve_labels(arr, curves)

    silhouette = float(
        round(_silhouette_score(arr, labels), 3)
    )

    dbi = float(
        round(_davies_bouldin_index(arr, labels), 3)
    )

    return silhouette, dbi


def compute_fitted_curves(
    load_array,
    algorithm="none",
    **kwargs,
):
    """统一拟合入口。

    Returns:
        (
            [(curve_array, label), ...],
            {
                "algorithm": str,
                "weights": list,
                "silhouette": float | None,
                "dbi": float | None,
                "best_k": int | None,
                "warnings": list,
                "n_days": int,
            },
        )
    """
    meta = {
        "algorithm": algorithm,
        "weights": [],
        "silhouette": None,
        "dbi": None,
        "best_k": None,
        "warnings": [],
        "n_days": 0,
    }

    if algorithm == "none" or load_array is None:
        return [], meta

    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2 or arr.shape[0] < 2:
        return [], meta

    valid_cols = ~np.all(np.isnan(arr), axis=0)

    if not np.any(valid_cols):
        return [], meta

    n_cols_full = arr.shape[1]
    arr = arr[:, valid_cols]

    def _restore_full_width(curves):
        """把拟合曲线放回原列位置；被剔除的全 NaN 时间列填 NaN，避免时间轴错位。"""
        restored = []

        for curve, label in curves:
            full = np.full(n_cols_full, np.nan, dtype=np.float64)
            full[valid_cols] = np.asarray(curve, dtype=np.float64).reshape(-1)
            restored.append((full, label))

        return restored

    n_days = arr.shape[0]
    meta["n_days"] = n_days

    auto_k = kwargs.get("auto_k", False)

    meta["warnings"] = _fit_guardrails(
        algorithm,
        n_days,
        kwargs,
    )

    try:
        if algorithm == "percentile":
            curves = _fit_percentile_envelope(
                arr,
                percentile=kwargs.get("fit_percentile", 90.0),
            )

            meta["weights"] = _equal_weights(curves)
            return _restore_full_width(curves), meta

        if algorithm in ("kmedoids", "gmm"):
            k = kwargs.get("fit_n_clusters", 3)

            # 保留原版 auto_k 在用户聚类数限制之后执行的顺序。
            if auto_k and n_days >= 4:
                k, _ = _auto_select_k(
                    arr,
                    max_k=min(8, n_days - 1),
                    algorithm=algorithm,
                )

            if algorithm == "kmedoids":
                curves = _fit_kmedoids(arr, k=k)
                weights = _equal_weights(curves)
            else:
                curves = _fit_gmm(arr, k=k)
                weights = _gmm_component_weights_from_labels(
                    arr,
                    curves,
                )

            silhouette, dbi = _cluster_metadata(arr, curves)

            meta.update(
                weights=weights,
                silhouette=silhouette,
                dbi=dbi,
                best_k=k,
            )

            return _restore_full_width(curves), meta

        if algorithm == "svd":
            curves = _fit_svd_reconstruct(
                arr,
                n_components=kwargs.get(
                    "fit_n_components",
                    0.90,
                ),
            )

            meta["weights"] = _equal_weights(curves)
            return _restore_full_width(curves), meta

        if algorithm == "dtw_kmedoids":
            k = kwargs.get("fit_n_clusters", 3)

            if auto_k and n_days >= 4:
                # Ultra 旧口径：用欧氏 K-medoids 预选 k。
                k, _ = _auto_select_k(
                    arr,
                    max_k=min(8, n_days - 1),
                    algorithm="kmedoids",
                )

            curves = _fit_dtw_kmedoids(arr, k=k)

            # 原版 DTW 不填 best_k、silhouette、dbi。
            meta["weights"] = _equal_weights(curves)
            return _restore_full_width(curves), meta

        if algorithm == "ahc_dtw":
            k = kwargs.get("fit_n_clusters", 3)
            curves = _fit_ahc_dtw(arr, k=k)

            meta["weights"] = _equal_weights(curves)
            return _restore_full_width(curves), meta

        log.warning("未知拟合算法: %s", algorithm)
        return [], meta

    except ImportError as exc:
        log.warning(
            "拟合算法 '%s' 缺少依赖 (%s)",
            algorithm,
            exc,
        )
        return [], meta

    except ValueError as exc:
        log.warning(
            "拟合算法 '%s' 参数错误: %s",
            algorithm,
            exc,
        )
        return [], meta

    except Exception:
        log.exception("拟合算法 '%s' 执行异常", algorithm)
        return [], meta
