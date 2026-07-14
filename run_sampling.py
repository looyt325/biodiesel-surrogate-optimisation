import threading

from src.biodiesel_sampling.config import TARGET_SAMPLES, MAX_ATTEMPTS, TIMEOUT_SIM, TIMEOUT_ECON, MANUAL_LAPTOP_MODEL
from src.biodiesel_sampling.constants_sampling import generate_sample, build_input_row
from src.biodiesel_sampling.aspen_client import (
    connect_case,
    reinitialize_simulation,
    apply_inputs,
    apply_baseline,
    run_solver,
    wait_for_sim,
    wait_for_econ,
    get_all_outputs,
)
from src.biodiesel_sampling.economics import compute_TAC, econ_ready
from src.biodiesel_sampling.runtime_monitor import (
    capture_process_snapshot,
    diff_process_snapshot,
    update_run_stats,
    run_timing_summary,
    get_hardware_info,
)
from src.biodiesel_sampling.workbook import (
    init_workbook,
    load_progress,
    append_success_row,
    append_failed_row,
    build_success_row,
    build_failed_row,
    build_comp_row,
)
from src.biodiesel_sampling.console import (
    print_sampling_start,
    print_attempt_line,
    print_stop_requested,
    print_final_summary,
)

STOP_REQUESTED = False


def command_listener():
    global STOP_REQUESTED
    while True:
        try:
            cmd = input().strip().lower()
        except EOFError:
            break
        except Exception:
            break

        if cmd == "stop":
            STOP_REQUESTED = True
            print_stop_requested()


def run_baseline_check(APCase, Cxs):
    reinitialize_simulation(APCase)
    apply_baseline(APCase, Cxs)
    run_solver(APCase)

    sim_status, sim_ok = wait_for_sim(APCase, timeout=TIMEOUT_SIM)
    if not sim_ok:
        return False

    wait_for_econ(APCase, Cxs, timeout=TIMEOUT_ECON)
    outputs = get_all_outputs(APCase, Cxs)
    return outputs is not None


def execute_attempt(APCase, Cxs, rid):
    sample = generate_sample()
    input_row = build_input_row(sample)

    t0 = capture_process_snapshot()

    try:
        reinitialize_simulation(APCase)
        apply_inputs(APCase, Cxs, sample)
        run_solver(APCase)
    except Exception as e:
        t1 = capture_process_snapshot()
        comp = build_comp_row(diff_process_snapshot(t0, t1))
        row = build_failed_row(
            attempt_id=rid,
            input_row=input_row,
            comp=comp,
            run_status=f"SOLVER_RUN_EXCEPTION: {e}",
            sim_converged=False,
            econ_complete=False,
        )
        save_timing = append_failed_row(row)
        row["comp_excel_save_wall_time_s"] = save_timing["comp_wall_time_s"]
        row["comp_excel_save_py_cpu_total_s"] = save_timing["comp_py_cpu_total_s"]
        return False, row, None

    sim_status, sim_ok = wait_for_sim(APCase, timeout=TIMEOUT_SIM)
    if not sim_ok:
        t1 = capture_process_snapshot()
        comp = build_comp_row(diff_process_snapshot(t0, t1))
        row = build_failed_row(
            attempt_id=rid,
            input_row=input_row,
            comp=comp,
            run_status=sim_status,
            sim_converged=False,
            econ_complete=False,
        )
        save_timing = append_failed_row(row)
        row["comp_excel_save_wall_time_s"] = save_timing["comp_wall_time_s"]
        row["comp_excel_save_py_cpu_total_s"] = save_timing["comp_py_cpu_total_s"]
        return False, row, None

    econ_status, econ_ok_status = wait_for_econ(APCase, Cxs, timeout=TIMEOUT_ECON)
    outputs = get_all_outputs(APCase, Cxs)
    econ_ok = econ_ok_status or econ_ready(outputs)
    tac = compute_TAC(outputs, sample)

    t1 = capture_process_snapshot()
    comp = build_comp_row(diff_process_snapshot(t0, t1))

    row = build_success_row(
        attempt_id=rid,
        input_row=input_row,
        outputs=outputs,
        tac=tac,
        comp=comp,
        run_status=econ_status,
        sim_converged=True,
        econ_complete=econ_ok,
    )
    save_timing = append_success_row(row)
    row["comp_excel_save_wall_time_s"] = save_timing["comp_wall_time_s"]
    row["comp_excel_save_py_cpu_total_s"] = save_timing["comp_py_cpu_total_s"]
    return True, row, tac


def main():
    global STOP_REQUESTED

    _ = get_hardware_info(manual_laptop_model=MANUAL_LAPTOP_MODEL)

    init_workbook()
    success_count, fail_count, total_attempts = load_progress()

    listener = threading.Thread(target=command_listener, daemon=True)
    listener.start()

    APCase, Cxs = connect_case()

    if not run_baseline_check(APCase, Cxs):
        raise RuntimeError("Baseline check failed.")

    print_sampling_start(
        target_samples=TARGET_SAMPLES,
        max_attempts=MAX_ATTEMPTS,
        start_success=success_count,
        start_fail=fail_count,
        start_attempts=total_attempts,
    )

    stopped_by_user = False

    while success_count < TARGET_SAMPLES and total_attempts < MAX_ATTEMPTS:
        total_attempts += 1
        ok, row, tac = execute_attempt(APCase, Cxs, total_attempts)

        update_run_stats(row)

        if ok:
            success_count += 1
            print_attempt_line(
                total_attempts,
                True,
                success_count,
                fail_count,
                wall_s=row.get("comp_wall_time_s"),
                tac=tac.get("TAC") if tac else None,
            )
        else:
            fail_count += 1
            print_attempt_line(
                total_attempts,
                False,
                success_count,
                fail_count,
                wall_s=row.get("comp_wall_time_s"),
                tac=None,
            )

        if STOP_REQUESTED:
            stopped_by_user = True
            break

    summary = run_timing_summary()
    print_final_summary(
        summary,
        success_count,
        fail_count,
        total_attempts,
        stopped_by_user=stopped_by_user,
    )


if __name__ == "__main__":
    main()