"""LoomGrid Pro Max — Windows CPU/GPU performance policies.

Python 3.12.
No Qt, NumPy or matplotlib imports.
All OS-specific operations are best effort.
"""

from __future__ import annotations

import csv
import ctypes
import io
import logging
import os
import struct
import subprocess
import sys
import threading

from contextlib import suppress
from dataclasses import dataclass


log = logging.getLogger(__name__)


THREAD_ENV_KEYS = (
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
)


@dataclass(frozen=True, slots=True)
class CpuPerformanceOptions:
    enabled: bool = True
    bind_cores: bool = True
    allow_core_estimate: bool = True
    disable_power_throttling: bool = True
    set_working_set: bool = True
    time_critical: bool = True


@dataclass(frozen=True, slots=True)
class GpuPerformanceOptions:
    enabled: bool = True

    # Persistent registry changes require explicit opt-in.
    write_user_registry: bool = False
    write_machine_registry: bool = False


def limit_math_threads() -> None:
    """Ultra worker policy: one mathematical-library thread per process."""
    for key in THREAD_ENV_KEYS:
        os.environ[key] = "1"


def _performance_mask(
    raw: bytes,
    *,
    pointer_bits: int | None = None,
) -> int:
    """Parse SYSTEM_CPU_SET_INFORMATION records.

    SYSTEM_CPU_SET_INFORMATION:
        +0  DWORD Size
        +4  DWORD Type
        +8  DWORD Id
        +12 WORD  Group
        +14 BYTE  LogicalProcessorIndex
        +15 BYTE  CoreIndex
        +16 BYTE  LastLevelCacheIndex
        +17 BYTE  NumaNodeIndex
        +18 BYTE  EfficiencyClass

    Preserve Ultra's selection criterion:
        Type == CpuSetInformation
        Group == 0
        EfficiencyClass == 1
    """
    bits = pointer_bits or ctypes.sizeof(ctypes.c_size_t) * 8

    offset = 0
    mask = 0
    length = len(raw)

    while offset + 8 <= length:
        size, info_type = struct.unpack_from("<II", raw, offset)

        if size < 8 or offset + size > length:
            break

        if info_type == 0 and size >= 19:
            group = struct.unpack_from("<H", raw, offset + 12)[0]
            logical = raw[offset + 14]
            efficiency = raw[offset + 18]

            if (
                group == 0
                and efficiency == 1
                and logical < bits
            ):
                mask |= 1 << logical

        offset += size

    return mask


def _estimated_core_mask(
    total_logical: int,
    *,
    pointer_bits: int | None = None,
) -> int:
    """Ultra fallback: first 60% of processors, at least four."""
    bits = pointer_bits or ctypes.sizeof(ctypes.c_size_t) * 8

    if total_logical < 8 or total_logical > bits:
        return 0

    count = min(total_logical, int(total_logical * 0.6))
    count = max(count, 4)

    if count >= total_logical:
        return 0

    return (1 << count) - 1


def _bind_performance_cores(
    current_process,
    kernel32,
    *,
    allow_estimate: bool = True,
) -> int:
    """Bind the current process to selected logical processors.

    Return the number of successfully selected logical processors.
    Return zero if affinity was not changed.
    """
    try:
        affinity = kernel32.SetProcessAffinityMask
        affinity.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        affinity.restype = ctypes.c_int
    except Exception:
        return 0

    def apply(mask: int) -> int:
        if mask and affinity(current_process, mask):
            return mask.bit_count()
        return 0

    # Strategy 1: Windows CPU Sets.
    try:
        query = kernel32.GetSystemCpuSetInformation
        query.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.c_void_p,
            ctypes.c_uint32,
        ]
        query.restype = ctypes.c_int

        required = ctypes.c_uint32()

        query(
            None,
            0,
            ctypes.byref(required),
            None,
            0,
        )

        if required.value:
            buf = ctypes.create_string_buffer(required.value)

            ok = query(
                buf,
                len(buf),
                ctypes.byref(required),
                None,
                0,
            )

            if ok and required.value <= len(buf):
                mask = _performance_mask(
                    buf.raw[:required.value]
                )

                count = apply(mask)
                if count:
                    return count

    except Exception:
        log.debug("CPU Set 检测不可用", exc_info=True)

    # Strategy 2: legacy heuristic.
    if allow_estimate:
        try:
            active_count = kernel32.GetActiveProcessorCount
            active_count.argtypes = [ctypes.c_uint16]
            active_count.restype = ctypes.c_uint32

            total = int(active_count(0xFFFF))
            mask = _estimated_core_mask(total)

            count = apply(mask)
            if count:
                return count

        except Exception:
            log.debug("CPU 绑核推算不可用", exc_info=True)

    # Strategy 3: leave affinity unchanged.
    return 0


class _PowerThrottlingState(ctypes.Structure):
    _fields_ = [
        ("Version", ctypes.c_uint32),
        ("ControlMask", ctypes.c_uint32),
        ("StateMask", ctypes.c_uint32),
    ]


def _win_boost_process_performance(
    options: CpuPerformanceOptions | None = None,
) -> None:
    """Apply best-effort Windows performance policies.

    This function is intentionally a no-op on other platforms.
    """
    opts = options or CpuPerformanceOptions()

    if not opts.enabled or sys.platform != "win32":
        return

    try:
        kernel32 = ctypes.WinDLL(
            "kernel32",
            use_last_error=True,
        )

        kernel32.GetCurrentProcess.argtypes = []
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        process = kernel32.GetCurrentProcess()

    except Exception:
        log.debug("无法获取 Windows 进程句柄", exc_info=True)
        return

    actions: list[str] = []

    # 1. Process priority.
    try:
        set_priority = kernel32.SetPriorityClass
        set_priority.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
        ]
        set_priority.restype = ctypes.c_int

        HIGH_PRIORITY_CLASS = 0x00000080
        ABOVE_NORMAL_PRIORITY_CLASS = 0x00008000

        if set_priority(process, HIGH_PRIORITY_CLASS):
            actions.append("HIGH_PRIORITY_CLASS")

        elif set_priority(process, ABOVE_NORMAL_PRIORITY_CLASS):
            actions.append("ABOVE_NORMAL_PRIORITY_CLASS")

    except Exception:
        log.debug("进程优先级设置失败", exc_info=True)

    # 2. Explicitly disable execution-speed throttling.
    if opts.disable_power_throttling:
        try:
            set_info = kernel32.SetProcessInformation
            set_info.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_uint32,
            ]
            set_info.restype = ctypes.c_int

            state = _PowerThrottlingState(
                1,      # CURRENT_VERSION
                0x1,    # EXECUTION_SPEED
                0,      # disable throttling
            )

            if set_info(
                process,
                4,      # ProcessPowerThrottling
                ctypes.byref(state),
                ctypes.sizeof(state),
            ):
                actions.append("功率节流已禁用")

        except Exception:
            log.debug("功率节流控制不可用", exc_info=True)

    # 3. CPU affinity.
    if opts.bind_cores:
        try:
            count = _bind_performance_cores(
                process,
                kernel32,
                allow_estimate=opts.allow_core_estimate,
            )

            if count:
                actions.append(f"CPU亲和性({count}逻辑处理器)")

        except Exception:
            log.debug("CPU 亲和性设置失败", exc_info=True)

    # 4. Working-set hints, not a guarantee of physical-memory locking.
    if opts.set_working_set:
        try:
            set_ws = kernel32.SetProcessWorkingSetSize
            set_ws.argtypes = [
                ctypes.c_void_p,
                ctypes.c_size_t,
                ctypes.c_size_t,
            ]
            set_ws.restype = ctypes.c_int

            if set_ws(
                process,
                64 * 1024 * 1024,
                256 * 1024 * 1024,
            ):
                actions.append("工作集提示64-256MiB")

        except Exception:
            log.debug("工作集设置失败", exc_info=True)

    # 5. Current thread priority.
    if opts.time_critical:
        try:
            kernel32.GetCurrentThread.argtypes = []
            kernel32.GetCurrentThread.restype = ctypes.c_void_p

            set_thread = kernel32.SetThreadPriority
            set_thread.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int,
            ]
            set_thread.restype = ctypes.c_int

            if set_thread(kernel32.GetCurrentThread(), 15):
                actions.append("THREAD_PRIORITY_TIME_CRITICAL")

        except Exception:
            log.debug("线程优先级设置失败", exc_info=True)

    if actions:
        log.debug("Windows 性能策略: %s", " + ".join(actions))


_DISCRETE_GPU_KEYWORDS = (
    "NVIDIA",
    "GeForce",
    "Quadro",
    "RTX",
    "GTX",
    "Tesla",
    "TITAN",
    "Radeon RX",
    "Radeon Pro",
    "Radeon WX",
    "Radeon VII",
    "Arc A",
    "Arc Pro",
)

_INTEGRATED_GPU_KEYWORDS = (
    "Microsoft Basic",
    "Intel(R) HD",
    "Intel(R) UHD",
    "Intel(R) Iris",
)

_DISCRETE_GPU_DETECTED: bool | None = None
_DISCRETE_GPU_INFO: list[str] = []
_DISCRETE_GPU_LOCK = threading.Lock()


def _classify_gpu_names(
    names: list[str],
) -> tuple[bool, list[str]]:
    """Preserve Ultra's keyword-based GPU classification."""
    names = list(dict.fromkeys(
        name.strip() for name in names if name.strip()
    ))

    def integrated(name: str) -> bool:
        lower = name.lower()
        return any(
            word.lower() in lower
            for word in _INTEGRATED_GPU_KEYWORDS
        )

    candidates = [
        name for name in names
        if not integrated(name)
    ]

    discrete = [
        name for name in candidates
        if any(
            word.lower() in name.lower()
            for word in _DISCRETE_GPU_KEYWORDS
        )
    ]

    if discrete:
        return True, discrete

    if len(names) >= 2 and candidates:
        return True, candidates

    return False, names


def _parse_wmic_names(
    output: str,
    *,
    csv_mode: bool,
) -> list[str]:
    names: list[str] = []

    if csv_mode:
        rows = csv.reader(io.StringIO(output))

        for row in rows:
            if not row:
                continue

            first = row[0].strip().lstrip("\ufeff")

            if first.lower() in {"node", "name"}:
                continue

            name = (
                ",".join(row[1:]).strip()
                if len(row) > 1
                else first
            )

            if name and name not in names:
                names.append(name)

    else:
        for line in output.splitlines():
            name = line.strip().lstrip("\ufeff")

            if (
                name
                and name.lower() != "name"
                and name not in names
            ):
                names.append(name)

    return names


def _detect_discrete_gpu() -> tuple[bool, list[str]]:
    """WMIC CSV -> WMIC plain output -> safe fallback.

    Return a copy of the cached result.
    """
    global _DISCRETE_GPU_DETECTED
    global _DISCRETE_GPU_INFO

    if sys.platform != "win32":
        return False, []

    with _DISCRETE_GPU_LOCK:
        if _DISCRETE_GPU_DETECTED is not None:
            return (
                _DISCRETE_GPU_DETECTED,
                list(_DISCRETE_GPU_INFO),
            )

        names: list[str] = []

        for csv_mode in (True, False):
            command = [
                "wmic",
                "path",
                "win32_VideoController",
                "get",
                "name",
            ]

            if csv_mode:
                command.append("/format:csv")

            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    errors="replace",
                    timeout=5,
                    creationflags=getattr(
                        subprocess,
                        "CREATE_NO_WINDOW",
                        0,
                    ),
                )

                if result.returncode == 0 and result.stdout:
                    names = _parse_wmic_names(
                        result.stdout,
                        csv_mode=csv_mode,
                    )

                if names:
                    break

            except Exception:
                log.debug(
                    "WMIC 显卡查询不可用: csv=%s",
                    csv_mode,
                    exc_info=True,
                )

        detected, info = _classify_gpu_names(names)

        _DISCRETE_GPU_DETECTED = detected
        _DISCRETE_GPU_INFO = list(info)

        return detected, list(info)


def _write_user_gpu_preferences(
    *,
    amd: bool,
) -> list[str]:
    """Opt-in: persistent per-user GPU preferences."""
    import winreg

    actions: list[str] = []

    exe = sys.executable
    candidates = (
        exe,
        os.path.join(os.path.dirname(exe), "pythonw.exe"),
    )

    def write_first(
        path: str,
        value_type: int,
        value,
    ) -> bool:
        for candidate in candidates:
            if not os.path.isfile(candidate):
                continue

            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    path,
                    0,
                    winreg.KEY_SET_VALUE,
                ) as key:
                    winreg.SetValueEx(
                        key,
                        candidate,
                        0,
                        value_type,
                        value,
                    )

                return True

            except OSError:
                continue

        return False

    if write_first(
        r"Software\Microsoft\DirectX\UserGpuPreferences",
        winreg.REG_SZ,
        "GpuPreference=2;",
    ):
        actions.append("DirectX 高性能GPU偏好已注册")

    if amd and write_first(
        r"Software\AMD\DXX",
        winreg.REG_DWORD,
        1,
    ):
        actions.append("AMD GPU偏好已注册")

    return actions


def _write_nvidia_machine_preferences() -> bool:
    """Opt-in legacy NVIDIA machine-wide driver preferences.

    Requires appropriate system permissions.
    Does not request privilege elevation.
    """
    import winreg

    class_path = (
        r"SYSTEM\CurrentControlSet\Control\Class"
        r"\{4d36e968-e325-11ce-bfc1-08002be10318}"
    )

    values = (
        ("PerfLevelSrc", 0x3322),
        ("PowerMizerEnable", 0),
        ("PowerMizerLevel", 1),
        ("PowerMizerLevelAC", 1),
    )

    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE,
        class_path,
        0,
        winreg.KEY_READ,
    ) as root:
        for index in range(20):
            try:
                name = winreg.EnumKey(root, index)
            except OSError:
                break

            try:
                with winreg.OpenKey(
                    root,
                    name,
                    0,
                    winreg.KEY_READ | winreg.KEY_SET_VALUE,
                ) as key:
                    provider = winreg.QueryValueEx(
                        key,
                        "ProviderName",
                    )[0]

                    if "NVIDIA" not in str(provider).upper():
                        continue

                    for value_name, value in values:
                        winreg.SetValueEx(
                            key,
                            value_name,
                            0,
                            winreg.REG_DWORD,
                            value,
                        )

                    return True

            except OSError:
                continue

    return False


def _enable_discrete_gpu_rendering(
    options: GpuPerformanceOptions | None = None,
) -> tuple[bool, str]:
    """Request the legacy Ultra GPU preferences.

    A True result means a discrete GPU was identified and the policy
    was requested. It is not proof of actual hardware selection.
    """
    opts = options or GpuPerformanceOptions()

    if not opts.enabled or sys.platform != "win32":
        return False, "未启用独显策略"

    try:
        detected, names = _detect_discrete_gpu()
    except Exception:
        log.debug("独显检测失败", exc_info=True)
        return False, "独显检测失败"

    if not detected:
        info = ", ".join(names) if names else "未检测到显卡"
        log.info("独显检测: 未发现独立显卡 (%s)", info)
        return False, info

    gpu_str = " | ".join(names)
    actions: list[str] = []

    nvidia = any(
        any(
            word in name.lower()
            for word in ("nvidia", "geforce", "quadro", "rtx")
        )
        for name in names
    )

    amd = any(
        "radeon" in name.lower() or "amd" in name.lower()
        for name in names
    )

    if nvidia:
        os.environ.setdefault("SHIM_MCCOMPAT", "0x800000000")
        os.environ.setdefault("__GL_THREADED_OPTIMIZATIONS", "1")
        actions.append("NVIDIA 环境偏好")

    if amd:
        os.environ.setdefault("AMD_3D_API", "DIRECTX")
        actions.append("AMD 环境偏好")

    if opts.write_user_registry:
        try:
            actions.extend(
                _write_user_gpu_preferences(amd=amd)
            )
        except Exception:
            log.debug("用户GPU偏好写入失败", exc_info=True)

    if nvidia and opts.write_machine_registry:
        try:
            if _write_nvidia_machine_preferences():
                actions.append("NVIDIA 驱动参数已写入")
        except Exception:
            log.debug("NVIDIA 驱动参数写入失败", exc_info=True)

    # Preserve Ultra's environment requests.
    # Existing user-specified overrides are respected.
    os.environ.setdefault("QT_ANGLE_PLATFORM", "d3d11")
    os.environ.setdefault("QT_D3D_ADAPTER_INDEX", "0")
    actions.append("Qt D3D11 环境偏好")

    log.info(
        "独显检测: %s | %s",
        gpu_str,
        ", ".join(actions),
    )

    return True, gpu_str


def configure_startup_performance(
    *,
    cpu: CpuPerformanceOptions | None = None,
    gpu: GpuPerformanceOptions | None = None,
) -> tuple[bool, str]:
    """Main-process entry point, before creating QGuiApplication."""
    with suppress(Exception):
        _win_boost_process_performance(cpu)

    try:
        return _enable_discrete_gpu_rendering(gpu)
    except Exception:
        log.debug("GPU 性能配置失败", exc_info=True)
        return False, "使用默认渲染"
