def print_sampling_start(target_samples, max_attempts, start_success, start_fail, start_attempts):
    print(
        f"Sampling started | "
        f"target={target_samples} | "
        f"max_attempts={max_attempts} | "
        f"existing_success={start_success} | "
        f"existing_fail={start_fail} | "
        f"starting_attempt={start_attempts + 1}"
    )


def print_attempt_line(attempt_id, ok, success_count, fail_count, wall_s=None, tac=None):
    flag = "SUCCESS" if ok else "FAIL"
    parts = [
        f"[{attempt_id}]",
        flag,
        f"S={success_count}",
        f"F={fail_count}",
    ]
    if wall_s is not None:
        parts.append(f"W={wall_s:.2f}s")
    if tac is not None:
        parts.append(f"TAC={tac:,.0f}")
    print(" | ".join(parts))


def print_stop_requested():
    print("Stop requested | will exit after current sample finishes")


def print_final_summary(summary, success_count, fail_count, total_attempts, stopped_by_user=False):
    print("")
    print("Sampling finished")
    print("-" * 60)
    print(f"Attempts={total_attempts} | Success={success_count} | Fail={fail_count}")
    print(
        f"RunWall={summary['run_wall_time_s_total']:.2f}s | "
        f"AvgWall={summary['avg_wall_time_s_per_attempt']:.2f}s"
    )
    print(
        f"PyCPU={summary['sum_py_cpu_total_s']:.2f}s | "
        f"AspenCPU={summary['sum_aspen_cpu_total_s']:.2f}s"
    )
    print(
        f"PeakPyRSS={summary['max_py_rss_mb']:.2f}MB | "
        f"PeakAspenRSS={summary['max_aspen_rss_mb']:.2f}MB"
    )
    if stopped_by_user:
        print("Status=Stopped by user after current sample finished")
    print("-" * 60)