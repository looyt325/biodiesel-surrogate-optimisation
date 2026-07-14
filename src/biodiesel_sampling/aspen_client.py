import os
import time
import clr

from src.biodiesel_sampling.config import (
    ASPEN_BACKUP_FILE,
    ASPEN_DLL_PATH,
    TIMEOUT_SIM,
    TIMEOUT_ECON,
    POLL_INTERVAL,
)
from src.biodiesel_sampling.constants_aspen import INPUT_PATHS, OUTPUT_PATHS, ASPEN_ECON_PATHS
from src.biodiesel_sampling.constants_sampling import BASELINE, sanitize_sample

clr.AddReference(ASPEN_DLL_PATH)
import AspenTech.AspenCxs as Cxs


def connect_case():
    case = Cxs.CxsCase()
    case.CaseFilePath = os.path.abspath(ASPEN_BACKUP_FILE)
    case.AttachToRunningCase()
    case.Visible = True
    case.SuppressDialogs = True
    case.DisplayAlerts = False
    case.Solver.SuppressDialogs = True
    case.Solver.Initialize()
    return case, Cxs


def set_val(APCase, CxsModule, path, value):
    APCase.BatchSet(path, CxsModule.CxsStandardAttributes.Value, float(value))


def get_val(APCase, CxsModule, path):
    try:
        v = APCase.BatchGet(path, CxsModule.CxsStandardAttributes.Value)
        return float(v) if v is not None else None
    except Exception:
        return None


def get_status(APCase):
    try:
        return str(APCase.Status)
    except Exception:
        return "UNKNOWN"


def set_stage_and_link(APCase, CxsModule, stage_key, link_key, value):
    set_val(APCase, CxsModule, INPUT_PATHS[stage_key], value)
    if link_key in INPUT_PATHS:
        set_val(APCase, CxsModule, INPUT_PATHS[link_key], value)


def reinitialize_simulation(APCase):
    try:
        APCase.Solver.Initialize()
        return True
    except Exception:
        return False


def apply_inputs(APCase, CxsModule, sample):
    s = sanitize_sample(sample)

    set_val(APCase, CxsModule, INPUT_PATHS["reactor_temp"], s["reactor_temp"])
    set_val(APCase, CxsModule, INPUT_PATHS["reactor_restime"], s["reactor_restime"])

    set_stage_and_link(APCase, CxsModule, "meohcol_stages", "meohcol_stages_lnk", s["meohcol_stages"])
    set_val(APCase, CxsModule, INPUT_PATHS["meohcol_rr"], s["meohcol_rr"])
    set_val(APCase, CxsModule, INPUT_PATHS["meohcol_dist"], s["meohcol_dist"])
    set_val(APCase, CxsModule, INPUT_PATHS["meohcol_feed_stage"], s["meohcol_feed_stage"])

    set_val(APCase, CxsModule, INPUT_PATHS["washcol_stages"], s["washcol_stages"])

    set_val(APCase, CxsModule, INPUT_PATHS["estcol_stages"], s["estcol_stages"])
    set_val(APCase, CxsModule, INPUT_PATHS["estcol_rr"], s["estcol_rr"])
    set_val(APCase, CxsModule, INPUT_PATHS["estcol_bottom"], s["estcol_bottom"])
    set_val(APCase, CxsModule, INPUT_PATHS["estcol_feed_stage"], s["estcol_feed_stage"])

    set_val(APCase, CxsModule, INPUT_PATHS["neutr_temp"], s["neutr_temp"])

    set_stage_and_link(APCase, CxsModule, "glycrcol_stages", "glycrcol_stages_lnk", s["glycrcol_stages"])
    set_val(APCase, CxsModule, INPUT_PATHS["glycrcol_rr"], s["glycrcol_rr"])
    set_val(APCase, CxsModule, INPUT_PATHS["glycrcol_bottom"], s["glycrcol_bottom"])
    set_val(APCase, CxsModule, INPUT_PATHS["glycrcol_feed_stage"], s["glycrcol_feed_stage"])

    set_val(APCase, CxsModule, INPUT_PATHS["hx1_temp"], s["hx1_temp"])
    set_val(APCase, CxsModule, INPUT_PATHS["b2_temp"], s["b2_temp"])
    set_val(APCase, CxsModule, INPUT_PATHS["hx2_temp"], s["hx2_temp"])


def apply_baseline(APCase, CxsModule):
    apply_inputs(APCase, CxsModule, BASELINE)


def run_solver(APCase):
    APCase.Solver.Run()


def wait_for_sim(APCase, timeout=TIMEOUT_SIM):
    elapsed = 0.0
    while elapsed < timeout:
        s = get_status(APCase)
        su = s.upper()

        if "WARNING" in su or "WARNINGS" in su:
            return s, False
        if "ERROR" in su or "ERRORS" in su:
            return s, False
        if "RESULTS AVAILABLE" in su:
            return s, True

        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

    return f"TIMEOUT ({get_status(APCase)})", False


def wait_for_econ(APCase, CxsModule, timeout=TIMEOUT_ECON):
    elapsed = 0.0
    sentinels = [
        "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Project Capital Cost",
        "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Operating Cost",
    ]

    while elapsed < timeout:
        s = get_status(APCase)
        su = s.upper()

        if "COSTING: EVALUATED" in su:
            time.sleep(2)
            return s, True

        vals = [get_val(APCase, CxsModule, p) for p in sentinels]
        if all(v is not None and v > 0 for v in vals):
            time.sleep(1)
            return s, True

        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

    return f"ECON_TIMEOUT ({get_status(APCase)})", False


def get_all_outputs(APCase, CxsModule):
    outputs = {name: get_val(APCase, CxsModule, path) for name, path in OUTPUT_PATHS.items()}
    econ_outputs = {name: get_val(APCase, CxsModule, path) for name, path in ASPEN_ECON_PATHS.items()}
    outputs.update(econ_outputs)
    return outputs