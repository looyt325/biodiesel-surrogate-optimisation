"""
Shared sampling workflow for the biodiesel Aspen model.

The same workflow is used by:

    run_lhs.py
    run_random.py

Aspen automatically performs sizing and costing after process convergence.
Because the Aspen CXS status does not reliably expose the interface costing
status, the workflow waits for the full economics timeout before reading
equipment sizing results.
"""

import os
import threading

from config import (
    TARGET_SAMPLES,
    MAX_ATTEMPTS,
    TIMEOUT_SIM,
    TIMEOUT_ECON,
    STOP_ON_USER_COMMAND,
)

from simulation import (
    AspenModel,
)

from economics import (
    compute_tac,
)

from output import (
    ExcelResultWriter,
    RuntimeLogger,
    build_input_row,
    add_outputs_to_row,
    add_tac_to_row,
    add_runtime_to_row,
)


# ============================================================================
# USER COMMAND STATE
# ============================================================================

STOP_REQUESTED = False


def command_listener():
    """
    Listen for stop and status commands.
    """

    global STOP_REQUESTED

    while True:
        try:
            command = (
                input()
                .strip()
                .lower()
            )

        except (
            EOFError,
            KeyboardInterrupt,
        ):
            return

        if command == "stop":
            STOP_REQUESTED = True

            print(
                "\nStop requested. "
                "The workflow will stop after "
                "the current sample."
            )

        elif command == "status":
            print(
                "\nSampling workflow is active."
            )


# ============================================================================
# RESULT PATHS
# ============================================================================

def get_method_result_paths(
    method_name,
):
    """
    Return the method result directory and workbook path.
    """

    clean_method_name = (
        str(method_name)
        .strip()
        .lower()
    )

    result_directory = os.path.join(
        "results",
        clean_method_name,
    )

    excel_file = os.path.join(
        result_directory,
        f"{clean_method_name}_results.xlsx",
    )

    return (
        result_directory,
        excel_file,
    )


# ============================================================================
# RUNTIME FALLBACK
# ============================================================================

def create_empty_runtime_columns(
    row,
):
    """
    Add empty runtime fields if monitoring fails.
    """

    completed_row = dict(row)

    empty_fields = [
        "runtime_timestamp",
        "runtime_platform",
        "runtime_processor",
        "runtime_cpu_count_physical",
        "runtime_cpu_count_logical",
        "runtime_cpu_freq_max_mhz",
        "runtime_total_ram_gb",
        "runtime_python_version",

        "comp_wall_time_s",

        "comp_python_cpu_time_s",
        "comp_aspen_cpu_time_s",
        "comp_python_aspen_cpu_time_s",

        "comp_python_cpu_usage_pct",
        "comp_aspen_cpu_usage_pct",
        "comp_python_aspen_cpu_usage_pct",

        "comp_python_ram_usage_pct",
        "comp_aspen_ram_usage_pct",
        "comp_python_aspen_ram_usage_pct",

        "comp_python_rss_mb_start",
        "comp_python_rss_mb_end",

        "comp_aspen_rss_mb_start",
        "comp_aspen_rss_mb_end",

        "comp_python_aspen_rss_mb_start",
        "comp_python_aspen_rss_mb_end",

        "comp_aspen_process_count_start",
        "comp_aspen_process_count_end",

        "comp_excel_save_wall_time_s",
        "comp_excel_save_cpu_time_s",
    ]

    for field_name in empty_fields:
        completed_row.setdefault(
            field_name,
            None,
        )

    return completed_row


def apply_excel_save_timing(
    row,
    save_timing,
):
    """
    Add Excel-save timing to the returned in-memory row.
    """

    completed_row = dict(row)

    completed_row[
        "comp_excel_save_wall_time_s"
    ] = save_timing.get(
        "wall_time_s"
    )

    completed_row[
        "comp_excel_save_cpu_time_s"
    ] = save_timing.get(
        "cpu_time_s"
    )

    return completed_row


# ============================================================================
# FAILED SAMPLE
# ============================================================================

def save_failed_attempt(
    *,
    writer,
    runtime_logger,
    start_snapshot,
    input_row,
    attempt_id,
    run_status,
):
    """
    Build and save one failed sample row.
    """

    try:
        end_snapshot = (
            runtime_logger.capture_snapshot()
        )

        runtime_results = (
            runtime_logger.calculate_interval(
                start_snapshot,
                end_snapshot,
            )
        )

        failed_row = (
            add_runtime_to_row(
                input_row,
                runtime_results,
            )
        )

    except Exception as runtime_error:
        print(
            f"  [{attempt_id}] "
            f"⚠️ Runtime measurement failed: "
            f"{runtime_error}"
        )

        failed_row = (
            create_empty_runtime_columns(
                input_row
            )
        )

    failed_row["run_status"] = (
        str(run_status)
    )

    failed_row["sim_converged"] = (
        False
    )

    failed_row["econ_complete"] = (
        False
    )

    failed_row["attempt_id"] = (
        attempt_id
    )

    failed_row[
        "comp_excel_save_wall_time_s"
    ] = None

    failed_row[
        "comp_excel_save_cpu_time_s"
    ] = None

    save_timing = (
        writer.append_failed_row(
            failed_row
        )
    )

    return apply_excel_save_timing(
        failed_row,
        save_timing,
    )


# ============================================================================
# SUCCESSFUL SAMPLE
# ============================================================================

def save_successful_attempt(
    *,
    writer,
    runtime_logger,
    start_snapshot,
    input_row,
    outputs,
    tac_results,
    attempt_id,
    run_status,
    simulation_ok,
    economics_ok,
):
    """
    Build and save one successful sample row.
    """

    success_row = (
        add_outputs_to_row(
            input_row,
            outputs,
        )
    )

    success_row = (
        add_tac_to_row(
            success_row,
            tac_results,
        )
    )

    try:
        end_snapshot = (
            runtime_logger.capture_snapshot()
        )

        runtime_results = (
            runtime_logger.calculate_interval(
                start_snapshot,
                end_snapshot,
            )
        )

        success_row = (
            add_runtime_to_row(
                success_row,
                runtime_results,
            )
        )

    except Exception as runtime_error:
        print(
            f"  [{attempt_id}] "
            f"⚠️ Runtime measurement failed: "
            f"{runtime_error}"
        )

        success_row = (
            create_empty_runtime_columns(
                success_row
            )
        )

    success_row["run_status"] = (
        str(run_status)
    )

    success_row["sim_converged"] = (
        bool(simulation_ok)
    )

    success_row["econ_complete"] = (
        bool(economics_ok)
    )

    success_row["attempt_id"] = (
        attempt_id
    )

    success_row[
        "comp_excel_save_wall_time_s"
    ] = None

    success_row[
        "comp_excel_save_cpu_time_s"
    ] = None

    save_timing = (
        writer.append_success_row(
            success_row
        )
    )

    return apply_excel_save_timing(
        success_row,
        save_timing,
    )


# ============================================================================
# STARTUP INFORMATION
# ============================================================================

def print_startup_information(
    *,
    method_name,
    sampler,
    excel_file,
    success_count,
    failed_count,
    completed_attempts,
):
    """
    Print the sampling-study configuration.
    """

    print()
    print("=" * 70)
    print("BIODIESEL ASPEN SAMPLING STUDY")
    print("=" * 70)

    print(
        f"Sampling method:    "
        f"{method_name.upper()}"
    )

    print(
        f"Random seed:        "
        f"{sampler.seed}"
    )

    print(
        f"Target successes:   "
        f"{TARGET_SAMPLES}"
    )

    print(
        f"Maximum attempts:   "
        f"{MAX_ATTEMPTS}"
    )

    print(
        f"Existing successes: "
        f"{success_count}"
    )

    print(
        f"Existing failures:  "
        f"{failed_count}"
    )

    print(
        f"Completed attempts: "
        f"{completed_attempts}"
    )

    print(
        f"Economics wait:     "
        f"{TIMEOUT_ECON}s per case"
    )

    print(
        f"Excel output:       "
        f"{excel_file}"
    )

    print("=" * 70)
    print()


# ============================================================================
# MAIN WORKFLOW
# ============================================================================

def run_sampling_study(
    *,
    sampler,
    method_name,
):
    """
    Run one complete Aspen sampling study.
    """

    global STOP_REQUESTED

    STOP_REQUESTED = False

    clean_method_name = (
        str(method_name)
        .strip()
        .lower()
    )

    if (
        clean_method_name
        != sampler.method_name
    ):
        raise ValueError(
            "method_name does not match "
            "sampler.method_name."
        )

    (
        result_directory,
        excel_file,
    ) = get_method_result_paths(
        clean_method_name
    )

    os.makedirs(
        result_directory,
        exist_ok=True,
    )

    writer = ExcelResultWriter(
        excel_file
    )

    (
        success_count,
        failed_count,
        completed_attempts,
    ) = writer.load_progress()

    print_startup_information(
        method_name=clean_method_name,
        sampler=sampler,
        excel_file=excel_file,
        success_count=success_count,
        failed_count=failed_count,
        completed_attempts=completed_attempts,
    )

    if success_count >= TARGET_SAMPLES:
        print(
            "The workbook already contains "
            "the requested number of successful samples."
        )

        return

    if completed_attempts >= MAX_ATTEMPTS:
        print(
            "The workbook has already reached "
            "MAX_ATTEMPTS."
        )

        return

    samples = sampler.generate(
        MAX_ATTEMPTS
    )

    print(
        f"Generated {len(samples)} "
        f"{clean_method_name.upper()} samples."
    )

    runtime_logger = (
        RuntimeLogger()
    )

    runtime_logger.print_detected_aspen_processes()

    model = (
        AspenModel()
    )

    model.connect()

    baseline_ok = (
        model.run_baseline_test()
    )

    if not baseline_ok:
        raise RuntimeError(
            "Startup baseline test failed."
        )

    if STOP_ON_USER_COMMAND:
        listener_thread = (
            threading.Thread(
                target=command_listener,
                daemon=True,
            )
        )

        listener_thread.start()

        print(
            "Type 'stop' to stop after "
            "the current sample."
        )

        print(
            "Type 'status' to confirm "
            "the workflow is active."
        )

    print()
    print("Starting sampling loop.")

    for sample_position in range(
        completed_attempts,
        MAX_ATTEMPTS,
    ):
        if success_count >= TARGET_SAMPLES:
            print(
                "\nTarget successful sample "
                "count reached."
            )

            break

        sample = samples[
            sample_position
        ]

        attempt_id = (
            sample_position + 1
        )

        input_row = (
            build_input_row(
                sample
            )
        )

        print()
        print("-" * 70)

        print(
            f"[{attempt_id}] Running "
            f"{sample['sampling_method'].upper()} "
            f"sample {sample['sample_id']} "
            f"(order "
            f"{sample['sample_order']}"
            f"/{MAX_ATTEMPTS})"
        )

        print("-" * 70)

        sample_start_snapshot = (
            runtime_logger.capture_snapshot()
        )

        reinitialised = (
            model.reinitialise(
                attempt_id
            )
        )

        if not reinitialised:
            failed_count += 1

            save_failed_attempt(
                writer=writer,
                runtime_logger=runtime_logger,
                start_snapshot=(
                    sample_start_snapshot
                ),
                input_row=input_row,
                attempt_id=attempt_id,
                run_status=(
                    "REINITIALISATION_FAILED"
                ),
            )

            continue

        applied_sample = (
            model.apply_inputs(
                sample
            )
        )

        try:
            model.run_solver()

        except Exception as solver_error:
            failed_count += 1

            save_failed_attempt(
                writer=writer,
                runtime_logger=runtime_logger,
                start_snapshot=(
                    sample_start_snapshot
                ),
                input_row=input_row,
                attempt_id=attempt_id,
                run_status=(
                    "SOLVER_RUN_EXCEPTION: "
                    f"{solver_error}"
                ),
            )

            print(
                f"  [{attempt_id}] "
                f"❌ Solver.Run() failed: "
                f"{solver_error}"
            )

            if (
                STOP_REQUESTED
                and STOP_ON_USER_COMMAND
            ):
                break

            continue

        (
            simulation_status,
            simulation_ok,
        ) = model.wait_for_simulation(
            attempt_id,
            timeout=TIMEOUT_SIM,
        )

        if not simulation_ok:
            failed_count += 1

            save_failed_attempt(
                writer=writer,
                runtime_logger=runtime_logger,
                start_snapshot=(
                    sample_start_snapshot
                ),
                input_row=input_row,
                attempt_id=attempt_id,
                run_status=(
                    simulation_status
                ),
            )

            print(
                f"  [{attempt_id}] "
                "❌ Simulation did not converge."
            )

            if (
                STOP_REQUESTED
                and STOP_ON_USER_COMMAND
            ):
                break

            continue

        print(
            f"  [{attempt_id}] "
            "✅ Main simulation converged."
        )

        (
            economics_status,
            economics_ok,
            sizing_outputs,
            economics_detection_method,
        ) = model.wait_for_economics(
            attempt_id,
            timeout=TIMEOUT_ECON,
        )

        print(
            f"  [{attempt_id}] "
            "Economics completion method: "
            f"{economics_detection_method}"
        )

        if not economics_ok:
            failed_count += 1

            save_failed_attempt(
                writer=writer,
                runtime_logger=runtime_logger,
                start_snapshot=(
                    sample_start_snapshot
                ),
                input_row=input_row,
                attempt_id=attempt_id,
                run_status=(
                    economics_status
                ),
            )

            print(
                f"  [{attempt_id}] "
                "❌ Sizing outputs were not "
                "available after the economics wait."
            )

            if (
                STOP_REQUESTED
                and STOP_ON_USER_COMMAND
            ):
                break

            continue

        # Read all outputs only after the complete economics wait.
        outputs = (
            model.get_all_outputs()
        )

        tac_results = (
            compute_tac(
                outputs,
                applied_sample,
            )
        )

        success_row = (
            save_successful_attempt(
                writer=writer,
                runtime_logger=runtime_logger,
                start_snapshot=(
                    sample_start_snapshot
                ),
                input_row=input_row,
                outputs=outputs,
                tac_results=tac_results,
                attempt_id=attempt_id,
                run_status=(
                    f"{economics_status} "
                    f"[economics_wait="
                    f"{TIMEOUT_ECON}s; "
                    f"detected_by="
                    f"{economics_detection_method}]"
                ),
                simulation_ok=True,
                economics_ok=True,
            )
        )

        success_count += 1

        tac_value = (
            tac_results.get("TAC")
            or 0.0
        )

        product_tac = (
            tac_results.get("prod_TAC")
            or 0.0
        )

        fame_purity = (
            tac_results.get("fame_purity")
            or 0.0
        )

        wall_time = (
            success_row.get(
                "comp_wall_time_s"
            )
            or 0.0
        )

        print(
            f"  [{attempt_id}] "
            f"✅ Saved success "
            f"#{success_count}"
        )

        print(
            f"  TAC:         "
            f"£{tac_value:,.0f}/yr"
        )

        print(
            f"  Product TAC: "
            f"£{product_tac:.4f}/kg"
        )

        print(
            f"  FAME purity: "
            f"{fame_purity:.4f}"
        )

        print(
            f"  Wall time:   "
            f"{wall_time:.2f}s"
        )

        print(
            f"  Totals: "
            f"{success_count} success, "
            f"{failed_count} failed"
        )

        if (
            STOP_REQUESTED
            and STOP_ON_USER_COMMAND
        ):
            print(
                "\nStop request acknowledged."
            )

            break

    run_summary = (
        runtime_logger.get_run_summary()
    )

    total_attempts = (
        success_count
        + failed_count
    )

    success_rate = (
        success_count
        / max(total_attempts, 1)
        * 100.0
    )

    run_wall_time = (
        run_summary.get(
            "wall_time_s"
        )
        or 0.0
    )

    python_cpu_time = (
        run_summary.get(
            "python_cpu_time_s"
        )
        or 0.0
    )

    aspen_cpu_time = (
        run_summary.get(
            "aspen_cpu_time_s"
        )
        or 0.0
    )

    combined_cpu_time = (
        run_summary.get(
            "combined_python_aspen_cpu_time_s"
        )
        or 0.0
    )

    print()
    print("=" * 70)
    print("SAMPLING RUN COMPLETE")
    print("=" * 70)

    print(
        f"Sampling method:    "
        f"{clean_method_name.upper()}"
    )

    print(
        f"Total attempts:     "
        f"{total_attempts}"
    )

    print(
        f"Successful samples: "
        f"{success_count}"
    )

    print(
        f"Failed samples:     "
        f"{failed_count}"
    )

    print(
        f"Success rate:       "
        f"{success_rate:.1f}%"
    )

    print(
        f"Workbook:           "
        f"{excel_file}"
    )

    print(
        f"Run wall time:      "
        f"{run_wall_time:.2f}s"
    )

    print(
        f"Python CPU time:    "
        f"{python_cpu_time:.2f}s"
    )

    print(
        f"Aspen CPU time:     "
        f"{aspen_cpu_time:.2f}s"
    )

    print(
        f"Combined CPU time:  "
        f"{combined_cpu_time:.2f}s"
    )

    print("=" * 70)