import os
import time
import clr
import numpy as np
import threading
from openpyxl import Workbook, load_workbook


clr.AddReference(r'C:\Program Files\AspenTech\AprSystem V15.0\GUI\Xeq\AspenTech.AspenCxs.dll')
import AspenTech.AspenCxs as Cxs


########################################################################
# USER-EDITABLE PARAMETERS / ECONOMICS ZONE
########################################################################

TARGET_SAMPLES = 500
MAX_ATTEMPTS   = 2000
EXCEL_FILE     = "biodiesel_sampling_results_run1.xlsx"

TIMEOUT_SIM    = 180
TIMEOUT_ECON   = 75
POLL_INTERVAL  = 2.0

WASHCOL_SCALE  = 1.1

USD_TO_GBP  = 0.75
EUR_TO_GBP  = 1 / 1.15

CEPCI_RATIO = 853.9 / 532.9
USD_GBP_2003 = 0.61
USD_GBP_2026 = 0.75
LF_2003 = 1.02
LOCATION_FACTOR_2026_UK = (USD_GBP_2026 / USD_GBP_2003) * LF_2003

PRICE_MEOH_GBP_PER_KG  = 915 / 1000 * USD_TO_GBP
PRICE_NAOH_GBP_PER_KG  = 0.27 * USD_TO_GBP
PRICE_OIL_GBP_PER_KG   = 1187 / 1000 * USD_TO_GBP
PRICE_H3PO4_GBP_PER_KG = 1.46 * USD_TO_GBP
PRICE_WATER_GBP_PER_KG = 0.0

COST_STEAM_GBP_PER_J     = 24e-9 * EUR_TO_GBP
COST_WASTE_GBP_PER_KG    = 0.22 * EUR_TO_GBP
COST_ELEC_GBP_PER_KWH    = 24.34 / 100.0
COST_FURNACE_GBP_PER_KWH = 3.64 / 100.0

COST_ELEC_GBP_PER_J    = COST_ELEC_GBP_PER_KWH / 3.6e6
COST_FURNACE_GBP_PER_J = COST_FURNACE_GBP_PER_KWH / 3.6e6

LANG_FACTOR        = 4.0
INTEREST_RATE      = 0.15
PLANT_LIFE_YR      = 10
OPEX_HOURS_PER_YR  = 8000
MAINTENANCE_FACTOR = 0.10
CRF = INTEREST_RATE / (1 - (1 + INTEREST_RATE) ** (-PLANT_LIFE_YR))


########################################################################
# VARIABLE BOUNDS
########################################################################

BOUNDS_CONTINUOUS = {
    'reactor_temp':    (323.0,  363.0),
    'reactor_restime': (1800.0, 10800.0),
    'meohcol_rr':      (1.5,    5.0),
    'meohcol_dist':    (0.0222, 0.0556),
    'estcol_rr':       (1.5,    4.0),
    'estcol_bottom':   (0.0069, 0.0694),
    'neutr_temp':      (298.0,  353.0),
    'glycrcol_rr':     (1.5,    5.0),
    'glycrcol_bottom': (0.0139, 0.0417),
    'hx2_temp':        (298.0,  363.0),
}

BOUNDS_INTEGER = {
    'meohcol_stages':  (4, 10),
    'washcol_stages':  (4, 10),
    'estcol_stages':   (4, 10),
    'glycrcol_stages': (4, 10),
}


########################################################################
# ASPEN INPUT PATHS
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
# ASPEN OUTPUT PATHS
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


########################################################################
# BASELINE VALUES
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
    'estcol_rr':           1.0,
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
# EQUIPMENT COST CORRELATION DATA
########################################################################

EQ_PARAMS = {
    'pressure_vessel':  {'a': 11600,  'b': 34,     'n': 0.85, 'mf': 1.0},
    'sieve_tray':       {'a': 130,    'b': 440,    'n': 1.8,  'mf': 1.0},
    'reboiler_kettle':  {'a': 29000,  'b': 400,    'n': 0.9,  'mf': 1.0},
    'condenser_tube':   {'a': 28000,  'b': 54,     'n': 1.2,  'mf': 1.0},
    'reflux_drum':      {'a': 5800,   'b': 1600,   'n': 0.7,  'mf': 1.0},
    'filter':           {'a': 128000, 'b': 89000,  'n': 0.5,  'mf': 1.0},
    'reactor_jacketed': {'a': 61500,  'b': 32500,  'n': 0.8,  'mf': 1.3},
    'heat_exchanger':   {'a': 28000,  'b': 54,     'n': 1.2,  'mf': 1.0},
    'pump_centrifugal': {'a': 8000,   'b': 240,    'n': 0.9,  'mf': 1.0},
    'static_mixer':     {'a': 570,    'b': 1170,   'n': 0.4,  'mf': 1.0},
    'furnace':          {'a': 80000,  'b': 109000, 'n': 0.8,  'mf': 1.0},
}


########################################################################
# UNIT CONVERSIONS
########################################################################

LBS_TO_KG   = 0.453592
L_TO_M3     = 0.001
M3HR_TO_LS  = 1000 / 3600
GCC_TO_KGM3 = 1000
W_TO_MW     = 1e-6
W_TO_KW     = 1e-3


########################################################################
# TERMINAL CONTROL
########################################################################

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
            print("\n[CMD] Stop requested. Will stop after current sample finishes.")
        elif cmd == "status":
            print("\n[CMD] Script is alive.")
        elif cmd:
            print(f"\n[CMD] Unknown command: {cmd} | available: stop, status")


########################################################################
# CORE HELPERS
########################################################################

def Ce(equip_type, S):
    if S is None or S <= 0:
        return 0.0
    p = EQ_PARAMS[equip_type]
    base_cost_usd = (p['a'] + p['b'] * (S ** p['n'])) * p['mf']
    return base_cost_usd * CEPCI_RATIO * LOCATION_FACTOR_2026_UK * USD_TO_GBP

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

def clamp_feed_stage(feed_stage, nstage):
    return max(1, min(int(feed_stage), int(nstage) + 1))

def set_stage_and_link(stage_key, link_key, value):
    set_val(INPUT_PATHS[stage_key], value)
    if link_key in INPUT_PATHS:
        set_val(INPUT_PATHS[link_key], value)

def get_status():
    try:
        return str(APCase.Status)
    except:
        return "UNKNOWN"

def reinitialize_simulation(run_id="REINIT"):
    print(f"  [{run_id}] Reinitializing simulation...")
    try:
        APCase.Solver.Initialize()
        return True
    except Exception as e:
        print(f"  [{run_id}] ⚠️ Reinitialize failed: {e}")
        return False

def econ_ready(outputs):
    check_keys = [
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
    return any(outputs.get(k) is not None for k in check_keys)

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
# STATUS WAITER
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
            print(f"  [{run_id}] Economics done ✅ ({elapsed:.0f}s)")
            return s, True

        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

    s = get_status()
    print(f"  [{run_id}] Economics timeout after {timeout}s — last: {s}")
    return f"ECON_TIMEOUT ({s})", False


########################################################################
# APPLY INPUTS
########################################################################

def apply_inputs(s):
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
    apply_inputs(BASELINE)


########################################################################
# SAMPLE GENERATOR
########################################################################

def generate_sample():
    s = {}
    for name, (lo, hi) in BOUNDS_CONTINUOUS.items():
        s[name] = np.random.uniform(lo, hi)
    for name, (lo, hi) in BOUNDS_INTEGER.items():
        s[name] = int(np.random.randint(lo, hi + 1))

    s['hx1_temp'] = s['reactor_temp']
    s['b2_temp']  = 298.15

    s['meohcol_feed_stage'] = clamp_feed_stage(
        np.random.randint(1, s['meohcol_stages'] + 2), s['meohcol_stages'])
    s['estcol_feed_stage'] = clamp_feed_stage(
        np.random.randint(1, s['estcol_stages'] + 2), s['estcol_stages'])
    s['glycrcol_feed_stage'] = clamp_feed_stage(
        np.random.randint(1, s['glycrcol_stages'] + 2), s['glycrcol_stages'])

    return s


########################################################################
# TAC CALCULATION
########################################################################

def compute_TAC(o, s):
    try:
        ntrays_glycrcol = max(int(s['glycrcol_stages']) - 2, 0)
        ntrays_estcol   = max(int(s['estcol_stages']) - 2, 0)
        ntrays_meohcol  = max(int(s['meohcol_stages']) - 2, 0)

        mass_glycrcol_kg = (o.get('mass_glycrcol_lbs') or 0) * LBS_TO_KG
        mass_estcol_kg   = (o.get('mass_estcol_lbs') or 0) * LBS_TO_KG
        mass_meohcol_kg  = (o.get('mass_meohcol_lbs') or 0) * LBS_TO_KG
        mass_washcol_raw = (o.get('mass_washcol_lbs') or 0) * LBS_TO_KG
        mass_washcol_kg  = mass_washcol_raw if mass_washcol_raw > 0 else mass_estcol_kg * WASHCOL_SCALE

        vol_rd_glycrcol_m3 = (o.get('vol_rd_glycrcol_L') or 0) * L_TO_M3
        vol_rd_estcol_m3   = (o.get('vol_rd_estcol_L') or 0) * L_TO_M3
        vol_rd_meohcol_m3  = (o.get('vol_rd_meohcol_L') or 0) * L_TO_M3
        vol_filter_m3      = (o.get('vol_filter_L') or 0) * L_TO_M3
        vol_neutr_m3       = (o.get('vol_neutr_L') or 0) * L_TO_M3
        vol_reactor_m3     = (o.get('vol_reactor_L') or 0) * L_TO_M3

        flow_pump1_ls = (o.get('flow_pump1_m3hr') or 0) * M3HR_TO_LS
        flow_pump2_ls = (o.get('flow_pump2_m3hr') or 0) * M3HR_TO_LS
        flow_pump3_ls = (o.get('flow_pump3_m3hr') or 0) * M3HR_TO_LS

        mix1_ls    = mixer_Ls_from_kgs(o.get('mix1_kgs'), o.get('rho_mix1_gcc'))
        mix3_ls    = mixer_Ls_from_kgs(o.get('mix3_kgs'), o.get('rho_mix3_gcc'))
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
        C_S = Qr_steam_W * COST_STEAM_GBP_PER_J
        C_H = abs(o.get('reb_estcol_W') or 0) * COST_FURNACE_GBP_PER_J

        C_F = (
            (o.get('meoh_feed_kgs') or 0)  * PRICE_MEOH_GBP_PER_KG +
            (o.get('naoh_feed_kgs') or 0)  * PRICE_NAOH_GBP_PER_KG +
            (o.get('oil_feed_kgs') or 0)   * PRICE_OIL_GBP_PER_KG +
            (o.get('h3po4_feed_kgs') or 0) * PRICE_H3PO4_GBP_PER_KG +
            (o.get('water_feed_kgs') or 0) * PRICE_WATER_GBP_PER_KG
        )

        F_W = (
            (o.get('meohwat_kgs') or 0) +
            (o.get('watmeoh_kgs') or 0) +
            (o.get('solids_kgs') or 0)
        )
        C_W = F_W * COST_WASTE_GBP_PER_KG

        C_M = MAINTENANCE_FACTOR * CAPEX_2026 / (OPEX_HOURS_PER_YR * 3600)

        W_pump_kW = (
            abs(o.get('pump1_W') or 0) +
            abs(o.get('pump2_W') or 0) +
            abs(o.get('pump3_W') or 0)
        ) * W_TO_KW
        C_E = W_pump_kW * (COST_ELEC_GBP_PER_KWH / 3600)

        OPEX_per_s = C_S + C_H + C_F + C_W + C_M + C_E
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
            'opex_steam_gbps': C_S,
            'opex_furnace_gbps': C_H,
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
            'opex_steam_gbps', 'opex_furnace_gbps', 'opex_feed_gbps',
            'opex_waste_gbps', 'opex_maint_gbps', 'opex_elec_gbps'
        ]}


########################################################################
# BASE CASE TEST RUN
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

    outputs = {name: get_val(path) for name, path in OUTPUT_PATHS.items()}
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
# EXCEL SETUP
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
    'tac_steam_GBP_per_s',
    'tac_furnace_GBP_per_s',
    'tac_feed_GBP_per_s',
    'tac_waste_GBP_per_s',
    'tac_maint_GBP_per_s',
    'tac_elec_GBP_per_s'
]

common_tail_cols = ['run_status', 'sim_converged', 'econ_complete', 'attempt_id']

success_fieldnames = input_col_names + output_col_names + tac_col_names + common_tail_cols
fail_fieldnames = input_col_names + ['run_status', 'sim_converged', 'econ_complete', 'attempt_id']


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
    ws_success.append([row_dict.get(c) for c in success_fieldnames])
    wb.save(EXCEL_FILE)

def append_fail_row(row_dict):
    ws_failed.append([row_dict.get(c) for c in fail_fieldnames])
    wb.save(EXCEL_FILE)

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
# ASPEN CONNECTION
########################################################################

APCase = Cxs.CxsCase()
APCase.CaseFilePath = os.path.abspath('Biodiesel Production from Vegetable Oil$backup.bkp')
APCase.AttachToRunningCase()
APCase.Visible = True
APCase.SuppressDialogs = True
APCase.DisplayAlerts = False
APCase.Solver.SuppressDialogs = True
APCase.Solver.Initialize()

print("=" * 60)
print("  ECONOMICS BASIS: GBP (£)")
print(f"  USD_TO_GBP = {USD_TO_GBP:.4f}")
print(f"  EUR_TO_GBP = {EUR_TO_GBP:.4f}")
print(f"  CEPCI_RATIO = {CEPCI_RATIO:.4f}")
print(f"  LOCATION_FACTOR_2026_UK = {LOCATION_FACTOR_2026_UK:.4f}")
print(f"  Steam cost = £{COST_STEAM_GBP_PER_J:.3e}/J")
print(f"  Electricity cost = £{COST_ELEC_GBP_PER_KWH:.4f}/kWh")
print(f"  Furnace fuel cost = £{COST_FURNACE_GBP_PER_KWH:.4f}/kWh")
print(f"  Waste cost = £{COST_WASTE_GBP_PER_KG:.4f}/kg")
print(f"  CRF = {CRF:.4f}")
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
print("Type 'status' then press Enter to check the script is alive.\n")

ok_link = run_startup_baseline_test()
if not ok_link:
    raise RuntimeError("Startup base case test failed. Check Aspen link, model status, or paths before sampling.")

print("Starting sampling loop.\n")


########################################################################
# MAIN SAMPLING LOOP
########################################################################

while success_count < TARGET_SAMPLES and total_attempts < MAX_ATTEMPTS:
    total_attempts += 1
    rid = total_attempts

    sample = generate_sample()
    input_row = build_input_row(sample)

    reinitialize_simulation(rid)
    apply_inputs(sample)

    print(f"\n[{rid}] Running simulation...")
    try:
        APCase.Solver.Run()
    except Exception as e:
        fail_count += 1
        fail_row = dict(input_row)
        fail_row['run_status'] = f"SOLVER_RUN_EXCEPTION: {e}"
        fail_row['sim_converged'] = False
        fail_row['econ_complete'] = False
        fail_row['attempt_id'] = rid
        append_fail_row(fail_row)

        print(f"  [{rid}] ❌ Solver.Run() failed: {e}")
        print(f"  [{rid}] Running totals -> success: {success_count}, fail: {fail_count}")

        if STOP_REQUESTED:
            print(f"\n[{rid}] Stop request acknowledged. Exiting after current sample.")
            break

        reinitialize_simulation(rid)
        continue

    sim_status, sim_ok = wait_for_sim(rid, timeout=TIMEOUT_SIM)

    if not sim_ok:
        fail_count += 1
        fail_row = dict(input_row)
        fail_row['run_status'] = sim_status
        fail_row['sim_converged'] = False
        fail_row['econ_complete'] = False
        fail_row['attempt_id'] = rid
        append_fail_row(fail_row)

        print(f"  [{rid}] ❌ Simulation failed — saved to FAILED sheet")
        print(f"  [{rid}] Running totals -> success: {success_count}, fail: {fail_count}")

        if STOP_REQUESTED:
            print(f"\n[{rid}] Stop request acknowledged. Exiting after current sample.")
            break

        reinitialize_simulation(rid)
        continue

    print(f"  [{rid}] ✅ Simulation OK")
    print(f"  [{rid}] Waiting for economics (up to {TIMEOUT_ECON}s)...")
    econ_status, econ_ok_status = wait_for_econ(rid, timeout=TIMEOUT_ECON)

    outputs = {name: get_val(path) for name, path in OUTPUT_PATHS.items()}
    econ_ok_outputs = econ_ready(outputs)
    econ_ok = econ_ok_status or econ_ok_outputs

    tac = compute_TAC(outputs, sample)

    success_row = dict(input_row)

    for name in output_col_names:
        success_row[name] = outputs.get(name)

    success_row['tac_C_T_GBP']             = tac.get('C_T')
    success_row['tac_CAPEX_2026_GBP']      = tac.get('CAPEX_2026')
    success_row['tac_OPEX_annual_GBP']     = tac.get('OPEX_annual')
    success_row['tac_TAC_GBP_per_yr']      = tac.get('TAC')
    success_row['tac_prod_TAC_GBP_per_kg'] = tac.get('prod_TAC')
    success_row['tac_fame_purity']         = tac.get('fame_purity')
    success_row['tac_fame_kgyr']           = tac.get('fame_kgyr')
    success_row['tac_steam_GBP_per_s']     = tac.get('opex_steam_gbps')
    success_row['tac_furnace_GBP_per_s']   = tac.get('opex_furnace_gbps')
    success_row['tac_feed_GBP_per_s']      = tac.get('opex_feed_gbps')
    success_row['tac_waste_GBP_per_s']     = tac.get('opex_waste_gbps')
    success_row['tac_maint_GBP_per_s']     = tac.get('opex_maint_gbps')
    success_row['tac_elec_GBP_per_s']      = tac.get('opex_elec_gbps')
    success_row['run_status']              = econ_status
    success_row['sim_converged']           = sim_ok
    success_row['econ_complete']           = econ_ok
    success_row['attempt_id']              = rid

    append_success_row(success_row)
    success_count += 1

    if econ_ok_status:
        econ_flag = "💰 econ✅ (status)"
    elif econ_ok_outputs:
        econ_flag = "💰 econ✅ (outputs detected)"
    else:
        econ_flag = f"💰 econ❌ ({econ_status})"

    print(
        f"  [{rid}] ✅ Saved {success_count}/{TARGET_SAMPLES} | "
        f"TAC=£{tac.get('TAC') or 0:,.0f}/yr | "
        f"ProdTAC=£{tac.get('prod_TAC') or 0:.4f}/kg | "
        f"Purity={tac.get('fame_purity') or 0:.4f} | "
        f"GlyPurity={outputs.get('glycerol_purity') or 0:.4f} | {econ_flag}"
    )
    print(f"  [{rid}] Running totals -> success: {success_count}, fail: {fail_count}")

    if STOP_REQUESTED:
        print(f"\n[{rid}] Stop request acknowledged. Exiting after current sample.")
        break


########################################################################
# SUMMARY
########################################################################

print(f"\n{'='*60}")
print("  SAMPLING COMPLETE")
print(f"{'='*60}")
print(f"  Total attempts:  {total_attempts}")
print(f"  Saved success:   {success_count}")
print(f"  Saved failed:    {fail_count}")
print(f"  Success rate:    {success_count/max(total_attempts,1)*100:.1f}%")
print(f"  Saved to:        {EXCEL_FILE}")
if STOP_REQUESTED:
    print("  Stopped by user request after completing the current sample.")
print(f"{'='*60}")