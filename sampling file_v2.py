import os
import time
import json
import clr
try:
    import psutil
except Exception:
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


########################################################################
# 1. USER SETTINGS
########################################################################

TARGET_SAMPLES = 700
MAX_ATTEMPTS = 700
EXCEL_FILE = "biodiesel_sampling_results_LHS_v2.xlsx"
RUN_INFO_JSON = "biodiesel_sampling_results_LHS_v2_runinfo.json"

TIMEOUT_SIM = 180
TIMEOUT_ECON = 60
POLL_INTERVAL = 2.0

STOP_ON_USER_COMMAND = True

MANUAL_LAPTOP_MODEL = "Acer Aspire 3 15 (Model A315-44P-R6X2)"

# LHS settings
RANDOM_SEED = 42
SAMPLING_METHOD = "LHS"
RETRY_SAME_LHS_POINT_UNTIL_SUCCESS = False


########################################################################
# 2. SAMPLING BOUNDS
########################################################################

BOUNDS_CONTINUOUS = {
    'reactor_temp':    (323.0, 363.0),
    'reactor_restime': (1800.0, 10800.0),
    'meohcol_rr':      (1.5, 5.0),
    'meohcol_dist':    (0.0222, 0.0556),
    'estcol_rr':       (1.5, 4.0),
    'estcol_bottom':   (0.0069, 0.0694),
    'neutr_temp':      (298.0, 353.0),
    'glycrcol_rr':     (1.5, 5.0),
    'glycrcol_bottom': (0.0139, 0.0417),
    'hx2_temp':        (298.0, 363.0),
}

BOUNDS_INTEGER = {
    'meohcol_stages':  (4, 10),
    'washcol_stages':  (4, 10),
    'estcol_stages':   (4, 10),
    'glycrcol_stages': (4, 10),
}


########################################################################
# 3. BASELINE INPUTS
########################################################################

BASELINE = {
    'reactor_temp':        333.15,
    'reactor_restime':     3600.0,
    'meohcol_stages':      7,
    'meohcol_rr':          2.0,
    'meohcol_dist':        0.03083,
    'meohcol_feed_stage':  4,
    'washcol_stages':      6,
    'estcol_stages':       6,
    'estcol_rr':           2.0,
    'estcol_bottom':       0.02778,
    'estcol_feed_stage':   3,
    'neutr_temp':          333.15,
    'glycrcol_stages':     6,
    'glycrcol_rr':         2.0,
    'glycrcol_bottom':     0.02861,
    'glycrcol_feed_stage': 3,
    'hx1_temp':            333.15,
    'b2_temp':             298.15,
    'hx2_temp':            333.15,
}


########################################################################
# 4. ECONOMIC BASIS
########################################################################

USD_TO_GBP = 0.75
EUR_TO_GBP = 1 / 1.15

CEPCI_2010 = 532.9
CEPCI_2026 = 853.9
CEPCI_RATIO = CEPCI_2026 / CEPCI_2010

WASHCOL_FACTOR = 1.1
LANG_FACTOR = 4.0
LOCATION_FACTOR_2026_UK = 1.25
INTEREST_RATE = 0.15
PLANT_LIFE_YR = 10
CRF = INTEREST_RATE / (1 - (1 + INTEREST_RATE) ** (-PLANT_LIFE_YR))

OPEX_HOURS_PER_YR = 8000
MAINTENANCE_FACTOR = 0.03

PRICE_MEOH_GBP_PER_KG = 915 / 1000 * USD_TO_GBP
PRICE_NAOH_GBP_PER_KG = 0.27 * USD_TO_GBP
PRICE_OIL_GBP_PER_KG = 1187 / 1000 * USD_TO_GBP
PRICE_H3PO4_GBP_PER_KG = 1.46 * USD_TO_GBP
PRICE_WATER_GBP_PER_KG = 0.0


########################################################################
# 5. UTILITY COST BASIS
########################################################################

NATURAL_GAS_GBP_PER_KWH = 0.042
ELECTRICITY_GBP_PER_KWH = 0.210
WASTE_DISPOSAL_GBP_PER_KG = 0.22

LATENT_HEAT_STEAM_KJ_PER_KG = 2189.0
BOILER_EFFICIENCY = 0.80
TURBINE_EFFICIENCY = 0.85
TURBINE_ENTHALPY_DROP_KJ_PER_KG = 500.0

CW_RHOCP_KJ_PER_M3K = 4180.0
CW_DELTA_T_K = 10.0
CW_PUMPING_ENERGY_KWH_PER_M3 = 0.4
CW_MAKEUP_WATER_GBP_PER_M3 = 0.004

FURNACE_FUEL_GBP_PER_KWH = NATURAL_GAS_GBP_PER_KWH

COST_ELEC_GBP_PER_KWH = ELECTRICITY_GBP_PER_KWH
COST_ELEC_GBP_PER_J = COST_ELEC_GBP_PER_KWH / 3.6e6
COST_FURNACE_GBP_PER_J = FURNACE_FUEL_GBP_PER_KWH / 3.6e6


########################################################################
# 6. EQUIPMENT COST CORRELATIONS
########################################################################

EQ_PARAMS = {
    'pressure_vessel':  {'a': 11600,  'b': 34,     'n': 0.85, 'FM': 1.0},
    'sieve_tray':       {'a': 130,    'b': 440,    'n': 1.8,  'FM': 1.0},
    'reboiler_kettle':  {'a': 29000,  'b': 400,    'n': 0.9,  'FM': 1.0},
    'condenser_tube':   {'a': 28000,  'b': 54,     'n': 1.2,  'FM': 1.0},
    'reflux_drum':      {'a': 5800,   'b': 1600,   'n': 0.7,  'FM': 1.0},
    'filter':           {'a': 128000, 'b': 89000,  'n': 0.5,  'FM': 1.0},
    'reactor_jacketed': {'a': 61500,  'b': 32500,  'n': 0.8,  'FM': 1.3},
    'heat_exchanger':   {'a': 28000,  'b': 54,     'n': 1.2,  'FM': 1.0},
    'pump_centrifugal': {'a': 8000,   'b': 240,    'n': 0.9,  'FM': 1.0},
    'static_mixer':     {'a': 570,    'b': 1170,   'n': 0.4,  'FM': 1.0},
    'furnace':          {'a': 80000,  'b': 109000, 'n': 0.8,  'FM': 1.0},
}


########################################################################
# 7. UNIT CONVERSIONS
########################################################################

LBS_TO_KG = 0.453592
L_TO_M3 = 0.001
M3HR_TO_LS = 1000 / 3600
GCC_TO_KGM3 = 1000
W_TO_MW = 1e-6
W_TO_KW = 1e-3
KJ_TO_J = 1000.0


########################################################################
# 8. ASPEN INPUT PATHS
########################################################################

INPUT_PATHS = {
    'reactor_temp':         "Top.appModel.Blocks.REACTOR.Input.TEMP",
    'reactor_restime':      "Top.appModel.Blocks.REACTOR.Input.RES_TIME",
    'meohcol_stages':       "Top.appModel.Blocks.MEOHCOL.Input.NSTAGE",
    'meohcol_stages_lnk':   "Top.appModel.Blocks.MEOHCOL.Input.TRAY2.1",
    'meohcol_rr':           "Top.appModel.Blocks.MEOHCOL.Input.BASIS_RR",
    'meohcol_dist':         "Top.appModel.Blocks.MEOHCOL.Input.BASIS_D",
    'meohcol_feed_stage':   "Top.appModel.Blocks.MEOHCOL.Input.FEED_STAGE.REACOUT",
    'washcol_stages':       "Top.appModel.Blocks.WASHCOL.Input.NSTAGE",
    'estcol_stages':        "Top.appModel.Blocks.ESTCOL.Input.NSTAGE",
    'estcol_rr':            "Top.appModel.Blocks.ESTCOL.Input.BASIS_RR",
    'estcol_bottom':        "Top.appModel.Blocks.ESTCOL.Input.BASIS_B",
    'estcol_feed_stage':    "Top.appModel.Blocks.ESTCOL.Input.FEED_STAGE.EST4",
    'neutr_temp':           "Top.appModel.Blocks.NEUTR.Input.TEMP",
    'glycrcol_stages':      "Top.appModel.Blocks.GLYCRCOL.Input.NSTAGE",
    'glycrcol_stages_lnk':  "Top.appModel.Blocks.GLYCRCOL.Input.TRAY2.1",
    'glycrcol_rr':          "Top.appModel.Blocks.GLYCRCOL.Input.BASIS_RR",
    'glycrcol_bottom':      "Top.appModel.Blocks.GLYCRCOL.Input.BASIS_B",
    'glycrcol_feed_stage':  "Top.appModel.Blocks.GLYCRCOL.Input.FEED_STAGE.AQU3",
    'hx1_temp':             "Top.appModel.Blocks.HX1.Input.TEMP",
    'b2_temp':              "Top.appModel.Blocks.B2.Input.TEMP",
    'hx2_temp':             "Top.appModel.Blocks.HX2.Input.TEMP",
}


########################################################################
# 9. ASPEN OUTPUT PATHS
########################################################################

OUTPUT_PATHS = {
    'reacout_temp_K':       "Top.appModel.Streams.REACOUT.SharedData.Substreams.MIXED.ResolvedTemperature",
    'fame_total_kgs':       "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'fame_methyl_o_kgs':    "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-O",
    'fame_methyl_p_kgs':    "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-P",
    'fame_methyl_m_kgs':    "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-M",
    'fame_methyl_s_kgs':    "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-S",
    'fame_methy_li_kgs':    "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHY-LI",
    'glycerol_kgs':         "Top.appModel.Streams.GLYCEROL.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'glycerol_purity':      "Top.appModel.Streams.GLYCEROL.SharedData.Substreams.MIXED.MassFractions.GLYCEROL",
    'meohrec_kgs':          "Top.appModel.Streams.MEOHREC.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'reb_glycrcol_W':       "Top.appModel.Blocks.GLYCRCOL.Output.REB_DUTY",
    'reb_meohcol_W':        "Top.appModel.Blocks.MEOHCOL.Output.REB_DUTY",
    'reb_estcol_W':         "Top.appModel.Blocks.ESTCOL.Output.REB_DUTY",
    'cond_glycrcol_W':      "Top.appModel.Blocks.GLYCRCOL.Output.COND_DUTY",
    'cond_estcol_W':        "Top.appModel.Blocks.ESTCOL.Output.COND_DUTY",
    'cond_meohcol_W':       "Top.appModel.Blocks.MEOHCOL.Output.COND_DUTY",
    'pump1_W':              "Top.appModel.Blocks.PUMP1.Output.ELEC_POWER",
    'pump2_W':              "Top.appModel.Blocks.PUMP2.Output.ELEC_POWER",
    'pump3_W':              "Top.appModel.Blocks.PUMP3.Output.ELEC_POWER",
    'meohwat_kgs':          "Top.appModel.Streams.MEOHWAT.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'watmeoh_kgs':          "Top.appModel.Streams.WATMEOH.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'solids_kgs':           "Top.appModel.Streams.SOLIDS.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'meoh_feed_kgs':        "Top.appModel.Streams.MEOH.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'naoh_feed_kgs':        "Top.appModel.Streams.NAOH.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'oil_feed_kgs':         "Top.appModel.Streams.OIL.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'h3po4_feed_kgs':       "Top.appModel.Streams.H3PO4.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'water_feed_kgs':       "Top.appModel.Streams.WATER.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'flow_est4_kgs':        "Top.appModel.Streams.EST4.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'flow_aqu1_kgs':        "Top.appModel.Streams.AQU1.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'flow_oilrec_kgs':      "Top.appModel.Streams.OILREC.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'mass_glycrcol_lbs':    "Top.appModel.AllRecords.2f0f7789-4bf7-41e6-b761-05f83d1fcfc6.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",
    'mass_estcol_lbs':      "Top.appModel.AllRecords.9bd28c00-64d5-416d-b06c-2780ed255a2b.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",
    'mass_meohcol_lbs':     "Top.appModel.AllRecords.a61b2ccc-54d5-41cd-a0be-038b39c84f4b.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",
    'mass_washcol_lbs':     "Top.appModel.AllRecords.fa6f966c-d236-4c62-8b28-63d43e0788e9.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",
    'diam_glycrcol_m':      "Top.appModel.AllRecords.2f0f7789-4bf7-41e6-b761-05f83d1fcfc6.01DDAC58-D612-4EF9-9473-BF506DBAF050",
    'diam_estcol_m':        "Top.appModel.AllRecords.9bd28c00-64d5-416d-b06c-2780ed255a2b.01DDAC58-D612-4EF9-9473-BF506DBAF050",
    'diam_washcol_m':       "Top.appModel.AllRecords.fa6f966c-d236-4c62-8b28-63d43e0788e9.01DDAC58-D612-4EF9-9473-BF506DBAF050",
    'diam_meohcol_m':       "Top.appModel.AllRecords.a61b2ccc-54d5-41cd-a0be-038b39c84f4b.01DDAC58-D612-4EF9-9473-BF506DBAF050",
    'area_cond_glycrcol':   "Top.appModel.AllRecords.55951622-c754-4874-a5a6-5a0b565e8588.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_cond_estcol':     "Top.appModel.AllRecords.5d8ff252-b3a8-482c-abef-65c5e79ea151.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_cond_meohcol':    "Top.appModel.AllRecords.ca41b0d0-21be-4ad3-a758-a633c77069aa.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_hx1':             "Top.appModel.AllRecords.b4978273-9f7f-41ca-8e61-dbaad2b6080a.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_b2':              "Top.appModel.AllRecords.9eaa5bda-e2ee-4a75-a67b-e59617301096.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_hx2':             "Top.appModel.AllRecords.8e568113-1cfb-49fc-9449-bebe476f226b.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_reb_glycrcol':    "Top.appModel.AllRecords.70047713-32a0-4685-8a82-80b2f5c25422.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",
    'area_reb_estcol':      "Top.appModel.AllRecords.0100521d-5175-4001-8cc8-3719636989be.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",
    'area_reb_meohcol':     "Top.appModel.AllRecords.8f62116d-11b6-455c-aa08-1d136d3ac029.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",
    'vol_rd_glycrcol_L':    "Top.appModel.AllRecords.e5807e41-5204-4df5-9c13-4b0b8e5d996b.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",
    'vol_rd_estcol_L':      "Top.appModel.AllRecords.7571e636-c82e-430b-971d-4ab2fd01b3dc.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",
    'vol_rd_meohcol_L':     "Top.appModel.AllRecords.8905c330-d312-44eb-bac5-bd70b4dd70ec.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",
    'vol_filter_L':         "Top.appModel.AllRecords.69619360-282a-4950-aba3-370479f374f5.BD21FBC1-673A-441F-B621-B520510AF2E5",
    'vol_neutr_L':          "Top.appModel.AllRecords.a9f8de88-b17c-4e61-87d9-c18ae05e6859.6BD8042D-8792-415A-9B24-FD19A2CA95AF",
    'vol_reactor_L':        "Top.appModel.AllRecords.5921d1d0-092b-425b-9eab-94ee736a5c89.6BD8042D-8792-415A-9B24-FD19A2CA95AF",
    'flow_pump1_m3hr':      "Top.appModel.AllRecords.56f55749-4eb0-4c95-be61-91dbe4e3b94a.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",
    'flow_pump2_m3hr':      "Top.appModel.AllRecords.05386ed2-60d5-4f63-989a-2e50fff24376.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",
    'flow_pump3_m3hr':      "Top.appModel.AllRecords.fe59fec9-c8d4-426c-a957-c4b58d73d629.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",
    'mix1_kgs':             "Top.appModel.Streams.MIX1.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'mix3_kgs':             "Top.appModel.Streams.MIX3.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'stream2_kgs':          "Top.appModel.Streams.2.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'rho_mix1_gcc':         "Top.appModel.Streams.MIX1.SharedData.Substreams.MIXED.ResolvedMassDensity",
    'rho_mix3_gcc':         "Top.appModel.Streams.MIX3.SharedData.Substreams.MIXED.ResolvedMassDensity",
    'rho_stream2_gcc':      "Top.appModel.Streams.2.SharedData.Substreams.MIXED.ResolvedMassDensity",
}

ASPEN_ECON_PATHS = {
    'aspen_total_project_capital_cost': "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Project Capital Cost",
    'aspen_total_operating_cost': "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Operating Cost",
    'aspen_total_utilities_cost': "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Utilities Cost",
}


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

def safe_round(x, n=6):
    return round(x, n) if x is not None else None

def detect_machine_model():
    model = None
    try:
        uname = platform.uname()
        candidates = [
            getattr(uname, "node", None),
            platform.node(),
        ]
        for c in candidates:
            if c and str(c).strip():
                model = str(c).strip()
                break
    except:
        pass
    return model

def get_hardware_info():
    cpu_freq = psutil.cpu_freq()
    vm = psutil.virtual_memory()

    info = {
        "timestamp": datetime.now().isoformat(),
        "platform": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "processor": platform.processor(),
        "machine": platform.machine(),
        "hostname": platform.node(),
        "machine_model_detected": detect_machine_model(),
        "machine_model_manual": MANUAL_LAPTOP_MODEL,
        "cpu_count_physical": psutil.cpu_count(logical=False),
        "cpu_count_logical": psutil.cpu_count(logical=True),
        "cpu_freq_max_mhz": cpu_freq.max if cpu_freq else None,
        "cpu_freq_current_mhz": cpu_freq.current if cpu_freq else None,
        "cpu_freq_max_ghz": safe_round(cpu_freq.max / 1000.0, 3) if cpu_freq and cpu_freq.max else None,
        "cpu_freq_current_ghz": safe_round(cpu_freq.current / 1000.0, 3) if cpu_freq and cpu_freq.current else None,
        "total_ram_gb": safe_round(vm.total / (1024 ** 3), 2),
        "python_version": platform.python_version(),
        "process_id": PROCESS.pid,
        "sampling_method": SAMPLING_METHOD,
        "random_seed": RANDOM_SEED,
        "retry_same_lhs_point_until_success": RETRY_SAME_LHS_POINT_UNTIL_SUCCESS
    }
    return info

def capture_process_snapshot():
    mem = PROCESS.memory_info()
    vm = psutil.virtual_memory()
    rss_mb = mem.rss / (1024 ** 2)

    return {
        "wall_time": time.perf_counter(),
        "cpu_time": time.process_time(),
        "rss_mb": rss_mb,
        "system_ram_percent": vm.percent
    }

def diff_process_snapshot(start_snap, end_snap):
    return {
        "wall_time_s": end_snap["wall_time"] - start_snap["wall_time"],
        "cpu_time_s": end_snap["cpu_time"] - start_snap["cpu_time"],
        "rss_before_mb": start_snap["rss_mb"],
        "rss_after_mb": end_snap["rss_mb"],
        "rss_delta_mb": end_snap["rss_mb"] - start_snap["rss_mb"],
        "system_ram_percent_before": start_snap["system_ram_percent"],
        "system_ram_percent_after": end_snap["system_ram_percent"]
    }

def update_run_stats(timing):
    RUN_STATS['samples_attempted_this_session'] += 1
    RUN_STATS['sum_wall_time_s'] += timing.get('comp_wall_time_s_total_sample', 0.0) or 0.0
    RUN_STATS['sum_cpu_time_s'] += timing.get('comp_cpu_time_s_total_sample', 0.0) or 0.0
    RUN_STATS['sum_excel_save_wall_time_s'] += timing.get('comp_excel_save_wall_time_s', 0.0) or 0.0
    RUN_STATS['sum_excel_save_cpu_time_s'] += timing.get('comp_excel_save_cpu_time_s', 0.0) or 0.0

    vals = [
        timing.get('comp_rss_before_mb'),
        timing.get('comp_rss_after_mb'),
        timing.get('comp_peak_rss_sample_mb')
    ]
    vals = [v for v in vals if v is not None]
    if vals:
        RUN_STATS['max_rss_mb'] = max(RUN_STATS['max_rss_mb'], max(vals))

    ram_vals = [
        timing.get('comp_system_ram_percent_before'),
        timing.get('comp_system_ram_percent_after')
    ]
    ram_vals = [v for v in ram_vals if v is not None]
    if ram_vals:
        RUN_STATS['peak_system_ram_percent'] = max(RUN_STATS['peak_system_ram_percent'], max(ram_vals))

def run_timing_summary():
    run_wall_end = time.perf_counter()
    run_cpu_end = time.process_time()
    elapsed_wall = run_wall_end - RUN_WALL_START
    elapsed_cpu = run_cpu_end - RUN_CPU_START

    avg_wall = RUN_STATS['sum_wall_time_s'] / RUN_STATS['samples_attempted_this_session'] if RUN_STATS['samples_attempted_this_session'] else None
    avg_cpu = RUN_STATS['sum_cpu_time_s'] / RUN_STATS['samples_attempted_this_session'] if RUN_STATS['samples_attempted_this_session'] else None

    return {
        "run_wall_time_s_total": elapsed_wall,
        "run_cpu_time_s_total": elapsed_cpu,
        "run_wall_time_h_total": elapsed_wall / 3600.0,
        "run_cpu_time_h_total": elapsed_cpu / 3600.0,
        "samples_attempted_this_session": RUN_STATS['samples_attempted_this_session'],
        "samples_success_this_session": RUN_STATS['samples_success_this_session'],
        "samples_failed_this_session": RUN_STATS['samples_failed_this_session'],
        "avg_wall_time_s_per_attempt": avg_wall,
        "avg_cpu_time_s_per_attempt": avg_cpu,
        "sum_excel_save_wall_time_s": RUN_STATS['sum_excel_save_wall_time_s'],
        "sum_excel_save_cpu_time_s": RUN_STATS['sum_excel_save_cpu_time_s'],
        "max_process_rss_mb": RUN_STATS['max_rss_mb'],
        "peak_system_ram_percent_seen": RUN_STATS['peak_system_ram_percent']
    }

def write_run_info_json(extra_summary=None):
    payload = {
        "hardware_info": get_hardware_info(),
        "run_timing_summary": run_timing_summary(),
        "extra_summary": extra_summary or {}
    }
    with open(RUN_INFO_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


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
        print(f"  ⚠️ Set error {path}: {e}")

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
        print(f"  [{run_id}] ⚠️ Reinitialize failed: {e}")
        return False


########################################################################
# 14. FEED STAGE HELPERS
########################################################################

def clamp_feed_stage_tray(feed_stage, nstage):
    n = int(nstage)
    if n <= 2:
        return 2
    return max(2, min(int(feed_stage), n - 1))

def lhs_internal_feed_stage(u, nstage):
    n = int(nstage)
    if n <= 2:
        return 2
    n_choices = n - 2
    idx = min(int(u * n_choices), n_choices - 1)
    return 2 + idx


########################################################################
# 15. LHS SAMPLING HELPERS
########################################################################

def latin_hypercube_unit(n_samples, n_dim, rng):
    H = np.zeros((n_samples, n_dim), dtype=float)
    for j in range(n_dim):
        perm = rng.permutation(n_samples)
        H[:, j] = (perm + rng.random(n_samples)) / n_samples
    return H

def lhs_scale_continuous(u, lo, hi):
    return lo + u * (hi - lo)

def lhs_scale_integer(u, lo, hi):
    n_levels = hi - lo + 1
    idx = min(int(u * n_levels), n_levels - 1)
    return int(lo + idx)

def build_lhs_samples(n_samples, seed=RANDOM_SEED):
    rng = np.random.default_rng(seed)

    cont_names = list(BOUNDS_CONTINUOUS.keys())
    int_names = list(BOUNDS_INTEGER.keys())
    feed_names = ['meohcol_feed_stage_u', 'estcol_feed_stage_u', 'glycrcol_feed_stage_u']

    lhs_names = cont_names + int_names + feed_names
    U = latin_hypercube_unit(n_samples, len(lhs_names), rng)

    samples = []
    for i in range(n_samples):
        row = {}
        col = 0

        for name in cont_names:
            lo, hi = BOUNDS_CONTINUOUS[name]
            row[name] = lhs_scale_continuous(U[i, col], lo, hi)
            col += 1

        for name in int_names:
            lo, hi = BOUNDS_INTEGER[name]
            row[name] = lhs_scale_integer(U[i, col], lo, hi)
            col += 1

        u_meoh = U[i, col]
        col += 1
        u_est = U[i, col]
        col += 1
        u_gly = U[i, col]
        col += 1

        row['hx1_temp'] = row['reactor_temp']
        row['b2_temp'] = 298.15

        row['meohcol_feed_stage'] = lhs_internal_feed_stage(u_meoh, row['meohcol_stages'])
        row['estcol_feed_stage'] = lhs_internal_feed_stage(u_est, row['estcol_stages'])
        row['glycrcol_feed_stage'] = lhs_internal_feed_stage(u_gly, row['glycrcol_stages'])

        row['lhs_sample_id'] = i + 1
        row['lhs_index_zero_based'] = i
        row['lhs_seed'] = seed

        samples.append(sanitize_sample_feed_stages(row))

    rng.shuffle(samples)

    for j, s in enumerate(samples):
        s['lhs_run_order_after_shuffle'] = j + 1

    return samples


########################################################################
# 16. UTILITY COST HELPERS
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
# 17. ECONOMICS READINESS HELPERS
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
# 18. STATUS WAITERS
########################################################################

def wait_for_sim(run_id, timeout=TIMEOUT_SIM):
    last_status = ""
    elapsed = 0.0

    while elapsed < timeout:
        s = get_status()
        if s != last_status:
            print(f"  [{run_id}] {elapsed:>6.0f}s  {s}")
            last_status = s

        if "Results Available" in s:
            sim_ok = "Error" not in s and "Errors" not in s
            return s, sim_ok

        if "Errors" in s:
            return s, False

        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

    s = get_status()
    print(f"  [{run_id}] TIMEOUT after {timeout}s — last: {s}")
    return f"TIMEOUT ({s})", False

def wait_for_econ(run_id, timeout=TIMEOUT_ECON):
    elapsed = 0.0
    last_status = ""

    while elapsed < timeout:
        s = get_status()

        if s != last_status:
            print(f"  [{run_id}] econ {elapsed:>6.0f}s  {s}")
            last_status = s

        s_upper = s.upper()

        if (
            "COSTING: EVALUATED" in s_upper or
            ("COSTING" in s_upper and "EVALUATED" in s_upper) or
            ("ECON" in s_upper and "EVALUATED" in s_upper)
        ):
            print(f"  [{run_id}] Economics done ✅ ({elapsed:.0f}s) [status]")
            return s, True

        outputs_now = get_all_outputs()
        if econ_ready(outputs_now):
            print(f"  [{run_id}] Economics done ✅ ({elapsed:.0f}s) [outputs detected]")
            return s, True

        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

    s = get_status()
    print(f"  [{run_id}] Economics timeout after {timeout}s — last: {s}")
    return f"ECON_TIMEOUT ({s})", False


########################################################################
# 19. INPUT APPLICATION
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
        'lhs_sample_id':               sample['lhs_sample_id'],
        'lhs_index_zero_based':        sample['lhs_index_zero_based'],
        'lhs_run_order_after_shuffle': sample['lhs_run_order_after_shuffle'],
        'lhs_seed':                    sample['lhs_seed'],
        'in_reactor_temp_K':           round(sample['reactor_temp'], 3),
        'in_reactor_restime_s':        round(sample['reactor_restime'], 1),
        'in_meohcol_stages':           sample['meohcol_stages'],
        'in_meohcol_rr':               round(sample['meohcol_rr'], 4),
        'in_meohcol_dist_kgs':         round(sample['meohcol_dist'], 6),
        'in_meohcol_feed_stage':       sample['meohcol_feed_stage'],
        'in_washcol_stages':           sample['washcol_stages'],
        'in_estcol_stages':            sample['estcol_stages'],
        'in_estcol_rr':                round(sample['estcol_rr'], 4),
        'in_estcol_bottom_kgs':        round(sample['estcol_bottom'], 6),
        'in_estcol_feed_stage':        sample['estcol_feed_stage'],
        'in_neutr_temp_K':             round(sample['neutr_temp'], 3),
        'in_glycrcol_stages':          sample['glycrcol_stages'],
        'in_glycrcol_rr':              round(sample['glycrcol_rr'], 4),
        'in_glycrcol_bottom_kgs':      round(sample['glycrcol_bottom'], 6),
        'in_glycrcol_feed_stage':      sample['glycrcol_feed_stage'],
        'in_hx1_temp_K':               round(sample['hx1_temp'], 3),
        'in_b2_temp_K':                round(sample['b2_temp'], 3),
        'in_hx2_temp_K':               round(sample['hx2_temp'], 3),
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
        if mass_washcol_kg <= 0:
            mass_washcol_kg = mass_estcol_kg * WASHCOL_FACTOR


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
        print(f"  ⚠️ TAC error: {e}")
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
        print(f"  [BASETEST] ❌ Solver.Run() failed: {e}")
        return False

    sim_status, sim_ok = wait_for_sim("BASETEST", timeout=TIMEOUT_SIM)
    if not sim_ok:
        print(f"  [BASETEST] ❌ Base case simulation failed: {sim_status}")
        return False

    print("  [BASETEST] ✅ Base case simulation OK")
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

trace_col_names = [
    'lhs_sample_id',
    'lhs_index_zero_based',
    'lhs_run_order_after_shuffle',
    'lhs_seed'
]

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
    'comp_wall_time_s_total_sample',
    'comp_cpu_time_s_total_sample',
    'comp_aspen_wall_time_s',
    'comp_aspen_cpu_time_s',
    'comp_excel_save_wall_time_s',
    'comp_excel_save_cpu_time_s',
    'comp_rss_before_mb',
    'comp_rss_after_mb',
    'comp_rss_delta_mb',
    'comp_peak_rss_sample_mb',
    'comp_system_ram_percent_before',
    'comp_system_ram_percent_after'
]

common_tail_cols = ['run_status', 'sim_converged', 'econ_complete', 'attempt_id']

success_fieldnames = trace_col_names + input_col_names + output_col_names + tac_col_names + comp_col_names + common_tail_cols
fail_fieldnames = trace_col_names + input_col_names + comp_col_names + ['run_status', 'sim_converged', 'econ_complete', 'attempt_id']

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
write_run_info_json()

print("=" * 60)
print("  ECONOMICS BASIS: GBP (£)")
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
print(f"  Natural gas price = £{NATURAL_GAS_GBP_PER_KWH:.3f}/kWh")
print(f"  Electricity price = £{ELECTRICITY_GBP_PER_KWH:.3f}/kWh")
print(f"  Waste disposal = £{WASTE_DISPOSAL_GBP_PER_KG:.3f}/kg")
print(f"  Steam unit cost = £{steam_unit_cost_gbp_per_kg():.6f}/kg")
print(f"  Cooling water unit cost = £{cooling_water_unit_cost_gbp_per_m3():.6f}/m3")
print(f"  Reactor material factor = {EQ_PARAMS['reactor_jacketed']['FM']:.2f}")
print(f"  Sampling method = {SAMPLING_METHOD}")
print(f"  Random seed = {RANDOM_SEED}")
print(f"  Retry same LHS point until success = {RETRY_SAME_LHS_POINT_UNTIL_SUCCESS}")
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
print(f"Target LHS points:     {MAX_ATTEMPTS}")
print("=" * 60)

LHS_SAMPLES = build_lhs_samples(MAX_ATTEMPTS, seed=RANDOM_SEED)
print(f"Pre-generated {len(LHS_SAMPLES)} LHS samples.")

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

while total_attempts < MAX_ATTEMPTS:
    total_attempts += 1
    rid = total_attempts

    lhs_index = total_attempts - 1
    sample = LHS_SAMPLES[lhs_index]
    input_row = build_input_row(sample)

    sample_start = capture_process_snapshot()
    peak_rss_sample_mb = sample_start['rss_mb']

    reinitialize_simulation(rid)
    apply_inputs(sample)

    print(
        f"\n[{rid}] Running simulation... "
        f"(LHS sample ID {sample['lhs_sample_id']}, "
        f"run-order {sample['lhs_run_order_after_shuffle']}/{MAX_ATTEMPTS})"
    )
    aspen_start = capture_process_snapshot()

    try:
        APCase.Solver.Run()
    except Exception as e:
        aspen_end = capture_process_snapshot()
        peak_rss_sample_mb = max(peak_rss_sample_mb, aspen_end['rss_mb'])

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
        fail_row['comp_rss_after_mb'] = max(fail_row['comp_rss_after_mb'], excel_timing['rss_after_mb'])
        fail_row['comp_peak_rss_sample_mb'] = max(fail_row['comp_peak_rss_sample_mb'], excel_timing['rss_after_mb'])

        update_run_stats(fail_row)
        write_run_info_json({
            "last_attempt_id": rid,
            "excel_file": EXCEL_FILE,
            "status": fail_row['run_status'],
            "sampling_method": SAMPLING_METHOD,
            "last_lhs_sample_id": sample['lhs_sample_id'],
            "last_lhs_index_zero_based": sample['lhs_index_zero_based']
        })

        print(f"  [{rid}] ❌ Solver.Run() failed: {e}")
        print(f"  [{rid}] Running totals -> success: {success_count}, fail: {fail_count}")

        if STOP_REQUESTED and STOP_ON_USER_COMMAND:
            print(f"\n[{rid}] Stop request acknowledged. Exiting after current sample.")
            break

        reinitialize_simulation(rid)
        continue

    sim_status, sim_ok = wait_for_sim(rid, timeout=TIMEOUT_SIM)
    mid_snap = capture_process_snapshot()
    peak_rss_sample_mb = max(peak_rss_sample_mb, mid_snap['rss_mb'])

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
        fail_row['comp_rss_after_mb'] = max(fail_row['comp_rss_after_mb'], excel_timing['rss_after_mb'])
        fail_row['comp_peak_rss_sample_mb'] = max(fail_row['comp_peak_rss_sample_mb'], excel_timing['rss_after_mb'])

        update_run_stats(fail_row)
        write_run_info_json({
            "last_attempt_id": rid,
            "excel_file": EXCEL_FILE,
            "status": fail_row['run_status'],
            "sampling_method": SAMPLING_METHOD,
            "last_lhs_sample_id": sample['lhs_sample_id'],
            "last_lhs_index_zero_based": sample['lhs_index_zero_based']
        })

        print(f"  [{rid}] ❌ Simulation failed — saved to FAILED sheet")
        print(f"  [{rid}] Running totals -> success: {success_count}, fail: {fail_count}")

        if STOP_REQUESTED and STOP_ON_USER_COMMAND:
            print(f"\n[{rid}] Stop request acknowledged. Exiting after current sample.")
            break

        reinitialize_simulation(rid)
        continue

    print(f"  [{rid}] ✅ Simulation OK")
    print(f"  [{rid}] Waiting for economics (up to {TIMEOUT_ECON}s, exits early once outputs exist)...")
    econ_status, econ_ok_status = wait_for_econ(rid, timeout=TIMEOUT_ECON)

    outputs = get_all_outputs()
    econ_ok_outputs = econ_ready(outputs)
    econ_ok = econ_ok_status or econ_ok_outputs

    tac = compute_TAC(outputs, sample)

    sample_end_pre_save = capture_process_snapshot()
    peak_rss_sample_mb = max(peak_rss_sample_mb, sample_end_pre_save['rss_mb'])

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
    success_row['comp_rss_before_mb'] = sample_timing['rss_before_mb']
    success_row['comp_rss_after_mb'] = sample_timing['rss_after_mb']
    success_row['comp_rss_delta_mb'] = sample_timing['rss_delta_mb']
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
    success_row['comp_rss_after_mb'] = max(success_row['comp_rss_after_mb'], excel_timing['rss_after_mb'])
    success_row['comp_peak_rss_sample_mb'] = max(success_row['comp_peak_rss_sample_mb'], excel_timing['rss_after_mb'])

    success_count += 1
    RUN_STATS['samples_success_this_session'] += 1

    update_run_stats(success_row)
    write_run_info_json({
        "last_attempt_id": rid,
        "excel_file": EXCEL_FILE,
        "status": success_row['run_status'],
        "sampling_method": SAMPLING_METHOD,
        "last_lhs_sample_id": sample['lhs_sample_id'],
        "last_lhs_index_zero_based": sample['lhs_index_zero_based']
    })

    if econ_ok_status:
        econ_flag = "💰 econ✅"
    elif econ_ok_outputs:
        econ_flag = "💰 econ✅ (outputs detected)"
    else:
        econ_flag = f"💰 econ❌ ({econ_status})"

    print(
        f"  [{rid}] ✅ Saved success #{success_count} | "
        f"LHS_ID={sample['lhs_sample_id']} | "
        f"TAC=£{tac.get('TAC') or 0:,.0f}/yr | "
        f"ProdTAC=£{tac.get('prod_TAC') or 0:.4f}/kg | "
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

RUN_STATS['samples_failed_this_session'] = RUN_STATS['samples_attempted_this_session'] - RUN_STATS['samples_success_this_session']

final_summary = run_timing_summary()
write_run_info_json({
    "excel_file": EXCEL_FILE,
    "target_samples": TARGET_SAMPLES,
    "max_attempts": MAX_ATTEMPTS,
    "sampling_method": SAMPLING_METHOD,
    "random_seed": RANDOM_SEED,
    "retry_same_lhs_point_until_success": RETRY_SAME_LHS_POINT_UNTIL_SUCCESS,
    "final_success_count_total_file": success_count,
    "final_fail_count_total_file": fail_count
})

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