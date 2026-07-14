import os
import time
import clr
import csv
import json
import platform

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

    class _CpuTimes:
        def __init__(self):
            self.user = 0.0
            self.system = 0.0

    class _Process:
        def __init__(self, pid=0, name="unknown.exe"):
            self.pid = pid
            self.info = {'pid': pid, 'name': name}

        def memory_info(self):
            return _MemInfo()

        def cpu_times(self):
            return _CpuTimes()

    def _cpu_freq():
        return _CpuFreq()

    def _virtual_memory():
        return _VMem()

    def _cpu_count(logical=True):
        try:
            c = os.cpu_count() or 1
            return c if logical else max(1, c // 2)
        except Exception:
            return 1

    def _Process_factory(pid):
        return _Process(pid)

    def _process_iter(attrs=None):
        return []

    class _psutil_stub:
        Process = staticmethod(_Process_factory)
        cpu_freq = staticmethod(_cpu_freq)
        virtual_memory = staticmethod(_virtual_memory)
        cpu_count = staticmethod(_cpu_count)
        process_iter = staticmethod(_process_iter)

    psutil = _psutil_stub()

import numpy as np
from scipy.stats import qmc
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

clr.AddReference(r'C:\Program Files\AspenTech\AprSystem V15.0\GUI\Xeq\AspenTech.AspenCxs.dll')
import AspenTech.AspenCxs as Cxs

########################################################################
# PARAMETERS — edit here only
########################################################################

TARGET_SAMPLES      = 500
CSV_FILE            = "biodiesel_LHS_results2.csv"
EXCEL_FILE          = "biodiesel_LHS_results2.xlsx"

TIMEOUT_SIM         = 180
TIMEOUT_ECON        = 75
POLL_INTERVAL       = 2.0
ECON_TRIGGER_DELAY  = 20

LHS_SEED            = 42
LHS_OVERSAMPLE      = 3.0

########################################################################
# VARIABLE BOUNDS (SI: K, seconds, kg/s)
########################################################################

CONTINUOUS_NAMES = [
    'reactor_temp',
    'reactor_restime',
    'meohcol_rr',
    'meohcol_dist',
    'estcol_rr',
    'estcol_bottom',
    'neutr_temp',
    'glycrcol_rr',
    'glycrcol_bottom',
    'hx2_temp',
]

CONTINUOUS_BOUNDS = [
    (323.0,  363.0),
    (1800.0, 10800.0),
    (1.5,    5.0),
    (0.0222, 0.0556),
    (1.5,    4.0),
    (0.0069, 0.0694),
    (298.0,  353.0),
    (1.5,    5.0),
    (0.0139, 0.0417),
    (298.0,  363.0),
]

INTEGER_NAMES = [
    'meohcol_stages',
    'washcol_stages',
    'estcol_stages',
    'glycrcol_stages',
]

INTEGER_BOUNDS = [
    (4, 10),
    (4, 10),
    (4, 10),
    (4, 10),
]

N_CONTINUOUS = len(CONTINUOUS_NAMES)
N_INTEGER    = len(INTEGER_NAMES)
N_DIMS       = N_CONTINUOUS + N_INTEGER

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
    'fame_total_kgs':     "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'fame_methyl_o_kgs':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-O",
    'fame_methyl_p_kgs':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-P",
    'fame_methyl_m_kgs':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-M",
    'fame_methyl_s_kgs':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-S",
    'fame_methy_li_kgs':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHY-LI",
    'glycerol_kgs':       "Top.appModel.Streams.GLYCEROL.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'meohrec_kgs':        "Top.appModel.Streams.MEOHREC.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'reb_glycrcol_W':     "Top.appModel.Blocks.GLYCRCOL.Output.REB_DUTY",
    'reb_meohcol_W':      "Top.appModel.Blocks.MEOHCOL.Output.REB_DUTY",
    'reb_estcol_W':       "Top.appModel.Blocks.ESTCOL.Output.REB_DUTY",
    'cond_glycrcol_W':    "Top.appModel.Blocks.GLYCRCOL.Output.COND_DUTY",
    'cond_meohcol_W':     "Top.appModel.Blocks.MEOHCOL.Output.COND_DUTY",
    'cond_estcol_W':      "Top.appModel.Blocks.ESTCOL.Output.COND_DUTY",
    'pump1_W':            "Top.appModel.Blocks.PUMP1.Output.ELEC_POWER",
    'pump2_W':            "Top.appModel.Blocks.PUMP2.Output.ELEC_POWER",
    'pump3_W':            "Top.appModel.Blocks.PUMP3.Output.ELEC_POWER",
    'meohwat_kgs':        "Top.appModel.Streams.MEOHWAT.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'watmeoh_kgs':        "Top.appModel.Streams.WATMEOH.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'solids_kgs':         "Top.appModel.Streams.SOLIDS.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'meoh_feed_kgs':      "Top.appModel.Streams.MEOH.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'naoh_feed_kgs':      "Top.appModel.Streams.NAOH.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'oil_feed_kgs':       "Top.appModel.Streams.OIL.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'h3po4_feed_kgs':     "Top.appModel.Streams.H3PO4.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'water_feed_kgs':     "Top.appModel.Streams.WATER.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'flow_oilrec_kgs':    "Top.appModel.Streams.OILREC.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'mass_glycrcol_lbs':  "Top.appModel.AllRecords.2f0f7789-4bf7-41e6-b761-05f83d1fcfc6.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",
    'mass_estcol_lbs':    "Top.appModel.AllRecords.9bd28c00-64d5-416d-b06c-2780ed255a2b.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",
    'mass_meohcol_lbs':   "Top.appModel.AllRecords.a61b2ccc-54d5-41cd-a0be-038b39c84f4b.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",
    'mass_washcol_lbs':   "Top.appModel.AllRecords.fa6f966c-d236-4c62-8b28-63d43e0788e9.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",
    'diam_glycrcol_m':    "Top.appModel.AllRecords.2f0f7789-4bf7-41e6-b761-05f83d1fcfc6.01DDAC58-D612-4EF9-9473-BF506DBAF050",
    'diam_estcol_m':      "Top.appModel.AllRecords.9bd28c00-64d5-416d-b06c-2780ed255a2b.01DDAC58-D612-4EF9-9473-BF506DBAF050",
    'diam_washcol_m':     "Top.appModel.AllRecords.fa6f966c-d236-4c62-8b28-63d43e0788e9.01DDAC58-D612-4EF9-9473-BF506DBAF050",
    'diam_meohcol_m':     "Top.appModel.AllRecords.a61b2ccc-54d5-41cd-a0be-038b39c84f4b.01DDAC58-D612-4EF9-9473-BF506DBAF050",
    'area_cond_glycrcol': "Top.appModel.AllRecords.55951622-c754-4874-a5a6-5a0b565e8588.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_cond_estcol':   "Top.appModel.AllRecords.5d8ff252-b3a8-482c-abef-65c5e79ea151.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_cond_meohcol':  "Top.appModel.AllRecords.ca41b0d0-21be-4ad3-a758-a633c77069aa.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_hx1':           "Top.appModel.AllRecords.b4978273-9f7f-41ca-8e61-dbaad2b6080a.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_b2':            "Top.appModel.AllRecords.9eaa5bda-e2ee-4a75-a67b-e59617301096.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_hx2':           "Top.appModel.AllRecords.8e568113-1cfb-49fc-9449-bebe476f226b.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",
    'area_reb_glycrcol':  "Top.appModel.AllRecords.70047713-32a0-4685-8a82-80b2f5c25422.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",
    'area_reb_estcol':    "Top.appModel.AllRecords.0100521d-5175-4001-8cc8-3719636989be.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",
    'area_reb_meohcol':   "Top.appModel.AllRecords.8f62116d-11b6-455c-aa08-1d136d3ac029.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",
    'vol_rd_glycrcol_L':  "Top.appModel.AllRecords.e5807e41-5204-4df5-9c13-4b0b8e5d996b.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",
    'vol_rd_estcol_L':    "Top.appModel.AllRecords.7571e636-c82e-430b-971d-4ab2fd01b3dc.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",
    'vol_rd_meohcol_L':   "Top.appModel.AllRecords.8905c330-d312-44eb-bac5-bd70b4dd70ec.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",
    'vol_filter_L':       "Top.appModel.AllRecords.69619360-282a-4950-aba3-370479f374f5.BD21FBC1-673A-441F-B621-B520510AF2E5",
    'vol_neutr_L':        "Top.appModel.AllRecords.a9f8de88-b17c-4e61-87d9-c18ae05e6859.6BD8042D-8792-415A-9B24-FD19A2CA95AF",
    'vol_reactor_L':      "Top.appModel.AllRecords.5921d1d0-092b-425b-9eab-94ee736a5c89.6BD8042D-8792-415A-9B24-FD19A2CA95AF",
    'flow_pump1_m3hr':    "Top.appModel.AllRecords.56f55749-4eb0-4c95-be61-91dbe4e3b94a.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",
    'flow_pump2_m3hr':    "Top.appModel.AllRecords.05386ed2-60d5-4f63-989a-2e50fff24376.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",
    'flow_pump3_m3hr':    "Top.appModel.AllRecords.fe59fec9-c8d4-426c-a957-c4b58d73d629.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",
    'mix1_kgs':           "Top.appModel.Streams.MIX1.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'mix3_kgs':           "Top.appModel.Streams.MIX3.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'stream2_kgs':        "Top.appModel.Streams.2.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'rho_mix1_gcc':       "Top.appModel.Streams.MIX1.SharedData.Substreams.MIXED.ResolvedMassDensity",
    'rho_mix3_gcc':       "Top.appModel.Streams.MIX3.SharedData.Substreams.MIXED.ResolvedMassDensity",
    'rho_stream2_gcc':    "Top.appModel.Streams.2.SharedData.Substreams.MIXED.ResolvedMassDensity",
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
# COST PARAMETERS — GBP 2026
########################################################################

PRICE_MEOH           = 0.796
PRICE_NAOH           = 0.203
PRICE_OIL            = 0.890
PRICE_H3PO4          = 1.095
PRICE_WATER          = 0.0

COST_WASTE_PER_KG    = 0.22
COST_ELEC_PER_KWH    = 0.2434
COST_GAS_PER_KWH     = 0.042
COST_FURNACE_PER_KWH = 0.0364

H_VAP_KJK            = 2189.0
ETA_BOILER           = 0.80
ETA_TURBINE          = 0.85
H_TURBINE_KJK        = 500.0

RHO_CP_WATER         = 4180.0
DELTA_T_CW           = 10.0
E_CW_KWH_M3          = 0.4
PRICE_CW_MAKEUP      = 0.004

LANG_FACTOR          = 4.0
LOCATION_FACTOR      = 1.25
CEPCI_2010           = 532.9
CEPCI_2026           = 853.9
CEPCI_RATIO          = CEPCI_2026 / CEPCI_2010
USD_TO_GBP           = 0.75
WASHCOL_SCALE        = 1.1

INTEREST_RATE        = 0.15
PLANT_LIFE_YR        = 10
OPEX_HOURS           = 8000
OPEX_SECONDS         = OPEX_HOURS * 3600
MAINT_FACTOR         = 0.03
CRF = INTEREST_RATE / (1 - (1 + INTEREST_RATE) ** (-PLANT_LIFE_YR))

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

LBS_TO_KG   = 0.453592
L_TO_M3     = 0.001
M3HR_TO_LS  = 1000 / 3600
GCC_TO_KGM3 = 1000
W_TO_KW     = 1e-3
W_TO_MW     = 1e-6

########################################################################
# COST HELPERS
########################################################################

def Ce(equip_type, S):
    if S is None or S <= 0:
        return 0.0
    p = EQ_PARAMS[equip_type]
    Ce_usd_2010 = p['mf'] * (p['a'] + p['b'] * (S ** p['n']))
    return Ce_usd_2010 * CEPCI_RATIO * USD_TO_GBP

def mixer_Ls(kgs, gcc):
    if not kgs or not gcc or gcc <= 0:
        return 0.0
    return (kgs / (gcc * GCC_TO_KGM3)) * 1000

def steam_unit_cost_per_kg():
    cost_fuel   = COST_GAS_PER_KWH * H_VAP_KJK / (ETA_BOILER * 3600)
    credit_elec = COST_ELEC_PER_KWH * ETA_TURBINE * H_TURBINE_KJK / 3600
    return cost_fuel - credit_elec

def cooling_water_unit_cost_per_m3():
    return E_CW_KWH_M3 * COST_ELEC_PER_KWH + PRICE_CW_MAKEUP

########################################################################
# TAC CALCULATION
########################################################################

def compute_TAC(o, s):
    try:
        ntrays_glycrcol = max(int(s['glycrcol_stages']) - 2, 0)
        ntrays_estcol   = max(int(s['estcol_stages'])   - 2, 0)
        ntrays_meohcol  = max(int(s['meohcol_stages'])  - 2, 0)

        mass_glycrcol_kg = (o.get('mass_glycrcol_lbs') or 0) * LBS_TO_KG
        mass_estcol_kg   = (o.get('mass_estcol_lbs')   or 0) * LBS_TO_KG
        mass_meohcol_kg  = (o.get('mass_meohcol_lbs')  or 0) * LBS_TO_KG
        mass_washcol_raw = (o.get('mass_washcol_lbs')  or 0) * LBS_TO_KG
        mass_washcol_kg  = mass_washcol_raw if mass_washcol_raw > 0 else mass_estcol_kg * WASHCOL_SCALE

        vol_rd_glycrcol = (o.get('vol_rd_glycrcol_L') or 0) * L_TO_M3
        vol_rd_estcol   = (o.get('vol_rd_estcol_L')   or 0) * L_TO_M3
        vol_rd_meohcol  = (o.get('vol_rd_meohcol_L')  or 0) * L_TO_M3
        vol_filter      = (o.get('vol_filter_L')      or 0) * L_TO_M3
        vol_neutr       = (o.get('vol_neutr_L')       or 0) * L_TO_M3
        vol_reactor     = (o.get('vol_reactor_L')     or 0) * L_TO_M3

        flow_pump1_ls = (o.get('flow_pump1_m3hr') or 0) * M3HR_TO_LS
        flow_pump2_ls = (o.get('flow_pump2_m3hr') or 0) * M3HR_TO_LS
        flow_pump3_ls = (o.get('flow_pump3_m3hr') or 0) * M3HR_TO_LS

        mix1_ls    = mixer_Ls(o.get('mix1_kgs'),    o.get('rho_mix1_gcc'))
        mix3_ls    = mixer_Ls(o.get('mix3_kgs'),    o.get('rho_mix3_gcc'))
        stream2_ls = mixer_Ls(o.get('stream2_kgs'), o.get('rho_stream2_gcc'))

        furnace_MW = abs(o.get('reb_estcol_W') or 0) * W_TO_MW

        capex = {
            'PV_GLYCRCOL':    Ce('pressure_vessel',  mass_glycrcol_kg),
            'PV_ESTCOL':      Ce('pressure_vessel',  mass_estcol_kg),
            'PV_MEOHCOL':     Ce('pressure_vessel',  mass_meohcol_kg),
            'PV_WASHCOL':     Ce('pressure_vessel',  mass_washcol_kg),
            'TRAYS_GLYCRCOL': Ce('sieve_tray', o.get('diam_glycrcol_m') or 0) * ntrays_glycrcol,
            'TRAYS_ESTCOL':   Ce('sieve_tray', o.get('diam_estcol_m')   or 0) * ntrays_estcol,
            'TRAYS_MEOHCOL':  Ce('sieve_tray', o.get('diam_meohcol_m')  or 0) * ntrays_meohcol,
            'REB_GLYCRCOL':   Ce('reboiler_kettle', o.get('area_reb_glycrcol') or 0),
            'REB_MEOHCOL':    Ce('reboiler_kettle', o.get('area_reb_meohcol')  or 0),
            'FURNACE_ESTCOL': Ce('furnace', furnace_MW),
            'REB_ESTCOL_HEX': Ce('reboiler_kettle', o.get('area_reb_estcol')   or 0),
            'COND_GLYCRCOL':  Ce('condenser_tube', o.get('area_cond_glycrcol') or 0),
            'COND_ESTCOL':    Ce('condenser_tube', o.get('area_cond_estcol')   or 0),
            'COND_MEOHCOL':   Ce('condenser_tube', o.get('area_cond_meohcol')  or 0),
            'HX1':            Ce('heat_exchanger', o.get('area_hx1') or 0),
            'HX2':            Ce('heat_exchanger', o.get('area_hx2') or 0),
            'B2':             Ce('heat_exchanger', o.get('area_b2')  or 0),
            'RD_GLYCRCOL':    Ce('reflux_drum',    vol_rd_glycrcol),
            'RD_ESTCOL':      Ce('reflux_drum',    vol_rd_estcol),
            'RD_MEOHCOL':     Ce('reflux_drum',    vol_rd_meohcol),
            'FILTER':         Ce('filter',          vol_filter),
            'REACTOR_MAIN':   Ce('reactor_jacketed', vol_reactor),
            'REACTOR_NEUTR':  Ce('reactor_jacketed', vol_neutr),
            'PUMP1':          Ce('pump_centrifugal', flow_pump1_ls),
            'PUMP2':          Ce('pump_centrifugal', flow_pump2_ls),
            'PUMP3':          Ce('pump_centrifugal', flow_pump3_ls),
            'MIX1':           Ce('static_mixer', mix1_ls),
            'MIX3':           Ce('static_mixer', mix3_ls),
            'STREAM2_MIX':    Ce('static_mixer', stream2_ls),
        }

        C_T        = sum(capex.values())
        CAPEX_ISBL = LANG_FACTOR * C_T
        CAPEX_2026 = LOCATION_FACTOR * CAPEX_ISBL

        Qr_steam_W = abs(o.get('reb_glycrcol_W') or 0) + abs(o.get('reb_meohcol_W') or 0)
        mdot_steam = Qr_steam_W / (H_VAP_KJK * 1000)
        C_S        = mdot_steam * steam_unit_cost_per_kg()

        C_H = abs(o.get('reb_estcol_W') or 0) * W_TO_KW * (COST_FURNACE_PER_KWH / 3600)

        C_F = (
            (o.get('meoh_feed_kgs')  or 0) * PRICE_MEOH  +
            (o.get('naoh_feed_kgs')  or 0) * PRICE_NAOH  +
            (o.get('oil_feed_kgs')   or 0) * PRICE_OIL   +
            (o.get('h3po4_feed_kgs') or 0) * PRICE_H3PO4 +
            (o.get('water_feed_kgs') or 0) * PRICE_WATER
        )

        F_W = (
            (o.get('meohwat_kgs') or 0) +
            (o.get('watmeoh_kgs') or 0) +
            (o.get('solids_kgs')  or 0)
        )
        C_W = F_W * COST_WASTE_PER_KG

        C_M = MAINT_FACTOR * CAPEX_2026 / OPEX_SECONDS

        W_pump_kW = (
            abs(o.get('pump1_W') or 0) +
            abs(o.get('pump2_W') or 0) +
            abs(o.get('pump3_W') or 0)
        ) * W_TO_KW
        C_E = W_pump_kW * (COST_ELEC_PER_KWH / 3600)

        Q_cond_W = (
            abs(o.get('cond_glycrcol_W') or 0) +
            abs(o.get('cond_meohcol_W')  or 0) +
            abs(o.get('cond_estcol_W')   or 0)
        )
        mdot_cw = Q_cond_W / (RHO_CP_WATER * 1000 * DELTA_T_CW)
        C_C     = mdot_cw * cooling_water_unit_cost_per_m3()

        OPEX_per_s   = C_S + C_H + C_F + C_W + C_M + C_E + C_C
        OPEX_annual  = OPEX_per_s * OPEX_SECONDS
        Annual_CAPEX = CAPEX_2026 * CRF
        TAC          = Annual_CAPEX + OPEX_annual

        fame_kgs  = o.get('fame_total_kgs') or 0
        fame_kgyr = fame_kgs * OPEX_SECONDS
        prod_TAC  = TAC / fame_kgyr if fame_kgyr > 0 else None

        fame_sum = sum(o.get(k) or 0 for k in [
            'fame_methyl_o_kgs', 'fame_methyl_p_kgs', 'fame_methyl_m_kgs',
            'fame_methyl_s_kgs', 'fame_methy_li_kgs'
        ])
        fame_purity = fame_sum / fame_kgs if fame_kgs > 0 else None

        return {
            'C_T': C_T, 'CAPEX_ISBL': CAPEX_ISBL, 'CAPEX_2026': CAPEX_2026,
            'C_S_annual': C_S * OPEX_SECONDS,
            'C_H_annual': C_H * OPEX_SECONDS,
            'C_F_annual': C_F * OPEX_SECONDS,
            'C_W_annual': C_W * OPEX_SECONDS,
            'C_M_annual': C_M * OPEX_SECONDS,
            'C_E_annual': C_E * OPEX_SECONDS,
            'C_C_annual': C_C * OPEX_SECONDS,
            'OPEX_annual': OPEX_annual,
            'Annual_CAPEX': Annual_CAPEX,
            'TAC': TAC, 'prod_TAC': prod_TAC,
            'fame_purity': fame_purity, 'fame_kgyr': fame_kgyr,
        }
    except Exception as e:
        print(f"  ⚠️ TAC error: {e}")
        return {k: None for k in [
            'C_T','CAPEX_ISBL','CAPEX_2026',
            'C_S_annual','C_H_annual','C_F_annual','C_W_annual',
            'C_M_annual','C_E_annual','C_C_annual',
            'OPEX_annual','Annual_CAPEX','TAC','prod_TAC',
            'fame_purity','fame_kgyr'
        ]}

########################################################################
# COMPUTATIONAL COST TRACKING
########################################################################

def safe_virtual_memory_percent():
    try:
        vm = psutil.virtual_memory()
        pct = getattr(vm, "percent", None)
        return float(pct) if isinstance(pct, (int, float)) else None
    except Exception:
        return None

def get_hardware_info():
    try:
        cpu_freq = psutil.cpu_freq()
    except Exception:
        cpu_freq = None

    try:
        vm = psutil.virtual_memory()
    except Exception:
        vm = None

    freq_max = getattr(cpu_freq, "max", None)
    freq_cur = getattr(cpu_freq, "current", None)
    ram_total = getattr(vm, "total", None)

    return {
        "timestamp":            datetime.now().isoformat(),
        "platform":             platform.platform(),
        "processor":            platform.processor(),
        "hostname":             platform.node(),
        "cpu_physical_cores":   psutil.cpu_count(logical=False) if hasattr(psutil, "cpu_count") else None,
        "cpu_logical_cores":    psutil.cpu_count(logical=True)  if hasattr(psutil, "cpu_count") else None,
        "cpu_freq_max_mhz":     round(freq_max, 1) if isinstance(freq_max, (int, float)) else None,
        "cpu_freq_current_mhz": round(freq_cur, 1) if isinstance(freq_cur, (int, float)) else None,
        "total_ram_gb":         round(ram_total / (1024**3), 2) if isinstance(ram_total, (int, float)) else None,
        "python_version":       platform.python_version(),
    }

def find_process_by_names(names):
    if not hasattr(psutil, "process_iter"):
        return None

    try:
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                pname = proc.info.get('name')
                if pname and pname.lower() in names:
                    return proc
            except Exception:
                pass
    except Exception:
        return None

    return None

def snapshot(proc):
    if proc is None:
        return None
    try:
        t = proc.cpu_times()
        m = proc.memory_info()
        return {'user': t.user, 'system': t.system, 'rss_mb': m.rss / (1024**2)}
    except Exception:
        return None

def delta_cpu(s0, s1):
    if s0 is None or s1 is None:
        return None
    return round((s1['user'] - s0['user']) + (s1['system'] - s0['system']), 3)

########################################################################
# ASPEN HELPERS
########################################################################

def get_status():
    try:
        return str(APCase.Status)
    except:
        return "UNKNOWN"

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

def clamp_feed_stage(val, nstage):
    return max(2, min(int(val), max(2, int(nstage) - 1)))

def set_stage_and_link(stage_key, link_key, value):
    set_val(INPUT_PATHS[stage_key], value)
    if link_key in INPUT_PATHS:
        set_val(INPUT_PATHS[link_key], value)

def wait_for_sim(run_id, timeout=TIMEOUT_SIM):
    last_s  = ""
    elapsed = 0.0
    while elapsed < timeout:
        s = get_status()
        if s != last_s:
            print(f"  [{run_id}] {elapsed:>6.0f}s  {s}")
            last_s = s
        if "Results Available" in s:
            return s, True
        if "Errors" in s and "Results Available" not in s:
            return s, False
        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL
    s = get_status()
    return f"TIMEOUT ({s})", False

def wait_for_econ(run_id, timeout=TIMEOUT_ECON):
    elapsed   = 0.0
    triggered = False
    while elapsed < timeout:
        s = get_status()
        if "Costing: Evaluated" in s:
            print(f"  [{run_id}] Economics ✅ ({elapsed:.0f}s)")
            return s, True
        if "Results Available" in s and not triggered and elapsed >= ECON_TRIGGER_DELAY:
            print(f"  [{run_id}] Triggering economics manually...")
            try:
                APCase.Costing.Run()
                triggered = True
            except Exception as e:
                print(f"  [{run_id}] ⚠️ Costing trigger failed: {e}")
                return s, False
        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL
    s = get_status()
    print(f"  [{run_id}] Economics TIMEOUT — recording process outputs only")
    return f"ECON_TIMEOUT ({s})", False

########################################################################
# WASHCOL ESTIMATE CLEANUP
########################################################################

WASHCOL_MAX_STAGE  = 30
WASHCOL_COMPONENTS = [
    "METHANOL","METHYL-O","GLYCEROL","NAOH","WATER",
    "METHYL-P","METHYL-M","METHYL-S","METHY-LI",
    "1-M","1-P","1-S","1-O","1-LI","MM","PP","OO","PO","PLI","MP",
    "PS","OS","LIO","MLI","OOO","MMM","PPP","PPS","PPO","POS","MMP",
    "PPLI","POO","PLIO","OOS","OOLI","MPLI"
]

def clear_washcol_estimates(new_stages):
    for tray in range(new_stages + 1, WASHCOL_MAX_STAGE + 1):
        p = f"Top.appModel.Blocks.WASHCOL.Input.TEMP_EST.{tray}"
        try:
            node = APCase.Tree.FindNode(p)
            if node:
                node.Remove()
        except:
            set_val(p, 333.15)
        for comp in WASHCOL_COMPONENTS:
            for est in ["X1_EST", "X2_EST"]:
                pc = f"Top.appModel.Blocks.WASHCOL.Input.{est}.{tray}.{comp}"
                try:
                    node = APCase.Tree.FindNode(pc)
                    if node:
                        node.Remove()
                except:
                    set_val(pc, 0.0)

########################################################################
# APPLY INPUTS / RESET
########################################################################

def apply_inputs(s):
    old_wash = int(round(get_val(INPUT_PATHS['washcol_stages']) or BASELINE['washcol_stages']))
    if int(s['washcol_stages']) < old_wash:
        clear_washcol_estimates(int(s['washcol_stages']))

    set_val(INPUT_PATHS['reactor_temp'],        s['reactor_temp'])
    set_val(INPUT_PATHS['reactor_restime'],     s['reactor_restime'])
    set_stage_and_link('meohcol_stages', 'meohcol_stages_lnk', s['meohcol_stages'])
    set_val(INPUT_PATHS['meohcol_rr'],          s['meohcol_rr'])
    set_val(INPUT_PATHS['meohcol_dist'],        s['meohcol_dist'])
    set_val(INPUT_PATHS['meohcol_feed_stage'],  s['meohcol_feed_stage'])
    set_val(INPUT_PATHS['washcol_stages'],      s['washcol_stages'])
    set_val(INPUT_PATHS['estcol_stages'],       s['estcol_stages'])
    set_val(INPUT_PATHS['estcol_rr'],           s['estcol_rr'])
    set_val(INPUT_PATHS['estcol_bottom'],       s['estcol_bottom'])
    set_val(INPUT_PATHS['estcol_feed_stage'],   s['estcol_feed_stage'])
    set_val(INPUT_PATHS['neutr_temp'],          s['neutr_temp'])
    set_stage_and_link('glycrcol_stages', 'glycrcol_stages_lnk', s['glycrcol_stages'])
    set_val(INPUT_PATHS['glycrcol_rr'],         s['glycrcol_rr'])
    set_val(INPUT_PATHS['glycrcol_bottom'],     s['glycrcol_bottom'])
    set_val(INPUT_PATHS['glycrcol_feed_stage'], s['glycrcol_feed_stage'])
    set_val(INPUT_PATHS['hx1_temp'],            s['hx1_temp'])
    set_val(INPUT_PATHS['b2_temp'],             s['b2_temp'])
    set_val(INPUT_PATHS['hx2_temp'],            s['hx2_temp'])

def reset_to_baseline(run_id="RESET"):
    print(f"  [{run_id}] Resetting to baseline...")
    apply_inputs(BASELINE)
    APCase.Solver.Run()
    _, sim_ok = wait_for_sim(run_id, timeout=TIMEOUT_SIM)
    if sim_ok:
        wait_for_econ(run_id, timeout=TIMEOUT_ECON)
    print(f"  [{run_id}] Reset done.")

########################################################################
# LHS SAMPLE GENERATION
########################################################################

def generate_lhs_samples(n_samples, seed=LHS_SEED):
    sampler   = qmc.LatinHypercube(d=N_DIMS, seed=seed)
    unit_cube = sampler.random(n=n_samples)

    cont_lo   = np.array([b[0] for b in CONTINUOUS_BOUNDS], dtype=float)
    cont_hi   = np.array([b[1] for b in CONTINUOUS_BOUNDS], dtype=float)
    cont_vals = qmc.scale(unit_cube[:, :N_CONTINUOUS], cont_lo, cont_hi)

    int_lo    = np.array([b[0] for b in INTEGER_BOUNDS], dtype=float)
    int_hi    = np.array([b[1] for b in INTEGER_BOUNDS], dtype=float)
    int_raw   = qmc.scale(unit_cube[:, N_CONTINUOUS:], int_lo, int_hi + 1.0 - 1e-9)
    int_vals  = np.floor(int_raw).astype(int)
    int_vals  = np.clip(int_vals, int_lo.astype(int), int_hi.astype(int))

    samples = []
    for i in range(n_samples):
        s = {}

        for j, name in enumerate(CONTINUOUS_NAMES):
            s[name] = float(cont_vals[i, j])

        for j, name in enumerate(INTEGER_NAMES):
            s[name] = int(int_vals[i, j])

        s['hx1_temp'] = s['reactor_temp']
        s['b2_temp']  = 298.15

        s['meohcol_feed_stage'] = clamp_feed_stage(
            s['meohcol_stages'] // 2,
            s['meohcol_stages']
        )
        s['estcol_feed_stage'] = clamp_feed_stage(
            s['estcol_stages'] // 2,
            s['estcol_stages']
        )
        s['glycrcol_feed_stage'] = clamp_feed_stage(
            s['glycrcol_stages'] // 2,
            s['glycrcol_stages']
        )

        samples.append(s)

    print(
        f"  LHS: {n_samples} samples, {N_DIMS} dims "
        f"({N_CONTINUOUS} continuous + {N_INTEGER} integer), seed={seed}"
    )
    return samples

########################################################################
# CSV / EXCEL COLUMN DEFINITIONS
########################################################################

input_col_names = [
    'in_reactor_temp_K', 'in_reactor_restime_s',
    'in_meohcol_stages', 'in_meohcol_rr',
    'in_meohcol_dist_kgs', 'in_meohcol_feed_stage',
    'in_washcol_stages',
    'in_estcol_stages', 'in_estcol_rr',
    'in_estcol_bottom_kgs', 'in_estcol_feed_stage',
    'in_neutr_temp_K',
    'in_glycrcol_stages', 'in_glycrcol_rr',
    'in_glycrcol_bottom_kgs', 'in_glycrcol_feed_stage',
    'in_hx1_temp_K', 'in_b2_temp_K', 'in_hx2_temp_K',
]

tac_col_names = [
    'tac_C_T_GBP', 'tac_CAPEX_ISBL_GBP', 'tac_CAPEX_2026_GBP',
    'tac_C_S_annual_GBP', 'tac_C_H_annual_GBP', 'tac_C_F_annual_GBP',
    'tac_C_W_annual_GBP', 'tac_C_M_annual_GBP', 'tac_C_E_annual_GBP',
    'tac_C_C_annual_GBP', 'tac_OPEX_annual_GBP', 'tac_Annual_CAPEX_GBP',
    'tac_TAC_GBP', 'tac_prod_TAC_GBP_per_kg', 'tac_fame_purity', 'tac_fame_kgyr',
]

timing_col_names = [
    'timing_wall_s', 'timing_aspen_cpu_total_s',
    'timing_aspen_cpu_user_s', 'timing_aspen_cpu_system_s',
    'timing_aspen_ram_mb', 'timing_excel_cpu_total_s',
    'timing_python_cpu_s', 'timing_ram_pct_start', 'timing_ram_pct_end',
]

output_col_names = list(OUTPUT_PATHS.keys())
common_tail      = ['lhs_index', 'run_attempt', 'run_status', 'sim_converged', 'econ_complete']
all_fieldnames   = input_col_names + output_col_names + tac_col_names + timing_col_names + common_tail

with open(CSV_FILE, 'w', newline='') as f:
    csv.DictWriter(f, fieldnames=all_fieldnames).writeheader()

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "LHS Results"
ws.append(all_fieldnames)
hdr_fill = PatternFill("solid", fgColor="1F497D")
hdr_font = Font(bold=True, color="FFFFFF", name="Segoe UI", size=10)
for cell in ws[1]:
    cell.fill = hdr_fill
    cell.font = hdr_font
    cell.alignment = Alignment(horizontal="center", wrap_text=True)
wb.save(EXCEL_FILE)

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

aspen_proc = find_process_by_names({'aspenplus.exe', 'aspentech.exe', 'apmplus.exe', 'aprsystem.exe'})
excel_proc = find_process_by_names({'excel.exe'})
print(f"Aspen PID: {aspen_proc.pid if aspen_proc else 'NOT FOUND'}")
print(f"Excel PID: {excel_proc.pid if excel_proc else 'NOT FOUND'}")

hw_info = get_hardware_info()
ws_hw = wb.create_sheet("HARDWARE")
ws_hw.append(["Parameter", "Value"])
for k, v in hw_info.items():
    ws_hw.append([k, str(v)])
ws_hw.append([])
ws_hw.append(["LHS Parameters", ""])
ws_hw.append(["n_samples_target", TARGET_SAMPLES])
ws_hw.append(["n_dimensions",     N_DIMS])
ws_hw.append(["n_continuous",     N_CONTINUOUS])
ws_hw.append(["n_integer",        N_INTEGER])
ws_hw.append(["seed",             LHS_SEED])
ws_hw.append(["oversample_factor",LHS_OVERSAMPLE])
wb.save(EXCEL_FILE)
print(json.dumps(hw_info, indent=2))

print("\nRunning baseline check...")
reset_to_baseline("INIT")
print(f"\nCRF={CRF:.4f} | Steam cost=£{steam_unit_cost_per_kg():.4f}/kg | Target={TARGET_SAMPLES} samples\n")

########################################################################
# PRE-GENERATE LHS SAMPLES WITH OVERSAMPLING
########################################################################

n_generate = int(TARGET_SAMPLES * LHS_OVERSAMPLE)
print(f"Generating {n_generate} LHS samples (oversample={LHS_OVERSAMPLE}×)...")
all_samples = generate_lhs_samples(n_generate, seed=LHS_SEED)
print("Generation complete. Starting simulation loop.\n")

########################################################################
# MAIN LOOP
########################################################################

success_count = 0
error_count   = 0
attempt       = 0

for lhs_idx, sample in enumerate(all_samples):

    if success_count >= TARGET_SAMPLES:
        print(f"\nTarget of {TARGET_SAMPLES} samples reached. Stopping.")
        break

    attempt += 1
    rid = attempt

    print(
        f"\n[{rid}] LHS {lhs_idx+1}/{n_generate} | "
        f"Successes: {success_count}/{TARGET_SAMPLES} | "
        f"Errors: {error_count}"
    )

    apply_inputs(sample)

    wall_start       = time.perf_counter()
    py_cpu_start     = time.process_time()
    snap_aspen_start = snapshot(aspen_proc)
    snap_excel_start = snapshot(excel_proc)
    ram_pct_start    = safe_virtual_memory_percent()

    try:
        APCase.Solver.Run()
    except Exception as e:
        print(f"  [{rid}] ❌ Solver.Run() exception: {e}")
        error_count += 1
        reset_to_baseline(rid)
        continue

    sim_status, sim_ok = wait_for_sim(rid, timeout=TIMEOUT_SIM)

    if not sim_ok:
        error_count += 1
        print(f"  [{rid}] ❌ Simulation failed: {sim_status}")

        fail_row = {col: None for col in all_fieldnames}
        fail_row.update({
            'in_reactor_temp_K':   round(sample['reactor_temp'], 3),
            'in_reactor_restime_s': round(sample['reactor_restime'], 1),
            'in_meohcol_stages':   sample['meohcol_stages'],
            'in_washcol_stages':   sample['washcol_stages'],
            'in_estcol_stages':    sample['estcol_stages'],
            'in_glycrcol_stages':  sample['glycrcol_stages'],
            'lhs_index':           lhs_idx,
            'run_attempt':         rid,
            'run_status':          sim_status,
            'sim_converged':       False,
            'econ_complete':       False,
        })

        with open(CSV_FILE, 'a', newline='') as f:
            csv.DictWriter(f, fieldnames=all_fieldnames).writerow(fail_row)

        reset_to_baseline(rid)
        continue

    econ_status, econ_ok = wait_for_econ(rid, timeout=TIMEOUT_ECON)

    wall_end         = time.perf_counter()
    py_cpu_end       = time.process_time()
    snap_aspen_end   = snapshot(aspen_proc)
    snap_excel_end   = snapshot(excel_proc)
    ram_pct_end      = safe_virtual_memory_percent()

    timing = {
        'timing_wall_s':             round(wall_end - wall_start, 3),
        'timing_python_cpu_s':       round(py_cpu_end - py_cpu_start, 3),
        'timing_aspen_cpu_total_s':  delta_cpu(snap_aspen_start, snap_aspen_end),
        'timing_aspen_cpu_user_s':   round(snap_aspen_end['user'] - snap_aspen_start['user'], 3)
                                     if snap_aspen_start and snap_aspen_end else None,
        'timing_aspen_cpu_system_s': round(snap_aspen_end['system'] - snap_aspen_start['system'], 3)
                                     if snap_aspen_start and snap_aspen_end else None,
        'timing_aspen_ram_mb':       round(snap_aspen_end['rss_mb'], 1)
                                     if snap_aspen_end else None,
        'timing_excel_cpu_total_s':  delta_cpu(snap_excel_start, snap_excel_end),
        'timing_ram_pct_start':      ram_pct_start,
        'timing_ram_pct_end':        ram_pct_end,
    }

    outputs = {name: get_val(path) for name, path in OUTPUT_PATHS.items()}
    tac     = compute_TAC(outputs, sample)

    row = {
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

    for name in output_col_names:
        row[name] = outputs.get(name)

    row['tac_C_T_GBP']             = tac.get('C_T')
    row['tac_CAPEX_ISBL_GBP']      = tac.get('CAPEX_ISBL')
    row['tac_CAPEX_2026_GBP']      = tac.get('CAPEX_2026')
    row['tac_C_S_annual_GBP']      = tac.get('C_S_annual')
    row['tac_C_H_annual_GBP']      = tac.get('C_H_annual')
    row['tac_C_F_annual_GBP']      = tac.get('C_F_annual')
    row['tac_C_W_annual_GBP']      = tac.get('C_W_annual')
    row['tac_C_M_annual_GBP']      = tac.get('C_M_annual')
    row['tac_C_E_annual_GBP']      = tac.get('C_E_annual')
    row['tac_C_C_annual_GBP']      = tac.get('C_C_annual')
    row['tac_OPEX_annual_GBP']     = tac.get('OPEX_annual')
    row['tac_Annual_CAPEX_GBP']    = tac.get('Annual_CAPEX')
    row['tac_TAC_GBP']             = tac.get('TAC')
    row['tac_prod_TAC_GBP_per_kg'] = tac.get('prod_TAC')
    row['tac_fame_purity']         = tac.get('fame_purity')
    row['tac_fame_kgyr']           = tac.get('fame_kgyr')

    row.update(timing)
    row['lhs_index']     = lhs_idx
    row['run_attempt']   = rid
    row['run_status']    = sim_status
    row['sim_converged'] = sim_ok
    row['econ_complete'] = econ_ok

    with open(CSV_FILE, 'a', newline='') as f:
        csv.DictWriter(f, fieldnames=all_fieldnames).writerow(row)

    ws.append([row.get(col) for col in all_fieldnames])
    wb.save(EXCEL_FILE)

    success_count += 1
    print(
        f"  [{rid}] ✅ {success_count}/{TARGET_SAMPLES} | "
        f"Wall={timing['timing_wall_s']:.1f}s | "
        f"Aspen={timing['timing_aspen_cpu_total_s']}s | "
        f"TAC=£{tac.get('TAC') or 0:,.0f}/yr | "
        f"Purity={tac.get('fame_purity') or 0:.4f} | "
        f"Econ={'✅' if econ_ok else '❌ (CAPEX will be 0)'}"
    )

########################################################################
# FINAL SUMMARY
########################################################################

print(f"\n{'='*60}")
print("  LHS SAMPLING COMPLETE")
print(f"{'='*60}")
print(f"  LHS points generated:   {n_generate} (seed={LHS_SEED}, {LHS_OVERSAMPLE}× oversample)")
print(f"  LHS points attempted:   {attempt}")
print(f"  Successful samples:     {success_count}")
print(f"  Failed / skipped:       {error_count}")
print(f"  Success rate:           {success_count / max(attempt, 1) * 100:.1f}%")
print(f"  CSV:                    {CSV_FILE}")
print(f"  Excel:                  {EXCEL_FILE}")
if success_count < TARGET_SAMPLES:
    print(f"\n  ⚠️  Only {success_count}/{TARGET_SAMPLES} reached.")
    print("     Options: increase LHS_OVERSAMPLE, widen bounds, or increase timeouts.")
print(f"{'='*60}")