import os
import time
import platform

try:
    import psutil
except Exception:
    class _CpuFreq:
        def __init__(self):
            self.max = None

    class _VMem:
        def __init__(self):
            self.total = 0
            self.percent = 0.0

    class _MemInfo:
        def __init__(self):
            self.rss = 0

    class _CpuTimes:
        def __init__(self):
            self.user = 0.0
            self.system = 0.0

    class _Process:
        def __init__(self, pid):
            self.pid = pid

        def memory_info(self):
            return _MemInfo()

        def cpu_times(self):
            return _CpuTimes()

        def name(self):
            return "python.exe"

    def _cpu_freq():
        return _CpuFreq()

    def _virtual_memory():
        return _VMem()

    def _cpu_count(logical=True):
        c = os.cpu_count() or 1
        return c if logical else max(1, c // 2)

    def _process_factory(pid):
        return _Process(pid)

    def _process_iter(attrs=None):
        return []

    class _psutil_stub:
        Process = staticmethod(_process_factory)
        cpu_freq = staticmethod(_cpu_freq)
        virtual_memory = staticmethod(_virtual_memory)
        cpu_count = staticmethod(_cpu_count)
        process_iter = staticmethod(_process_iter)

    psutil = _psutil_stub()

PYTHON_PROCESS = psutil.Process(os.getpid())
RUN_WALL_START = time.perf_counter()

RUN_STATS = {
    "attempts": 0,
    "success": 0,
    "fail": 0,
    "sum_wall": 0.0,
    "sum_py_cpu": 0.0,
    "sum_aspen_cpu": 0.0,
    "sum_excel_wall": 0.0,
    "sum_excel_py_cpu": 0.0,
    "max_py_rss": 0.0,
    "max_aspen_rss": 0.0,
    "peak_sys_ram_pct": 0.0,
}


def _safe_cpu_times(proc):
    try:
        t = proc.cpu_times()
        return float(t.user), float(t.system)
    except Exception:
        return 0.0, 0.0


def _safe_rss_mb(proc):
    try:
        return float(proc.memory_info().rss) / (1024 ** 2)
    except Exception:
        return 0.0


def find_aspen_process():
    names = {"aspenplus.exe", "aprsystem.exe", "apmplus.exe", "aspentech.exe"}
    try:
        found = []
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                nm = (proc.info.get("name") or "").lower()
                if nm in names:
                    p = psutil.Process(proc.info["pid"])
                    found.append((_safe_rss_mb(p), p))
            except Exception:
                continue
        if not found:
            return None
        found.sort(key=lambda x: x[0], reverse=True)
        return found[0][1]
    except Exception:
        return None


ASPEN_PROCESS = find_aspen_process()


def refresh_aspen_process():
    global ASPEN_PROCESS
    if ASPEN_PROCESS is None:
        ASPEN_PROCESS = find_aspen_process()
    else:
        try:
            _ = ASPEN_PROCESS.pid
            _ = ASPEN_PROCESS.name()
        except Exception:
            ASPEN_PROCESS = find_aspen_process()
    return ASPEN_PROCESS


def get_hardware_info(manual_laptop_model=None):
    cpu_freq = psutil.cpu_freq()
    vm = psutil.virtual_memory()
    return {
        "platform": platform.platform(),
        "processor": platform.processor(),
        "machine_model": manual_laptop_model,
        "cpu_count_physical": psutil.cpu_count(logical=False),
        "cpu_count_logical": psutil.cpu_count(logical=True),
        "cpu_freq_max_mhz": round(cpu_freq.max, 1) if cpu_freq and cpu_freq.max else None,
        "total_ram_gb": round(vm.total / (1024 ** 3), 2) if vm else None,
        "python_version": platform.python_version(),
    }


def capture_process_snapshot():
    aspen_proc = refresh_aspen_process()

    py_user, py_system = _safe_cpu_times(PYTHON_PROCESS)
    aspen_user, aspen_system = _safe_cpu_times(aspen_proc) if aspen_proc else (0.0, 0.0)

    try:
        sys_ram_pct = float(psutil.virtual_memory().percent)
    except Exception:
        sys_ram_pct = 0.0

    return {
        "wall": time.perf_counter(),
        "py_cpu_user_s": py_user,
        "py_cpu_system_s": py_system,
        "py_rss_mb": _safe_rss_mb(PYTHON_PROCESS),
        "aspen_cpu_user_s": aspen_user,
        "aspen_cpu_system_s": aspen_system,
        "aspen_rss_mb": _safe_rss_mb(aspen_proc) if aspen_proc else 0.0,
        "sys_ram_pct": sys_ram_pct,
    }


def diff_process_snapshot(start, end):
    py_user = max(0.0, end["py_cpu_user_s"] - start["py_cpu_user_s"])
    py_system = max(0.0, end["py_cpu_system_s"] - start["py_cpu_system_s"])
    aspen_user = max(0.0, end["aspen_cpu_user_s"] - start["aspen_cpu_user_s"])
    aspen_system = max(0.0, end["aspen_cpu_system_s"] - start["aspen_cpu_system_s"])

    return {
        "comp_wall_time_s": round(max(0.0, end["wall"] - start["wall"]), 3),
        "comp_py_cpu_user_s": round(py_user, 3),
        "comp_py_cpu_system_s": round(py_system, 3),
        "comp_py_cpu_total_s": round(py_user + py_system, 3),
        "comp_aspen_cpu_user_s": round(aspen_user, 3),
        "comp_aspen_cpu_system_s": round(aspen_system, 3),
        "comp_aspen_cpu_total_s": round(aspen_user + aspen_system, 3),
        "comp_py_rss_before_mb": round(start["py_rss_mb"], 3),
        "comp_py_rss_after_mb": round(end["py_rss_mb"], 3),
        "comp_py_rss_delta_mb": round(end["py_rss_mb"] - start["py_rss_mb"], 3),
        "comp_aspen_rss_before_mb": round(start["aspen_rss_mb"], 3),
        "comp_aspen_rss_after_mb": round(end["aspen_rss_mb"], 3),
        "comp_aspen_rss_delta_mb": round(end["aspen_rss_mb"] - start["aspen_rss_mb"], 3),
        "comp_sys_ram_pct_before": round(start["sys_ram_pct"], 3),
        "comp_sys_ram_pct_after": round(end["sys_ram_pct"], 3),
    }


def update_run_stats(row):
    RUN_STATS["attempts"] += 1
    if row.get("sim_converged"):
        RUN_STATS["success"] += 1
    else:
        RUN_STATS["fail"] += 1

    RUN_STATS["sum_wall"] += float(row.get("comp_wall_time_s") or 0.0)
    RUN_STATS["sum_py_cpu"] += float(row.get("comp_py_cpu_total_s") or 0.0)
    RUN_STATS["sum_aspen_cpu"] += float(row.get("comp_aspen_cpu_total_s") or 0.0)
    RUN_STATS["sum_excel_wall"] += float(row.get("comp_excel_save_wall_time_s") or 0.0)
    RUN_STATS["sum_excel_py_cpu"] += float(row.get("comp_excel_save_py_cpu_total_s") or 0.0)
    RUN_STATS["max_py_rss"] = max(RUN_STATS["max_py_rss"], float(row.get("comp_py_rss_after_mb") or 0.0))
    RUN_STATS["max_aspen_rss"] = max(RUN_STATS["max_aspen_rss"], float(row.get("comp_aspen_rss_after_mb") or 0.0))
    RUN_STATS["peak_sys_ram_pct"] = max(RUN_STATS["peak_sys_ram_pct"], float(row.get("comp_sys_ram_pct_after") or 0.0))


def run_timing_summary():
    n = max(1, RUN_STATS["attempts"])
    return {
        "run_wall_time_s_total": round(time.perf_counter() - RUN_WALL_START, 3),
        "attempts": RUN_STATS["attempts"],
        "success": RUN_STATS["success"],
        "fail": RUN_STATS["fail"],
        "sum_wall_time_s": round(RUN_STATS["sum_wall"], 3),
        "sum_py_cpu_total_s": round(RUN_STATS["sum_py_cpu"], 3),
        "sum_aspen_cpu_total_s": round(RUN_STATS["sum_aspen_cpu"], 3),
        "avg_wall_time_s_per_attempt": round(RUN_STATS["sum_wall"] / n, 3),
        "avg_py_cpu_total_s_per_attempt": round(RUN_STATS["sum_py_cpu"] / n, 3),
        "avg_aspen_cpu_total_s_per_attempt": round(RUN_STATS["sum_aspen_cpu"] / n, 3),
        "max_py_rss_mb": round(RUN_STATS["max_py_rss"], 3),
        "max_aspen_rss_mb": round(RUN_STATS["max_aspen_rss"], 3),
        "peak_sys_ram_pct": round(RUN_STATS["peak_sys_ram_pct"], 3),
    }