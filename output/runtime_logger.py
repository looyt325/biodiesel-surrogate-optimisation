"""
Computational-cost monitoring for Python and Aspen.

This module does not create JSON files.

It measures computational cost for:

    1. The current Python process
    2. Detected Aspen-related processes
    3. Python and Aspen combined

It deliberately does not measure total laptop CPU utilisation because that
would include unrelated applications and Windows background processes.
"""

import os
import platform
import time
from datetime import datetime

import psutil


# ============================================================================
# ASPEN PROCESS IDENTIFICATION
# ============================================================================

ASPEN_PROCESS_NAME_FRAGMENTS = (
    "apwn",
    "aspen",
    "apmain",
    "aspenplus",
    "aspen plus",
    "xeq",
)


# ============================================================================
# GENERAL HELPERS
# ============================================================================

def safe_round(value, decimal_places=6):
    """
    Round a numeric value while preserving None.
    """

    if value is None:
        return None

    try:
        return round(
            float(value),
            decimal_places,
        )

    except (TypeError, ValueError):
        return None


def get_process_cpu_time_seconds(process):
    """
    Return total CPU time accumulated by one process.

    CPU time is the sum of user-mode and system-mode CPU time.
    """

    try:
        cpu_times = process.cpu_times()

        return float(
            cpu_times.user
            + cpu_times.system
        )

    except (
        psutil.NoSuchProcess,
        psutil.AccessDenied,
        psutil.ZombieProcess,
    ):
        return 0.0


def get_process_rss_mb(process):
    """
    Return resident memory usage for one process in MB.
    """

    try:
        return (
            process.memory_info().rss
            / (1024 ** 2)
        )

    except (
        psutil.NoSuchProcess,
        psutil.AccessDenied,
        psutil.ZombieProcess,
    ):
        return 0.0


# ============================================================================
# ASPEN PROCESS DISCOVERY
# ============================================================================

def is_aspen_process(process):
    """
    Determine whether a process appears to belong to Aspen.

    The check uses the process name, executable path and command line.
    """

    try:
        process_info = process.as_dict(
            attrs=[
                "name",
                "exe",
                "cmdline",
            ]
        )

    except (
        psutil.NoSuchProcess,
        psutil.AccessDenied,
        psutil.ZombieProcess,
    ):
        return False

    process_name = str(
        process_info.get("name")
        or ""
    ).lower()

    executable_path = str(
        process_info.get("exe")
        or ""
    ).lower()

    command_line_items = (
        process_info.get("cmdline")
        or []
    )

    command_line = " ".join(
        str(item)
        for item in command_line_items
    ).lower()

    searchable_text = " ".join([
        process_name,
        executable_path,
        command_line,
    ])

    return any(
        fragment in searchable_text
        for fragment in ASPEN_PROCESS_NAME_FRAGMENTS
    )


def find_aspen_processes():
    """
    Return all currently detectable Aspen-related processes.
    """

    detected_processes = []

    for process in psutil.process_iter():
        try:
            if is_aspen_process(process):
                detected_processes.append(
                    process
                )

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess,
        ):
            continue

    return detected_processes


def capture_process_group_cpu_times(processes):
    """
    Capture accumulated CPU time for a group of processes.

    Returns
    -------
    dict[int, float]
        Mapping of process ID to accumulated CPU time.
    """

    cpu_times = {}

    for process in processes:
        try:
            cpu_times[process.pid] = (
                get_process_cpu_time_seconds(
                    process
                )
            )

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess,
        ):
            continue

    return cpu_times


def capture_aspen_cpu_times():
    """
    Capture accumulated CPU time for all detected Aspen processes.
    """

    return capture_process_group_cpu_times(
        find_aspen_processes()
    )


def capture_aspen_rss_mb():
    """
    Return total resident memory used by all detected Aspen processes.
    """

    total_rss_mb = 0.0

    for process in find_aspen_processes():
        total_rss_mb += (
            get_process_rss_mb(process)
        )

    return total_rss_mb


def calculate_process_group_cpu_delta(
    start_cpu_times,
    end_cpu_times,
):
    """
    Calculate CPU time consumed by a process group over an interval.

    Processes present at the start and end are measured using the difference
    in accumulated CPU time.

    Processes created during the interval are counted from zero.
    """

    total_cpu_delta = 0.0

    all_process_ids = set(
        start_cpu_times.keys()
    ) | set(
        end_cpu_times.keys()
    )

    for process_id in all_process_ids:
        start_cpu_time = start_cpu_times.get(
            process_id,
            0.0,
        )

        end_cpu_time = end_cpu_times.get(
            process_id,
            start_cpu_time,
        )

        cpu_delta = max(
            end_cpu_time - start_cpu_time,
            0.0,
        )

        total_cpu_delta += cpu_delta

    return total_cpu_delta


# ============================================================================
# HARDWARE INFORMATION
# ============================================================================

def get_hardware_info():
    """
    Return static hardware and Python information.
    """

    cpu_frequency = psutil.cpu_freq()

    if cpu_frequency is None:
        maximum_cpu_frequency_mhz = None
    else:
        maximum_cpu_frequency_mhz = (
            cpu_frequency.max
            or cpu_frequency.current
        )

    virtual_memory = (
        psutil.virtual_memory()
    )

    processor_name = (
        platform.processor()
        or platform.machine()
    )

    return {
        "timestamp":
            datetime.now().isoformat(
                timespec="seconds"
            ),

        "platform":
            platform.platform(),

        "processor":
            processor_name,

        "cpu_count_physical":
            psutil.cpu_count(
                logical=False
            ),

        "cpu_count_logical":
            psutil.cpu_count(
                logical=True
            ),

        "cpu_freq_max_mhz":
            safe_round(
                maximum_cpu_frequency_mhz,
                2,
            ),

        "total_ram_gb":
            safe_round(
                virtual_memory.total
                / (1024 ** 3),
                2,
            ),

        "python_version":
            platform.python_version(),
    }


# ============================================================================
# RUNTIME LOGGER
# ============================================================================

class RuntimeLogger:
    """
    Measure Python and Aspen computational cost.

    CPU utilisation percentages are based only on process CPU time belonging
    to Python and Aspen. Other laptop activity is excluded.
    """

    def __init__(self):
        """
        Initialise the runtime logger.
        """

        self.python_process = (
            psutil.Process(
                os.getpid()
            )
        )

        self.hardware_info = (
            get_hardware_info()
        )

        self.run_start_snapshot = (
            self.capture_snapshot()
        )

    def capture_snapshot(self):
        """
        Capture Python, Aspen and RAM counters.

        Returns
        -------
        dict
            Raw snapshot used for interval calculations.
        """

        virtual_memory = (
            psutil.virtual_memory()
        )

        return {
            "timestamp":
                datetime.now().isoformat(
                    timespec="seconds"
                ),

            "wall_clock":
                time.perf_counter(),

            "python_cpu_time_s":
                get_process_cpu_time_seconds(
                    self.python_process
                ),

            "python_rss_mb":
                get_process_rss_mb(
                    self.python_process
                ),

            "aspen_cpu_times":
                capture_aspen_cpu_times(),

            "aspen_rss_mb":
                capture_aspen_rss_mb(),

            # Overall system RAM percentage is retained because Windows does
            # not assign a meaningful percentage-of-total-RAM metric to a
            # process without calculating it from process RSS.
            "system_ram_usage_pct":
                virtual_memory.percent,
        }

    def calculate_interval(
        self,
        start_snapshot,
        end_snapshot,
    ):
        """
        Calculate Python and Aspen computational cost over an interval.

        Returns
        -------
        dict
            Hardware, timing, CPU and RAM measurements.
        """

        wall_time_s = max(
            end_snapshot["wall_clock"]
            - start_snapshot["wall_clock"],
            0.0,
        )

        python_cpu_time_s = max(
            end_snapshot["python_cpu_time_s"]
            - start_snapshot["python_cpu_time_s"],
            0.0,
        )

        aspen_cpu_time_s = (
            calculate_process_group_cpu_delta(
                start_snapshot[
                    "aspen_cpu_times"
                ],
                end_snapshot[
                    "aspen_cpu_times"
                ],
            )
        )

        combined_cpu_time_s = (
            python_cpu_time_s
            + aspen_cpu_time_s
        )

        logical_cpu_count = (
            psutil.cpu_count(
                logical=True
            )
            or 1
        )

        available_cpu_time_s = (
            wall_time_s
            * logical_cpu_count
        )

        if available_cpu_time_s > 0:
            python_cpu_usage_pct = (
                python_cpu_time_s
                / available_cpu_time_s
                * 100.0
            )

            aspen_cpu_usage_pct = (
                aspen_cpu_time_s
                / available_cpu_time_s
                * 100.0
            )

            combined_cpu_usage_pct = (
                combined_cpu_time_s
                / available_cpu_time_s
                * 100.0
            )

        else:
            python_cpu_usage_pct = None
            aspen_cpu_usage_pct = None
            combined_cpu_usage_pct = None

        total_ram_bytes = (
            psutil.virtual_memory().total
        )

        python_rss_mb_start = (
            start_snapshot["python_rss_mb"]
        )

        python_rss_mb_end = (
            end_snapshot["python_rss_mb"]
        )

        aspen_rss_mb_start = (
            start_snapshot["aspen_rss_mb"]
        )

        aspen_rss_mb_end = (
            end_snapshot["aspen_rss_mb"]
        )

        combined_rss_mb_start = (
            python_rss_mb_start
            + aspen_rss_mb_start
        )

        combined_rss_mb_end = (
            python_rss_mb_end
            + aspen_rss_mb_end
        )

        total_ram_mb = (
            total_ram_bytes
            / (1024 ** 2)
        )

        if total_ram_mb > 0:
            python_ram_usage_pct = (
                (
                    python_rss_mb_start
                    + python_rss_mb_end
                )
                / 2.0
                / total_ram_mb
                * 100.0
            )

            aspen_ram_usage_pct = (
                (
                    aspen_rss_mb_start
                    + aspen_rss_mb_end
                )
                / 2.0
                / total_ram_mb
                * 100.0
            )

            combined_ram_usage_pct = (
                (
                    combined_rss_mb_start
                    + combined_rss_mb_end
                )
                / 2.0
                / total_ram_mb
                * 100.0
            )

        else:
            python_ram_usage_pct = None
            aspen_ram_usage_pct = None
            combined_ram_usage_pct = None

        result = dict(
            self.hardware_info
        )

        result.update({
            "timestamp":
                end_snapshot["timestamp"],

            "wall_time_s":
                safe_round(
                    wall_time_s,
                    6,
                ),

            "python_cpu_time_s":
                safe_round(
                    python_cpu_time_s,
                    6,
                ),

            "aspen_cpu_time_s":
                safe_round(
                    aspen_cpu_time_s,
                    6,
                ),

            "combined_python_aspen_cpu_time_s":
                safe_round(
                    combined_cpu_time_s,
                    6,
                ),

            "python_cpu_usage_pct":
                safe_round(
                    python_cpu_usage_pct,
                    3,
                ),

            "aspen_cpu_usage_pct":
                safe_round(
                    aspen_cpu_usage_pct,
                    3,
                ),

            "combined_python_aspen_cpu_usage_pct":
                safe_round(
                    combined_cpu_usage_pct,
                    3,
                ),

            "python_ram_usage_pct":
                safe_round(
                    python_ram_usage_pct,
                    3,
                ),

            "aspen_ram_usage_pct":
                safe_round(
                    aspen_ram_usage_pct,
                    3,
                ),

            "combined_python_aspen_ram_usage_pct":
                safe_round(
                    combined_ram_usage_pct,
                    3,
                ),

            "python_rss_mb_start":
                safe_round(
                    python_rss_mb_start,
                    3,
                ),

            "python_rss_mb_end":
                safe_round(
                    python_rss_mb_end,
                    3,
                ),

            "aspen_rss_mb_start":
                safe_round(
                    aspen_rss_mb_start,
                    3,
                ),

            "aspen_rss_mb_end":
                safe_round(
                    aspen_rss_mb_end,
                    3,
                ),

            "combined_rss_mb_start":
                safe_round(
                    combined_rss_mb_start,
                    3,
                ),

            "combined_rss_mb_end":
                safe_round(
                    combined_rss_mb_end,
                    3,
                ),

            "aspen_process_count_start":
                len(
                    start_snapshot[
                        "aspen_cpu_times"
                    ]
                ),

            "aspen_process_count_end":
                len(
                    end_snapshot[
                        "aspen_cpu_times"
                    ]
                ),
        })

        return result

    def get_run_summary(self):
        """
        Return Python and Aspen computational cost for the complete run.
        """

        run_end_snapshot = (
            self.capture_snapshot()
        )

        return self.calculate_interval(
            self.run_start_snapshot,
            run_end_snapshot,
        )

    def print_detected_aspen_processes(self):
        """
        Print all Aspen-related processes detected by the logger.
        """

        processes = (
            find_aspen_processes()
        )

        print("=" * 70)
        print("DETECTED ASPEN-RELATED PROCESSES")
        print("=" * 70)

        if not processes:
            print(
                "No Aspen-related process was detected."
            )

            print(
                "Check Task Manager for the Aspen executable name and add "
                "it to ASPEN_PROCESS_NAME_FRAGMENTS."
            )

        for process in processes:
            try:
                print(
                    f"PID={process.pid:<8} "
                    f"Name={process.name()}"
                )

            except (
                psutil.NoSuchProcess,
                psutil.AccessDenied,
                psutil.ZombieProcess,
            ):
                continue

        print("=" * 70)