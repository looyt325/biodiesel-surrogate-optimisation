import os
import time
import json
import clr
try:
    import psutil
except Exception:
    # Fallback minimal psutil shim for environments without psutil installed.
    class _CpuFreq:
        def __init__(self):
            self.max = None
            self.current = None

    class _VMem:
        def __init__(self):
            self.total = 0
            self.percent = 0.0

    class _MemInfo:
        def __init__(self):
            self.rss = 0

    class _Process:
        def __init__(self, pid):
            self.pid = pid

        def memory_info(self):
            return _MemInfo()

    def _cpu_freq():
        return _CpuFreq()

    def _virtual_memory():
        return _VMem()

    def _cpu_count(logical=True):
        try:
            import os
            # best-effort: use os.cpu_count()
            c = os.cpu_count() or 1
            return c if logical else max(1, c // 2)
        except Exception:
            return 1

    def _Process_factory(pid):
        return _Process(pid)

    class _psutil_stub:
        Process = staticmethod(_Process_factory)
        cpu_freq = staticmethod(_cpu_freq)
        virtual_memory = staticmethod(_virtual_memory)
        cpu_count = staticmethod(_cpu_count)

    psutil = _psutil_stub()
import platform
import numpy as np
import threading
from datetime import datetime
from openpyxl import Workbook, load_workbook


clr.AddReference(r'C:\Program Files\AspenTech\AprSystem V15.0\GUI\Xeq\AspenTech.AspenCxs.dll')
import AspenTech.AspenCxs as Cxs



from src.biodiesel_sampling.config import (
    TARGET_SAMPLES,
    MAX_ATTEMPTS,
    EXCEL_FILE,
    RUN_INFO_JSON,
    TIMEOUT_SIM,
    TIMEOUT_ECON,
    POLL_INTERVAL,
    STOP_ON_USER_COMMAND,
    ASPEN_DLL_PATH,
)

from src.biodiesel_sampling.constants_sampling import (
    BOUNDS_CONTINUOUS,
    BOUNDS_INTEGER,
    BASELINE,
)

from src.biodiesel_sampling.constants_economics import *
from src.biodiesel_sampling.constants_aspen import (
    INPUT_PATHS,
    OUTPUT_PATHS,
    ASPEN_ECON_PATHS,
)

from src.biodiesel_sampling.sampling import (
    clamp_feed_stage_tray,
    random_internal_feed_stage,
    sanitize_sample_feed_stages,
    generate_sample,
    build_input_row,
)

from src.biodiesel_sampling.economics import (
    bare_cost_2010_usd,
    Ce,
    mixer_Ls_from_kgs,
    steam_unit_cost_gbp_per_kg,
    steam_cost_gbp_per_s,
    cooling_water_unit_cost_gbp_per_m3,
    cooling_water_cost_gbp_per_s,
    econ_ready,
    compute_TAC,
)



########################################################################
# 1. USER SETTINGS
########################################################################

TARGET_SAMPLES = 5
MAX_ATTEMPTS = 20
EXCEL_FILE = "biodiesel_sampling_results_run5_test.xlsx"
RUN_INFO_JSON = "biodiesel_sampling_results_run5_test_runinfo.json"

TIMEOUT_SIM = 180
TIMEOUT_ECON = 75
POLL_INTERVAL = 1.0

STOP_ON_USER_COMMAND = True

# Optional manual note for reporting exact device model in dissertation/thesis
MANUAL_LAPTOP_MODEL = "Acer Aspire 3 15 (Model A315-44P-R6X2)"




########################################################################
# 10. RUNTIME FLAGS
########################################################################

STOP_REQUESTED = False
PROCESS = psutil.Process(os.getpid())
RUN_WALL_START = time.perf_counter()
RUN_CPU_START = time.process_time()

RUN_STATS = {
    'samples_attempted_this_session': 0,
    'samples_success_this_session': 0,
    'samples_failed_this_session': 0,
    'sum_wall_time_s': 0.0,
    'sum_cpu_time_s': 0.0,
    'sum_excel_save_wall_time_s': 0.0,
    'sum_excel_save_cpu_time_s': 0.0,
    'max_rss_mb': 0.0,
    'peak_system_ram_percent': 0.0
}


########################################################################
# 11. COMPUTATIONAL COST HELPERS
########################################################################

########################################################################
# REVISED COMPUTATIONAL COST TRACKING
# Measures: Python process + Aspen process separately
# Does NOT measure system-wide CPU (avoids contamination from other apps)
########################################################################

PYTHON_PROCESS = psutil.Process(os.getpid())

def find_aspen_process():
    """Find Aspen's OS process by name. Returns psutil.Process or None."""
    ASPEN_EXE_NAMES = {'aspenplus.exe', 'aprsystem.exe', 'apmplus.exe', 'aspentech.exe'}
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            if proc.info['name'].lower() in ASPEN_EXE_NAMES:
                return psutil.Process(proc.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return None

ASPEN_PROCESS = find_aspen_process()
print(f"Python PID: {PYTHON_PROCESS.pid}")
print(f"Aspen  PID: {ASPEN_PROCESS.pid if ASPEN_PROCESS else 'NOT FOUND'}")


def get_hardware_info():
    """Called once at startup. Returns machine spec dict."""
    cpu_freq = psutil.cpu_freq()
    vm       = psutil.virtual_memory()
    return {
        "timestamp":            datetime.now().isoformat(),
        "platform":             platform.platform(),
        "processor":            platform.processor(),
        "machine_model":        MANUAL_LAPTOP_MODEL,
        "cpu_count_physical":   psutil.cpu_count(logical=False),
        "cpu_freq_max_mhz":     round(cpu_freq.max, 1) if cpu_freq else None,
        "total_ram_gb":         round(vm.total / (1024**3), 2),
        "python_version":       platform.python_version(),
    }


def capture_process_snapshot():
    """
    Capture CPU times and RSS for Python and Aspen at this moment.
    CPU times are CUMULATIVE — subtract start from end to get delta.
    RSS = Resident Set Size = physical RAM used by that process.

    NOTE: cpu_time_s here is Python-only (time.process_time).
    Aspen CPU is captured separately via ASPEN_PROCESS.cpu_times().
    Do NOT use psutil.cpu_percent() — that measures ALL processes system-wide.
    """
    wall  = time.perf_counter()
    py_cpu = time.process_time()   # Python process only

    try:
        py_rss = PYTHON_PROCESS.memory_info().rss / (1024**2)  # MB
    except Exception:
        py_rss = 0.0

    try:
        aspen_cpu_times = ASPEN_PROCESS.cpu_times() if ASPEN_PROCESS else None
        aspen_rss = ASPEN_PROCESS.memory_info().rss / (1024**2) \
                    if ASPEN_PROCESS else 0.0
        aspen_cpu_user   = aspen_cpu_times.user   if aspen_cpu_times else 0.0
        aspen_cpu_system = aspen_cpu_times.system if aspen_cpu_times else 0.0
    except Exception:
        aspen_cpu_user = aspen_cpu_system = aspen_rss = 0.0

    return {
        'wall':            wall,
        'py_cpu':          py_cpu,
        'py_rss_mb':       py_rss,
        'aspen_cpu_user':  aspen_cpu_user,
        'aspen_cpu_system':aspen_cpu_system,
        'aspen_rss_mb':    aspen_rss,
        'ram_pct':         psutil.virtual_memory().percent,  # system-wide, informational only
    }


def diff_process_snapshot(start, end):
    """
    Compute deltas between two snapshots.
    All CPU times are in seconds.
    wall_time_s    = elapsed clock time (includes waiting for Aspen)
    py_cpu_time_s  = CPU seconds consumed by Python process only
    aspen_cpu_time_s = CPU seconds consumed by Aspen process only
    """
    return {
        'wall_time_s':         round(end['wall']   - start['wall'],   3),
        'py_cpu_time_s':       round(end['py_cpu'] - start['py_cpu'], 3),
        'aspen_cpu_user_s':    round(end['aspen_cpu_user']   - start['aspen_cpu_user'],   3),
        'aspen_cpu_system_s':  round(end['aspen_cpu_system'] - start['aspen_cpu_system'], 3),
        'aspen_cpu_total_s':   round(
            (end['aspen_cpu_user']   - start['aspen_cpu_user']) +
            (end['aspen_cpu_system'] - start['aspen_cpu_system']), 3),
        'py_rss_before_mb':    round(start['py_rss_mb'],   1),
        'py_rss_after_mb':     round(end['py_rss_mb'],     1),
        'py_rss_delta_mb':     round(end['py_rss_mb'] - start['py_rss_mb'], 1),
        'aspen_rss_mb':        round(end['aspen_rss_mb'],  1),
        'ram_pct_before':      start['ram_pct'],
        'ram_pct_after':       end['ram_pct'],
    }

def blank_comp_row():
    return {k: None for k in comp_col_names}


def build_comp_row_from_timing(timing):
    return {
        'comp_wall_time_s': timing.get('wall_time_s'),
        'comp_py_cpu_time_s': timing.get('py_cpu_time_s'),
        'comp_aspen_cpu_user_s': timing.get('aspen_cpu_user_s'),
        'comp_aspen_cpu_system_s': timing.get('aspen_cpu_system_s'),
        'comp_aspen_cpu_total_s': timing.get('aspen_cpu_total_s'),
        'comp_py_rss_before_mb': timing.get('py_rss_before_mb'),
        'comp_py_rss_after_mb': timing.get('py_rss_after_mb'),
        'comp_py_rss_delta_mb': timing.get('py_rss_delta_mb'),
        'comp_aspen_rss_mb': timing.get('aspen_rss_mb'),
        'comp_ram_pct_before': timing.get('ram_pct_before'),
        'comp_ram_pct_after': timing.get('ram_pct_after'),
    }


def merge_comp_rows(base_row, extra_row):
    merged = dict(base_row)
    for k in comp_col_names:
        v = extra_row.get(k)
        if v is not None:
            merged[k] = v
    return merged

########################################################################
# 12. TERMINAL COMMAND LISTENER
########################################################################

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
            print("\n[CMD] Stop requested. Will stop after current sample finishes.")
        elif cmd == "status":
            print("\n[CMD] Script is alive.")
        elif cmd == "cost":
            print(json.dumps(run_timing_summary(), indent=2))
        elif cmd:
            print(f"\n[CMD] Unknown command: {cmd} | available: stop, status, cost")


########################################################################
# 13. GENERIC HELPERS
########################################################################

def bare_cost_2010_usd(equip_type, S):
    if S is None or S <= 0:
        return 0.0
    p = EQ_PARAMS[equip_type]
    return p['FM'] * (p['a'] + p['b'] * (S ** p['n']))


def Ce(equip_type, S):
    if S is None or S <= 0:
        return 0.0
    base_cost_usd_2010 = bare_cost_2010_usd(equip_type, S)
    return base_cost_usd_2010 * CEPCI_RATIO * LOCATION_FACTOR_2026_UK * USD_TO_GBP


def mixer_Ls_from_kgs(kgs, gcc):
    if not kgs or not gcc or gcc <= 0:
        return 0.0
    return (kgs / (gcc * GCC_TO_KGM3)) * 1000


def set_val(path, value):
    try:
        APCase.BatchSet(path, Cxs.CxsStandardAttributes.Value, float(value))
    except Exception as e:
        print(f"  âš ï¸ Set error {path}: {e}")


def get_val(path):
    try:
        v = APCase.BatchGet(path, Cxs.CxsStandardAttributes.Value)
        return float(v) if v is not None else None
    except:
        return None


def get_status():
    try:
        return str(APCase.Status)
    except:
        return "UNKNOWN"


def set_stage_and_link(stage_key, link_key, value):
    set_val(INPUT_PATHS[stage_key], value)
    if link_key in INPUT_PATHS:
        set_val(INPUT_PATHS[link_key], value)


def reinitialize_simulation(run_id="REINIT"):
    print(f"  [{run_id}] Reinitializing simulation...")
    try:
        APCase.Solver.Initialize()
        return True
    except Exception as e:
        print(f"  [{run_id}] âš ï¸ Reinitialize failed: {e}")
        return False


########################################################################
# 14. FEED STAGE HELPERS
########################################################################

def clamp_feed_stage_tray(feed_stage, nstage):
    n = int(nstage)
    if n <= 2:
        return 2
    return max(2, min(int(feed_stage), n - 1))


def random_internal_feed_stage(nstage):
    n = int(nstage)
    if n <= 2:
        return 2
    return int(np.random.randint(2, n))


########################################################################
# 15. UTILITY COST HELPERS
########################################################################

def steam_unit_cost_gbp_per_kg():
    fuel_term = NATURAL_GAS_GBP_PER_KWH * ((LATENT_HEAT_STEAM_KJ_PER_KG / 3600.0) / BOILER_EFFICIENCY)
    power_credit = ELECTRICITY_GBP_PER_KWH * TURBINE_EFFICIENCY * (TURBINE_ENTHALPY_DROP_KJ_PER_KG / 3600.0)
    return fuel_term - power_credit


def steam_cost_gbp_per_s(Q_reb_W):
    if Q_reb_W is None or Q_reb_W <= 0:
        return 0.0
    m_steam_kg_per_s = Q_reb_W / (LATENT_HEAT_STEAM_KJ_PER_KG * KJ_TO_J)
    return m_steam_kg_per_s * steam_unit_cost_gbp_per_kg()


def cooling_water_unit_cost_gbp_per_m3():
    return CW_PUMPING_ENERGY_KWH_PER_M3 * ELECTRICITY_GBP_PER_KWH + CW_MAKEUP_WATER_GBP_PER_M3


def cooling_water_cost_gbp_per_s(Q_cond_W):
    if Q_cond_W is None or Q_cond_W <= 0:
        return 0.0
    m3_per_s = Q_cond_W / (CW_RHOCP_KJ_PER_M3K * KJ_TO_J * CW_DELTA_T_K)
    return m3_per_s * cooling_water_unit_cost_gbp_per_m3()


########################################################################
# 16. ECONOMICS READINESS HELPERS
########################################################################

def get_all_outputs():
    outputs = {name: get_val(path) for name, path in OUTPUT_PATHS.items()}
    econ_outputs = {name: get_val(path) for name, path in ASPEN_ECON_PATHS.items()}
    outputs.update(econ_outputs)
    return outputs


def econ_ready(outputs):
    sizing_keys = [
        'mass_glycrcol_lbs',
        'mass_estcol_lbs',
        'mass_meohcol_lbs',
        'diam_glycrcol_m',
        'diam_estcol_m',
        'diam_meohcol_m',
        'area_hx1',
        'area_hx2',
        'area_b2',
        'area_reb_glycrcol',
        'area_reb_estcol',
        'area_reb_meohcol'
    ]
    econ_keys = [
        'aspen_total_project_capital_cost',
        'aspen_total_operating_cost',
        'aspen_total_utilities_cost'
    ]
    return any(outputs.get(k) is not None for k in sizing_keys + econ_keys)


########################################################################
# 17. STATUS WAITERS
########################################################################

def wait_for_sim(run_id, timeout=TIMEOUT_SIM):
    last_status = ""
    elapsed = 0.0

    while elapsed < timeout:
        s = get_status()
        if s != last_status:
            print(f"  [{run_id}] {elapsed:>6.0f}s  {s}")
            last_status = s

        s_upper = s.upper()

        # Reject any explicit Aspen error status
        if "ERROR" in s_upper or "ERRORS" in s_upper:
            return s, False

        # Reject warning-containing "results available" states
        if "RESULTS AVAILABLE" in s_upper:
            has_warning = ("WARNING" in s_upper or "WARNINGS" in s_upper)
            sim_ok = not has_warning
            return s, sim_ok

        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

    s = get_status()
    print(f"  [{run_id}] TIMEOUT after {timeout}s — last: {s}")
    return f"TIMEOUT ({s})", False


def wait_for_econ(run_id, timeout=TIMEOUT_ECON):
    elapsed          = 0.0
    last_status      = ""
    manually_triggered = False

    ECON_SENTINEL_PATHS = [
        "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Project Capital Cost",
        "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Operating Cost",
    ]

    while elapsed < timeout:
        s = get_status()
        if s != last_status:
            print(f"  [{run_id}] econ {elapsed:>6.0f}s  {s}")
            last_status = s

        s_upper = s.upper()

        # Primary exit: status string confirms completion
        if "COSTING: EVALUATED" in s_upper:
            time.sleep(5)   # flush delay
            print(f"  [{run_id}] ✅ Econ done via status ({elapsed:.0f}s)")
            return s, True

        # Secondary exit: sentinel paths become available
        # This catches cases where status string lags but data is ready
        sentinel_vals = [get_val(p) for p in ECON_SENTINEL_PATHS]
        if all(v is not None and v > 0 for v in sentinel_vals):
            time.sleep(3)   # small flush delay
            print(f"  [{run_id}] ✅ Econ done via sentinel paths ({elapsed:.0f}s) "
                  f"— TPC=£{sentinel_vals[0]:,.0f}")
            return s, True

        # Manual trigger
        if "RESULTS AVAILABLE" in s_upper and not manually_triggered \
                and elapsed >= 15:
            print(f"  [{run_id}] Triggering economics manually...")
            try:
                APCase.Costing.Run()
                manually_triggered = True
            except Exception as e:
                print(f"  [{run_id}] ⚠️ Costing trigger failed: {e}")
                return s, False

        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

    return f"ECON_TIMEOUT ({get_status()})", False


########################################################################
# 18. INPUT APPLICATION
########################################################################

def sanitize_sample_feed_stages(s):
    s['meohcol_feed_stage'] = clamp_feed_stage_tray(s['meohcol_feed_stage'], s['meohcol_stages'])
    s['estcol_feed_stage'] = clamp_feed_stage_tray(s['estcol_feed_stage'], s['estcol_stages'])
    s['glycrcol_feed_stage'] = clamp_feed_stage_tray(s['glycrcol_feed_stage'], s['glycrcol_stages'])
    return s


def apply_inputs(s):
    s = sanitize_sample_feed_stages(dict(s))

    set_val(INPUT_PATHS['reactor_temp'],         s['reactor_temp'])
    set_val(INPUT_PATHS['reactor_restime'],      s['reactor_restime'])

    set_stage_and_link('meohcol_stages', 'meohcol_stages_lnk', s['meohcol_stages'])
    set_val(INPUT_PATHS['meohcol_rr'],           s['meohcol_rr'])
    set_val(INPUT_PATHS['meohcol_dist'],         s['meohcol_dist'])
    set_val(INPUT_PATHS['meohcol_feed_stage'],   s['meohcol_feed_stage'])

    set_val(INPUT_PATHS['washcol_stages'],       s['washcol_stages'])

    set_val(INPUT_PATHS['estcol_stages'],        s['estcol_stages'])
    set_val(INPUT_PATHS['estcol_rr'],            s['estcol_rr'])
    set_val(INPUT_PATHS['estcol_bottom'],        s['estcol_bottom'])
    set_val(INPUT_PATHS['estcol_feed_stage'],    s['estcol_feed_stage'])

    set_val(INPUT_PATHS['neutr_temp'],           s['neutr_temp'])

    set_stage_and_link('glycrcol_stages', 'glycrcol_stages_lnk', s['glycrcol_stages'])
    set_val(INPUT_PATHS['glycrcol_rr'],          s['glycrcol_rr'])
    set_val(INPUT_PATHS['glycrcol_bottom'],      s['glycrcol_bottom'])
    set_val(INPUT_PATHS['glycrcol_feed_stage'],  s['glycrcol_feed_stage'])

    set_val(INPUT_PATHS['hx1_temp'],             s['hx1_temp'])
    set_val(INPUT_PATHS['b2_temp'],              s['b2_temp'])
    set_val(INPUT_PATHS['hx2_temp'],             s['hx2_temp'])


def apply_baseline():
    b = dict(BASELINE)
    b = sanitize_sample_feed_stages(b)
    apply_inputs(b)




########################################################################
# 20. DATA PACKING HELPERS
########################################################################

def build_input_row(sample):
    return {
        'in_reactor_temp_K':         round(sample['reactor_temp'], 3),
        'in_reactor_restime_s':      round(sample['reactor_restime'], 1),
        'in_meohcol_stages':         sample['meohcol_stages'],
        'in_meohcol_rr':             round(sample['meohcol_rr'], 4),
        'in_meohcol_dist_kgs':       round(sample['meohcol_dist'], 6),
        'in_meohcol_feed_stage':     sample['meohcol_feed_stage'],
        'in_washcol_stages':         sample['washcol_stages'],
        'in_estcol_stages':          sample['estcol_stages'],
        'in_estcol_rr':              round(sample['estcol_rr'], 4),
        'in_estcol_bottom_kgs':      round(sample['estcol_bottom'], 6),
        'in_estcol_feed_stage':      sample['estcol_feed_stage'],
        'in_neutr_temp_K':           round(sample['neutr_temp'], 3),
        'in_glycrcol_stages':        sample['glycrcol_stages'],
        'in_glycrcol_rr':            round(sample['glycrcol_rr'], 4),
        'in_glycrcol_bottom_kgs':    round(sample['glycrcol_bottom'], 6),
        'in_glycrcol_feed_stage':    sample['glycrcol_feed_stage'],
        'in_hx1_temp_K':             round(sample['hx1_temp'], 3),
        'in_b2_temp_K':              round(sample['b2_temp'], 3),
        'in_hx2_temp_K':             round(sample['hx2_temp'], 3),
    }


########################################################################
# 21. TAC CALCULATION
########################################################################

def compute_TAC(o, s):
    try:
        ntrays_glycrcol = max(int(s['glycrcol_stages']) - 2, 0)
        ntrays_estcol = max(int(s['estcol_stages']) - 2, 0)
        ntrays_meohcol = max(int(s['meohcol_stages']) - 2, 0)

        mass_glycrcol_kg = (o.get('mass_glycrcol_lbs') or 0) * LBS_TO_KG
        mass_estcol_kg = (o.get('mass_estcol_lbs') or 0) * LBS_TO_KG
        mass_meohcol_kg = (o.get('mass_meohcol_lbs') or 0) * LBS_TO_KG
        mass_washcol_kg = (o.get('mass_washcol_lbs') or 0) * LBS_TO_KG
        if mass_washcol_kg <= 0: mass_washcol_kg = mass_estcol_kg * washcol_factor


        vol_rd_glycrcol_m3 = (o.get('vol_rd_glycrcol_L') or 0) * L_TO_M3
        vol_rd_estcol_m3 = (o.get('vol_rd_estcol_L') or 0) * L_TO_M3
        vol_rd_meohcol_m3 = (o.get('vol_rd_meohcol_L') or 0) * L_TO_M3
        vol_filter_m3 = (o.get('vol_filter_L') or 0) * L_TO_M3
        vol_neutr_m3 = (o.get('vol_neutr_L') or 0) * L_TO_M3
        vol_reactor_m3 = (o.get('vol_reactor_L') or 0) * L_TO_M3

        flow_pump1_ls = (o.get('flow_pump1_m3hr') or 0) * M3HR_TO_LS
        flow_pump2_ls = (o.get('flow_pump2_m3hr') or 0) * M3HR_TO_LS
        flow_pump3_ls = (o.get('flow_pump3_m3hr') or 0) * M3HR_TO_LS

        mix1_ls = mixer_Ls_from_kgs(o.get('mix1_kgs'), o.get('rho_mix1_gcc'))
        mix3_ls = mixer_Ls_from_kgs(o.get('mix3_kgs'), o.get('rho_mix3_gcc'))
        stream2_ls = mixer_Ls_from_kgs(o.get('stream2_kgs'), o.get('rho_stream2_gcc'))

        furnace_MW = abs(o.get('reb_estcol_W') or 0) * W_TO_MW

        capex = {
            'PV_GLYCRCOL':    Ce('pressure_vessel', mass_glycrcol_kg),
            'PV_ESTCOL':      Ce('pressure_vessel', mass_estcol_kg),
            'PV_MEOHCOL':     Ce('pressure_vessel', mass_meohcol_kg),
            'PV_WASHCOL':     Ce('pressure_vessel', mass_washcol_kg),
            'TRAYS_GLYCRCOL': Ce('sieve_tray', o.get('diam_glycrcol_m') or 0) * ntrays_glycrcol,
            'TRAYS_ESTCOL':   Ce('sieve_tray', o.get('diam_estcol_m') or 0) * ntrays_estcol,
            'TRAYS_MEOHCOL':  Ce('sieve_tray', o.get('diam_meohcol_m') or 0) * ntrays_meohcol,
            'REB_GLYCRCOL':   Ce('reboiler_kettle', o.get('area_reb_glycrcol') or 0),
            'REB_MEOHCOL':    Ce('reboiler_kettle', o.get('area_reb_meohcol') or 0),
            'REB_ESTCOL':     Ce('reboiler_kettle', o.get('area_reb_estcol') or 0),
            'FURNACE_ESTCOL': Ce('furnace', furnace_MW),
            'COND_GLYCRCOL':  Ce('condenser_tube', o.get('area_cond_glycrcol') or 0),
            'COND_ESTCOL':    Ce('condenser_tube', o.get('area_cond_estcol') or 0),
            'COND_MEOHCOL':   Ce('condenser_tube', o.get('area_cond_meohcol') or 0),
            'HX1':            Ce('heat_exchanger', o.get('area_hx1') or 0),
            'HX2':            Ce('heat_exchanger', o.get('area_hx2') or 0),
            'B2':             Ce('heat_exchanger', o.get('area_b2') or 0),
            'RD_GLYCRCOL':    Ce('reflux_drum', vol_rd_glycrcol_m3),
            'RD_ESTCOL':      Ce('reflux_drum', vol_rd_estcol_m3),
            'RD_MEOHCOL':     Ce('reflux_drum', vol_rd_meohcol_m3),
            'FILTER':         Ce('filter', vol_filter_m3),
            'REACTOR_MAIN':   Ce('reactor_jacketed', vol_reactor_m3),
            'REACTOR_NEUTR':  Ce('reactor_jacketed', vol_neutr_m3),
            'PUMP1':          Ce('pump_centrifugal', flow_pump1_ls),
            'PUMP2':          Ce('pump_centrifugal', flow_pump2_ls),
            'PUMP3':          Ce('pump_centrifugal', flow_pump3_ls),
            'MIX1':           Ce('static_mixer', mix1_ls),
            'MIX3':           Ce('static_mixer', mix3_ls),
            'STREAM2_MIX':    Ce('static_mixer', stream2_ls),
        }

        C_T = sum(capex.values())
        CAPEX_2026 = LANG_FACTOR * C_T

        Qr_steam_W = abs(o.get('reb_glycrcol_W') or 0) + abs(o.get('reb_meohcol_W') or 0)
        Qr_furnace_W = abs(o.get('reb_estcol_W') or 0)

        Qc_total_W = (
            abs(o.get('cond_glycrcol_W') or 0) +
            abs(o.get('cond_estcol_W') or 0) +
            abs(o.get('cond_meohcol_W') or 0)
        )

        C_S = steam_cost_gbp_per_s(Qr_steam_W)
        C_H = Qr_furnace_W * COST_FURNACE_GBP_PER_J
        C_CW = cooling_water_cost_gbp_per_s(Qc_total_W)

        C_F = (
            (o.get('meoh_feed_kgs') or 0) * PRICE_MEOH_GBP_PER_KG +
            (o.get('naoh_feed_kgs') or 0) * PRICE_NAOH_GBP_PER_KG +
            (o.get('oil_feed_kgs') or 0) * PRICE_OIL_GBP_PER_KG +
            (o.get('h3po4_feed_kgs') or 0) * PRICE_H3PO4_GBP_PER_KG +
            (o.get('water_feed_kgs') or 0) * PRICE_WATER_GBP_PER_KG
        )

        F_W = (
            (o.get('meohwat_kgs') or 0) +
            (o.get('watmeoh_kgs') or 0) +
            (o.get('solids_kgs') or 0)
        )
        C_W = F_W * WASTE_DISPOSAL_GBP_PER_KG

        C_M = MAINTENANCE_FACTOR * CAPEX_2026 / (OPEX_HOURS_PER_YR * 3600)

        W_pump_kW = (
            abs(o.get('pump1_W') or 0) +
            abs(o.get('pump2_W') or 0) +
            abs(o.get('pump3_W') or 0)
        ) * W_TO_KW
        C_E = W_pump_kW * (COST_ELEC_GBP_PER_KWH / 3600)

        OPEX_per_s = C_S + C_H + C_CW + C_F + C_W + C_M + C_E
        OPEX_annual = OPEX_per_s * OPEX_HOURS_PER_YR * 3600
        TAC = CAPEX_2026 * CRF + OPEX_annual

        fame_kgyr = (o.get('fame_total_kgs') or 0) * OPEX_HOURS_PER_YR * 3600
        prod_TAC = TAC / fame_kgyr if fame_kgyr > 0 else None

        fame_sum = sum(o.get(k) or 0 for k in [
            'fame_methyl_o_kgs', 'fame_methyl_p_kgs', 'fame_methyl_m_kgs',
            'fame_methyl_s_kgs', 'fame_methy_li_kgs'
        ])
        fame_total = o.get('fame_total_kgs') or 0
        fame_purity = fame_sum / fame_total if fame_total > 0 else None

        return {
            'C_T': C_T,
            'CAPEX_2026': CAPEX_2026,
            'OPEX_annual': OPEX_annual,
            'TAC': TAC,
            'prod_TAC': prod_TAC,
            'fame_purity': fame_purity,
            'fame_kgyr': fame_kgyr,
            'steam_unit_cost_gbp_per_kg': steam_unit_cost_gbp_per_kg(),
            'cooling_water_unit_cost_gbp_per_m3': cooling_water_unit_cost_gbp_per_m3(),
            'opex_steam_gbps': C_S,
            'opex_furnace_gbps': C_H,
            'opex_cooling_water_gbps': C_CW,
            'opex_feed_gbps': C_F,
            'opex_waste_gbps': C_W,
            'opex_maint_gbps': C_M,
            'opex_elec_gbps': C_E
        }

    except Exception as e:
        print(f"  âš ï¸ TAC error: {e}")
        return {k: None for k in [
            'C_T', 'CAPEX_2026', 'OPEX_annual', 'TAC', 'prod_TAC',
            'fame_purity', 'fame_kgyr',
            'steam_unit_cost_gbp_per_kg', 'cooling_water_unit_cost_gbp_per_m3',
            'opex_steam_gbps', 'opex_furnace_gbps', 'opex_cooling_water_gbps',
            'opex_feed_gbps', 'opex_waste_gbps', 'opex_maint_gbps', 'opex_elec_gbps'
        ]}


########################################################################
# 22. BASE CASE TEST
########################################################################

def run_startup_baseline_test():
    print("\n" + "=" * 60)
    print("  STARTUP BASE CASE TEST")
    print("=" * 60)

    reinitialize_simulation("BASETEST")
    apply_baseline()

    try:
        APCase.Solver.Run()
    except Exception as e:
        print(f"  [BASETEST] âŒ Solver.Run() failed: {e}")
        return False

    sim_status, sim_ok = wait_for_sim("BASETEST", timeout=TIMEOUT_SIM)
    if not sim_ok:
        print(f"  [BASETEST] âŒ Base case simulation failed: {sim_status}")
        return False

    print("  [BASETEST] âœ… Base case simulation OK")
    econ_status, econ_ok_status = wait_for_econ("BASETEST", timeout=TIMEOUT_ECON)

    outputs = get_all_outputs()
    econ_ok_outputs = econ_ready(outputs)
    econ_ok = econ_ok_status or econ_ok_outputs

    print(f"  [BASETEST] Status: {econ_status}")
    print(f"  [BASETEST] REACOUT temp = {outputs.get('reacout_temp_K')}")
    print(f"  [BASETEST] FAME flow = {outputs.get('fame_total_kgs')}")
    print(f"  [BASETEST] Glycerol purity = {outputs.get('glycerol_purity')}")
    print(f"  [BASETEST] Econ complete = {econ_ok}")
    print("=" * 60 + "\n")

    return True


########################################################################
# 23. EXCEL SETUP
########################################################################

input_col_names = [
    'in_reactor_temp_K', 'in_reactor_restime_s',
    'in_meohcol_stages', 'in_meohcol_rr', 'in_meohcol_dist_kgs', 'in_meohcol_feed_stage',
    'in_washcol_stages',
    'in_estcol_stages', 'in_estcol_rr', 'in_estcol_bottom_kgs', 'in_estcol_feed_stage',
    'in_neutr_temp_K',
    'in_glycrcol_stages', 'in_glycrcol_rr', 'in_glycrcol_bottom_kgs', 'in_glycrcol_feed_stage',
    'in_hx1_temp_K', 'in_b2_temp_K', 'in_hx2_temp_K',
]

output_col_names = list(OUTPUT_PATHS.keys())

tac_col_names = [
    'tac_C_T_GBP',
    'tac_CAPEX_2026_GBP',
    'tac_OPEX_annual_GBP',
    'tac_TAC_GBP_per_yr',
    'tac_prod_TAC_GBP_per_kg',
    'tac_fame_purity',
    'tac_fame_kgyr',
    'tac_steam_unit_cost_GBP_per_kg',
    'tac_cooling_water_unit_cost_GBP_per_m3',
    'tac_steam_GBP_per_s',
    'tac_furnace_GBP_per_s',
    'tac_cooling_water_GBP_per_s',
    'tac_feed_GBP_per_s',
    'tac_waste_GBP_per_s',
    'tac_maint_GBP_per_s',
    'tac_elec_GBP_per_s'
]

comp_col_names = [
    'comp_wall_time_s',          # total elapsed clock time per run
    'comp_py_cpu_time_s',        # Python process CPU only
    'comp_aspen_cpu_user_s',     # Aspen user-mode CPU
    'comp_aspen_cpu_system_s',   # Aspen kernel-mode CPU
    'comp_aspen_cpu_total_s',    # Aspen total CPU (user + system)
    'comp_py_rss_before_mb',     # Python RAM before run
    'comp_py_rss_after_mb',      # Python RAM after run
    'comp_py_rss_delta_mb',      # Python RAM change
    'comp_aspen_rss_mb',         # Aspen RAM at end of run
    'comp_ram_pct_before',       # System RAM % before (informational)
    'comp_ram_pct_after',        # System RAM % after (informational)
]

common_tail_cols = ['run_status', 'sim_converged', 'econ_complete', 'attempt_id']

success_fieldnames = input_col_names + output_col_names + tac_col_names + comp_col_names + common_tail_cols
fail_fieldnames = input_col_names + comp_col_names + ['run_status', 'sim_converged', 'econ_complete', 'attempt_id']


def init_or_load_workbook():
    if os.path.exists(EXCEL_FILE):
        wb_local = load_workbook(EXCEL_FILE)
        ws_success_local = wb_local["SUCCESS"]
        ws_failed_local = wb_local["FAILED"]
        print(f"Resuming existing workbook: {EXCEL_FILE}")
    else:
        wb_local = Workbook()
        ws_success_local = wb_local.active
        ws_success_local.title = "SUCCESS"
        ws_failed_local = wb_local.create_sheet("FAILED")
        ws_success_local.append(success_fieldnames)
        ws_failed_local.append(fail_fieldnames)
        wb_local.save(EXCEL_FILE)
        print(f"Created new workbook: {EXCEL_FILE}")
    return wb_local, ws_success_local, ws_failed_local


wb, ws_success, ws_failed = init_or_load_workbook()


def append_success_row(row_dict):
    save_start = capture_process_snapshot()
    ws_success.append([row_dict.get(c) for c in success_fieldnames])
    wb.save(EXCEL_FILE)
    save_end = capture_process_snapshot()
    return diff_process_snapshot(save_start, save_end)


def append_fail_row(row_dict):
    save_start = capture_process_snapshot()
    ws_failed.append([row_dict.get(c) for c in fail_fieldnames])
    wb.save(EXCEL_FILE)
    save_end = capture_process_snapshot()
    return diff_process_snapshot(save_start, save_end)


def load_progress():
    success_rows = max(ws_success.max_row - 1, 0)
    fail_rows = max(ws_failed.max_row - 1, 0)

    attempt_ids = []

    success_attempt_col = success_fieldnames.index('attempt_id') + 1
    fail_attempt_col = fail_fieldnames.index('attempt_id') + 1

    for r in range(2, ws_success.max_row + 1):
        v = ws_success.cell(r, success_attempt_col).value
        if v is not None:
            attempt_ids.append(int(v))

    for r in range(2, ws_failed.max_row + 1):
        v = ws_failed.cell(r, fail_attempt_col).value
        if v is not None:
            attempt_ids.append(int(v))

    total_attempts_local = max(attempt_ids) if attempt_ids else 0
    return success_rows, fail_rows, total_attempts_local


########################################################################
# 24. ASPEN CONNECTION
########################################################################

APCase = Cxs.CxsCase()
APCase.CaseFilePath = os.path.abspath('Biodiesel Production from Vegetable Oil$backup.bkp')
APCase.AttachToRunningCase()
APCase.Visible = True
APCase.SuppressDialogs = True
APCase.DisplayAlerts = False
APCase.Solver.SuppressDialogs = True
APCase.Solver.Initialize()


########################################################################
# 25. STARTUP INFO
########################################################################

hardware_info = get_hardware_info()

print("=" * 60)
print("  ECONOMICS BASIS: GBP (Â£)")
print(f"  CEPCI 2010 = {CEPCI_2010}")
print(f"  CEPCI 2026 = {CEPCI_2026}")
print(f"  CEPCI ratio = {CEPCI_RATIO:.4f}")
print(f"  USD_TO_GBP = {USD_TO_GBP:.4f}")
print(f"  EUR_TO_GBP = {EUR_TO_GBP:.4f}")
print(f"  Lang factor = {LANG_FACTOR:.4f}")
print(f"  Location factor = {LOCATION_FACTOR_2026_UK:.4f}")
print(f"  Interest rate = {INTEREST_RATE:.4f}")
print(f"  Plant life = {PLANT_LIFE_YR}")
print(f"  CRF = {CRF:.4f}")
print(f"  Operating hours = {OPEX_HOURS_PER_YR}")
print(f"  Maintenance factor = {MAINTENANCE_FACTOR:.4f}")
print(f"  Natural gas price = Â£{NATURAL_GAS_GBP_PER_KWH:.3f}/kWh")
print(f"  Electricity price = Â£{ELECTRICITY_GBP_PER_KWH:.3f}/kWh")
print(f"  Waste disposal = Â£{WASTE_DISPOSAL_GBP_PER_KG:.3f}/kg")
print(f"  Steam unit cost = Â£{steam_unit_cost_gbp_per_kg():.6f}/kg")
print(f"  Cooling water unit cost = Â£{cooling_water_unit_cost_gbp_per_m3():.6f}/m3")
print(f"  Reactor material factor = {EQ_PARAMS['reactor_jacketed']['FM']:.2f}")
print("=" * 60)

print("HARDWARE / COMPUTATIONAL COST BASIS")
print(json.dumps(hardware_info, indent=2))
print("=" * 60)

success_count, fail_count, total_attempts = load_progress()

print("=" * 60)
print("RESUME STATUS")
print("=" * 60)
print(f"Existing success rows: {success_count}")
print(f"Existing failed rows:  {fail_count}")
print(f"Last attempt id:       {total_attempts}")
print(f"Target success rows:   {TARGET_SAMPLES}")
print("=" * 60)

listener_thread = threading.Thread(target=command_listener, daemon=True)
listener_thread.start()

print("Type 'stop' then press Enter to stop after the current sample.")
print("Type 'status' then press Enter to check the script is alive.")
print("Type 'cost' then press Enter to print computational-cost summary.\n")

ok_link = run_startup_baseline_test()
if not ok_link:
    raise RuntimeError("Startup base case test failed. Check Aspen link, model status, or paths before sampling.")

print("Starting sampling loop.\n")


########################################################################
# 26. MAIN SAMPLING LOOP
########################################################################

while success_count < TARGET_SAMPLES and total_attempts < MAX_ATTEMPTS:
    total_attempts += 1
    rid = total_attempts

    sample = generate_sample()
    input_row = build_input_row(sample)

    sample_start = capture_process_snapshot()
    peak_rss_sample_mb = sample_start['py_rss_mb']

    reinitialize_simulation(rid)
    apply_inputs(sample)

    print(f"\n[{rid}] Running simulation...")
    aspen_start = capture_process_snapshot()

    try:
        APCase.Solver.Run()
    except Exception as e:
        aspen_end = capture_process_snapshot()
        peak_rss_sample_mb = max(peak_rss_sample_mb, aspen_end['py_rss_mb'])

        sample_end_pre_save = capture_process_snapshot()
        sample_timing = diff_process_snapshot(sample_start, sample_end_pre_save)
        aspen_timing = diff_process_snapshot(aspen_start, aspen_end)

        fail_count += 1
        RUN_STATS['samples_failed_this_session'] += 1

        fail_row = dict(input_row)
        fail_row['comp_wall_time_s_total_sample'] = sample_timing['wall_time_s']
        fail_row['comp_cpu_time_s_total_sample'] = sample_timing['cpu_time_s']
        fail_row['comp_aspen_wall_time_s'] = aspen_timing['wall_time_s']
        fail_row['comp_aspen_cpu_time_s'] = aspen_timing['cpu_time_s']
        fail_row['comp_excel_save_wall_time_s'] = None
        fail_row['comp_excel_save_cpu_time_s'] = None
        fail_row['comp_rss_before_mb'] = sample_timing['rss_before_mb']
        fail_row['comp_rss_after_mb'] = sample_timing['rss_after_mb']
        fail_row['comp_rss_delta_mb'] = sample_timing['rss_delta_mb']
        fail_row['comp_peak_rss_sample_mb'] = peak_rss_sample_mb
        fail_row['comp_system_ram_percent_before'] = sample_timing['system_ram_percent_before']
        fail_row['comp_system_ram_percent_after'] = sample_timing['system_ram_percent_after']
        fail_row['run_status'] = f"SOLVER_RUN_EXCEPTION: {e}"
        fail_row['sim_converged'] = False
        fail_row['econ_complete'] = False
        fail_row['attempt_id'] = rid

        excel_timing = append_fail_row(fail_row)

        fail_row['comp_excel_save_wall_time_s'] = excel_timing['wall_time_s']
        fail_row['comp_excel_save_cpu_time_s'] = excel_timing['cpu_time_s']
        fail_row['comp_wall_time_s_total_sample'] += excel_timing['wall_time_s']
        fail_row['comp_cpu_time_s_total_sample'] += excel_timing['cpu_time_s']
        fail_row['comp_rss_after_mb'] = max(fail_row['comp_rss_after_mb'], excel_timing['py_rss_mb'])
        fail_row['comp_peak_rss_sample_mb'] = max(fail_row['comp_peak_rss_sample_mb'], excel_timing['py_rss_mb'])

        update_run_stats(fail_row)

        print(f"  [{rid}] âŒ Solver.Run() failed: {e}")
        print(f"  [{rid}] Running totals -> success: {success_count}, fail: {fail_count}")

        if STOP_REQUESTED and STOP_ON_USER_COMMAND:
            print(f"\n[{rid}] Stop request acknowledged. Exiting after current sample.")
            break

        reinitialize_simulation(rid)
        continue

    sim_status, sim_ok = wait_for_sim(rid, timeout=TIMEOUT_SIM)
    mid_snap = capture_process_snapshot()
    peak_rss_sample_mb = max(peak_rss_sample_mb, mid_snap['py_rss_mb'])

    if not sim_ok:
        sample_end_pre_save = capture_process_snapshot()
        sample_timing = diff_process_snapshot(sample_start, sample_end_pre_save)
        aspen_timing = diff_process_snapshot(aspen_start, sample_end_pre_save)

        fail_count += 1
        RUN_STATS['samples_failed_this_session'] += 1

        fail_row = dict(input_row)
        fail_row['comp_wall_time_s_total_sample'] = sample_timing['wall_time_s']
        fail_row['comp_cpu_time_s_total_sample'] = sample_timing['cpu_time_s']
        fail_row['comp_aspen_wall_time_s'] = aspen_timing['wall_time_s']
        fail_row['comp_aspen_cpu_time_s'] = aspen_timing['cpu_time_s']
        fail_row['comp_excel_save_wall_time_s'] = None
        fail_row['comp_excel_save_cpu_time_s'] = None
        fail_row['comp_rss_before_mb'] = sample_timing['rss_before_mb']
        fail_row['comp_rss_after_mb'] = sample_timing['rss_after_mb']
        fail_row['comp_rss_delta_mb'] = sample_timing['rss_delta_mb']
        fail_row['comp_peak_rss_sample_mb'] = peak_rss_sample_mb
        fail_row['comp_system_ram_percent_before'] = sample_timing['system_ram_percent_before']
        fail_row['comp_system_ram_percent_after'] = sample_timing['system_ram_percent_after']
        fail_row['run_status'] = sim_status
        fail_row['sim_converged'] = False
        fail_row['econ_complete'] = False
        fail_row['attempt_id'] = rid

        excel_timing = append_fail_row(fail_row)

        fail_row['comp_excel_save_wall_time_s'] = excel_timing['wall_time_s']
        fail_row['comp_excel_save_cpu_time_s'] = excel_timing['cpu_time_s']
        fail_row['comp_wall_time_s_total_sample'] += excel_timing['wall_time_s']
        fail_row['comp_cpu_time_s_total_sample'] += excel_timing['cpu_time_s']
        fail_row['comp_rss_after_mb'] = max(fail_row['comp_rss_after_mb'], excel_timing['py_rss_mb'])
        fail_row['comp_peak_rss_sample_mb'] = max(fail_row['comp_peak_rss_sample_mb'], excel_timing['py_rss_mb'])

        update_run_stats(fail_row)

        print(f"  [{rid}] âŒ Simulation failed â€” saved to FAILED sheet")
        print(f"  [{rid}] Running totals -> success: {success_count}, fail: {fail_count}")

        if STOP_REQUESTED and STOP_ON_USER_COMMAND:
            print(f"\n[{rid}] Stop request acknowledged. Exiting after current sample.")
            break

        reinitialize_simulation(rid)
        continue

    print(f"  [{rid}] âœ… Simulation OK")
    print(f"  [{rid}] Waiting for economics (up to {TIMEOUT_ECON}s, exits early once outputs exist)...")
    econ_status, econ_ok_status = wait_for_econ(rid, timeout=TIMEOUT_ECON)

    outputs = get_all_outputs()
    econ_ok_outputs = econ_ready(outputs)
    econ_ok = econ_ok_status or econ_ok_outputs

    tac = compute_TAC(outputs, sample)

    sample_end_pre_save = capture_process_snapshot()
    peak_rss_sample_mb = max(peak_rss_sample_mb, sample_end_pre_save['py_rss_mb'])

    sample_timing = diff_process_snapshot(sample_start, sample_end_pre_save)
    aspen_timing = diff_process_snapshot(aspen_start, sample_end_pre_save)

    success_row = dict(input_row)
    for name in output_col_names:
        success_row[name] = outputs.get(name)

    success_row['tac_C_T_GBP'] = tac.get('C_T')
    success_row['tac_CAPEX_2026_GBP'] = tac.get('CAPEX_2026')
    success_row['tac_OPEX_annual_GBP'] = tac.get('OPEX_annual')
    success_row['tac_TAC_GBP_per_yr'] = tac.get('TAC')
    success_row['tac_prod_TAC_GBP_per_kg'] = tac.get('prod_TAC')
    success_row['tac_fame_purity'] = tac.get('fame_purity')
    success_row['tac_fame_kgyr'] = tac.get('fame_kgyr')
    success_row['tac_steam_unit_cost_GBP_per_kg'] = tac.get('steam_unit_cost_gbp_per_kg')
    success_row['tac_cooling_water_unit_cost_GBP_per_m3'] = tac.get('cooling_water_unit_cost_gbp_per_m3')
    success_row['tac_steam_GBP_per_s'] = tac.get('opex_steam_gbps')
    success_row['tac_furnace_GBP_per_s'] = tac.get('opex_furnace_gbps')
    success_row['tac_cooling_water_GBP_per_s'] = tac.get('opex_cooling_water_gbps')
    success_row['tac_feed_GBP_per_s'] = tac.get('opex_feed_gbps')
    success_row['tac_waste_GBP_per_s'] = tac.get('opex_waste_gbps')
    success_row['tac_maint_GBP_per_s'] = tac.get('opex_maint_gbps')
    success_row['tac_elec_GBP_per_s'] = tac.get('opex_elec_gbps')

    success_row['comp_wall_time_s_total_sample'] = sample_timing['wall_time_s']
    success_row['comp_cpu_time_s_total_sample'] = sample_timing['cpu_time_s']
    success_row['comp_aspen_wall_time_s'] = aspen_timing['wall_time_s']
    success_row['comp_aspen_cpu_time_s'] = aspen_timing['cpu_time_s']
    success_row['comp_excel_save_wall_time_s'] = None
    success_row['comp_excel_save_cpu_time_s'] = None
    success_row['comp_rss_before_mb'] = sample_timing['py_rss_mb']
    success_row['comp_rss_after_mb'] = sample_timing['py_rss_mb']
    success_row['comp_rss_delta_mb'] = sample_timing['py_rss_delta_mb']
    success_row['comp_peak_rss_sample_mb'] = peak_rss_sample_mb
    success_row['comp_system_ram_percent_before'] = sample_timing['system_ram_percent_before']
    success_row['comp_system_ram_percent_after'] = sample_timing['system_ram_percent_after']

    success_row['run_status'] = econ_status
    success_row['sim_converged'] = sim_ok
    success_row['econ_complete'] = econ_ok
    success_row['attempt_id'] = rid

    excel_timing = append_success_row(success_row)

    success_row['comp_excel_save_wall_time_s'] = excel_timing['wall_time_s']
    success_row['comp_excel_save_cpu_time_s'] = excel_timing['cpu_time_s']
    success_row['comp_wall_time_s_total_sample'] += excel_timing['wall_time_s']
    success_row['comp_cpu_time_s_total_sample'] += excel_timing['cpu_time_s']
    success_row['comp_rss_after_mb'] = max(success_row['comp_rss_after_mb'], excel_timing['py_rss_mb'])
    success_row['comp_peak_rss_sample_mb'] = max(success_row['comp_peak_rss_sample_mb'], excel_timing['py_rss_mb'])

    success_count += 1
    RUN_STATS['samples_success_this_session'] += 1

    update_run_stats(success_row)

    if econ_ok_status:
        econ_flag = "ðŸ’° econâœ…"
    elif econ_ok_outputs:
        econ_flag = "ðŸ’° econâœ… (outputs detected)"
    else:
        econ_flag = f"ðŸ’° econâŒ ({econ_status})"

    print(
        f"  [{rid}] âœ… Saved {success_count}/{TARGET_SAMPLES} | "
        f"TAC=Â£{tac.get('TAC') or 0:,.0f}/yr | "
        f"ProdTAC=Â£{tac.get('prod_TAC') or 0:.4f}/kg | "
        f"Purity={tac.get('fame_purity') or 0:.4f} | "
        f"GlyPurity={outputs.get('glycerol_purity') or 0:.4f} | "
        f"Wall={success_row['comp_wall_time_s_total_sample']:.2f}s | "
        f"CPU={success_row['comp_cpu_time_s_total_sample']:.2f}s | {econ_flag}"
    )
    print(f"  [{rid}] Running totals -> success: {success_count}, fail: {fail_count}")

    if STOP_REQUESTED and STOP_ON_USER_COMMAND:
        print(f"\n[{rid}] Stop request acknowledged. Exiting after current sample.")
        break


########################################################################
# 27. SUMMARY
########################################################################

RUN_STATS = {
    'samples_attempted_this_session': 0,
    'samples_success_this_session': 0,
    'samples_failed_this_session': 0,
    'sum_wall_time_s': 0.0,
    'sum_py_cpu_time_s': 0.0,
    'sum_aspen_cpu_time_s': 0.0,
    'sum_excel_save_wall_time_s': 0.0,
    'sum_excel_save_py_cpu_time_s': 0.0,
    'max_py_rss_mb': 0.0,
    'max_aspen_rss_mb': 0.0,
    'peak_system_ram_percent': 0.0
}

final_summary = run_timing_summary()


print(f"\n{'='*60}")
print("  SAMPLING COMPLETE")
print(f"{'='*60}")
print(f"  Total attempts:  {total_attempts}")
print(f"  Saved success:   {success_count}")
print(f"  Saved failed:    {fail_count}")
print(f"  Success rate:    {success_count/max(total_attempts,1)*100:.1f}%")
print(f"  Saved to:        {EXCEL_FILE}")
print(f"  Run info JSON:   {RUN_INFO_JSON}")
print(f"  Run wall time:   {final_summary['run_wall_time_s_total']:.2f} s")
print(f"  Run CPU time:    {final_summary['run_cpu_time_s_total']:.2f} s")
print(f"  Avg wall/attempt:{(final_summary['avg_wall_time_s_per_attempt'] or 0):.2f} s")
print(f"  Avg CPU/attempt: {(final_summary['avg_cpu_time_s_per_attempt'] or 0):.2f} s")
print(f"  Peak process RSS:{final_summary['max_process_rss_mb']:.2f} MB")
if STOP_REQUESTED and STOP_ON_USER_COMMAND:
    print("  Stopped by user request after completing the current sample.")
print(f"{'='*60}")