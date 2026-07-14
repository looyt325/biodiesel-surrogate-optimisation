import os
from openpyxl import Workbook, load_workbook

from src.biodiesel_sampling.config import EXCEL_FILE
from src.biodiesel_sampling.constants_aspen import OUTPUT_PATHS

input_col_names = [
    "in_reactor_temp_K",
    "in_reactor_restime_s",
    "in_meohcol_stages",
    "in_meohcol_rr",
    "in_meohcol_dist_kgs",
    "in_meohcol_feed_stage",
    "in_washcol_stages",
    "in_estcol_stages",
    "in_estcol_rr",
    "in_estcol_bottom_kgs",
    "in_estcol_feed_stage",
    "in_neutr_temp_K",
    "in_glycrcol_stages",
    "in_glycrcol_rr",
    "in_glycrcol_bottom_kgs",
    "in_glycrcol_feed_stage",
    "in_hx1_temp_K",
    "in_b2_temp_K",
    "in_hx2_temp_K",
]

output_col_names = list(OUTPUT_PATHS.keys())

tac_col_names = [
    "tac_C_T_GBP",
    "tac_CAPEX_2026_GBP",
    "tac_OPEX_annual_GBP",
    "tac_TAC_GBP_per_yr",
    "tac_prod_TAC_GBP_per_kg",
    "tac_fame_purity",
    "tac_fame_kgyr",
    "tac_steam_unit_cost_GBP_per_kg",
    "tac_cooling_water_unit_cost_GBP_per_m3",
    "tac_steam_GBP_per_s",
    "tac_furnace_GBP_per_s",
    "tac_cooling_water_GBP_per_s",
    "tac_feed_GBP_per_s",
    "tac_waste_GBP_per_s",
    "tac_maint_GBP_per_s",
    "tac_elec_GBP_per_s",
]

comp_col_names = [
    "comp_wall_time_s",
    "comp_py_cpu_user_s",
    "comp_py_cpu_system_s",
    "comp_py_cpu_total_s",
    "comp_aspen_cpu_user_s",
    "comp_aspen_cpu_system_s",
    "comp_aspen_cpu_total_s",
    "comp_py_rss_before_mb",
    "comp_py_rss_after_mb",
    "comp_py_rss_delta_mb",
    "comp_aspen_rss_before_mb",
    "comp_aspen_rss_after_mb",
    "comp_aspen_rss_delta_mb",
    "comp_sys_ram_pct_before",
    "comp_sys_ram_pct_after",
    "comp_excel_save_wall_time_s",
    "comp_excel_save_py_cpu_total_s",
]

tail_cols = ["run_status", "sim_converged", "econ_complete", "attempt_id"]

success_fieldnames = input_col_names + output_col_names + tac_col_names + comp_col_names + tail_cols
fail_fieldnames = input_col_names + comp_col_names + tail_cols


def init_workbook():
    if os.path.exists(EXCEL_FILE):
        return
    wb = Workbook()
    ws_success = wb.active
    ws_success.title = "SUCCESS"
    ws_failed = wb.create_sheet("FAILED")
    ws_success.append(success_fieldnames)
    ws_failed.append(fail_fieldnames)
    wb.save(EXCEL_FILE)


def _load():
    wb = load_workbook(EXCEL_FILE)
    return wb, wb["SUCCESS"], wb["FAILED"]


def load_progress():
    wb, ws_success, ws_failed = _load()

    success_rows = max(ws_success.max_row - 1, 0)
    fail_rows = max(ws_failed.max_row - 1, 0)

    attempt_ids = []
    success_attempt_col = success_fieldnames.index("attempt_id") + 1
    fail_attempt_col = fail_fieldnames.index("attempt_id") + 1

    for r in range(2, ws_success.max_row + 1):
        v = ws_success.cell(r, success_attempt_col).value
        if v is not None:
            attempt_ids.append(int(v))

    for r in range(2, ws_failed.max_row + 1):
        v = ws_failed.cell(r, fail_attempt_col).value
        if v is not None:
            attempt_ids.append(int(v))

    total_attempts = max(attempt_ids) if attempt_ids else 0
    return success_rows, fail_rows, total_attempts


def append_success_row(row_dict):
    from src.biodiesel_sampling.runtime_monitor import capture_process_snapshot, diff_process_snapshot
    wb, ws_success, _ = _load()
    t0 = capture_process_snapshot()
    ws_success.append([row_dict.get(c) for c in success_fieldnames])
    wb.save(EXCEL_FILE)
    t1 = capture_process_snapshot()
    return diff_process_snapshot(t0, t1)


def append_failed_row(row_dict):
    from src.biodiesel_sampling.runtime_monitor import capture_process_snapshot, diff_process_snapshot
    wb, _, ws_failed = _load()
    t0 = capture_process_snapshot()
    ws_failed.append([row_dict.get(c) for c in fail_fieldnames])
    wb.save(EXCEL_FILE)
    t1 = capture_process_snapshot()
    return diff_process_snapshot(t0, t1)


def build_comp_row(sample_timing, excel_timing=None):
    row = dict(sample_timing)
    row["comp_excel_save_wall_time_s"] = None
    row["comp_excel_save_py_cpu_total_s"] = None
    if excel_timing is not None:
        row["comp_excel_save_wall_time_s"] = excel_timing["comp_wall_time_s"]
        row["comp_excel_save_py_cpu_total_s"] = excel_timing["comp_py_cpu_total_s"]
    return row


def build_success_row(attempt_id, input_row, outputs, tac, comp, run_status, sim_converged, econ_complete):
    row = dict(input_row)

    for name in output_col_names:
        row[name] = outputs.get(name)

    row["tac_C_T_GBP"] = tac.get("C_T")
    row["tac_CAPEX_2026_GBP"] = tac.get("CAPEX_2026")
    row["tac_OPEX_annual_GBP"] = tac.get("OPEX_annual")
    row["tac_TAC_GBP_per_yr"] = tac.get("TAC")
    row["tac_prod_TAC_GBP_per_kg"] = tac.get("prod_TAC")
    row["tac_fame_purity"] = tac.get("fame_purity")
    row["tac_fame_kgyr"] = tac.get("fame_kgyr")
    row["tac_steam_unit_cost_GBP_per_kg"] = tac.get("steam_unit_cost_gbp_per_kg")
    row["tac_cooling_water_unit_cost_GBP_per_m3"] = tac.get("cooling_water_unit_cost_gbp_per_m3")
    row["tac_steam_GBP_per_s"] = tac.get("opex_steam_gbps")
    row["tac_furnace_GBP_per_s"] = tac.get("opex_furnace_gbps")
    row["tac_cooling_water_GBP_per_s"] = tac.get("opex_cooling_water_gbps")
    row["tac_feed_GBP_per_s"] = tac.get("opex_feed_gbps")
    row["tac_waste_GBP_per_s"] = tac.get("opex_waste_gbps")
    row["tac_maint_GBP_per_s"] = tac.get("opex_maint_gbps")
    row["tac_elec_GBP_per_s"] = tac.get("opex_elec_gbps")

    for c in comp_col_names:
        row[c] = comp.get(c)

    row["run_status"] = run_status
    row["sim_converged"] = sim_converged
    row["econ_complete"] = econ_complete
    row["attempt_id"] = attempt_id
    return row


def build_failed_row(attempt_id, input_row, comp, run_status, sim_converged, econ_complete):
    row = dict(input_row)
    for c in comp_col_names:
        row[c] = comp.get(c)
    row["run_status"] = run_status
    row["sim_converged"] = sim_converged
    row["econ_complete"] = econ_complete
    row["attempt_id"] = attempt_id
    return row