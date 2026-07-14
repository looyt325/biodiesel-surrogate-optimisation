import os
import time
import clr
import numpy as np

clr.AddReference(r'C:\Program Files\AspenTech\AprSystem V15.0\GUI\Xeq\AspenTech.AspenCxs.dll')
import AspenTech.AspenCxs as Cxs


########################################################################
# EASILY CHANGEABLE PARAMETERS
########################################################################

PRICE_MEOH          = 425 / 1000
PRICE_NAOH          = 510 / 1000
PRICE_OIL           = 1275 / 1000
PRICE_H3PO4         = 1275 / 1000
PRICE_WATER         = 0.0

COST_STEAM_PER_J    = 24e-9
COST_FURNACE_PER_J  = 24e-9
COST_ELEC_PER_KWH   = 0.29
COST_WASTE_PER_KG   = 0.22

LANG_FACTOR         = 4.0
CEPCI_2010          = 532.9
CEPCI_2026          = 853.9
CEPCI_RATIO         = CEPCI_2026 / CEPCI_2010
USD_TO_EUR          = 0.9

INTEREST_RATE       = 0.15
PLANT_LIFE_YR       = 10
OPEX_HOURS_PER_YR   = 8000
MAINTENANCE_FACTOR  = 0.10

CRF = INTEREST_RATE / (1 - (1 + INTEREST_RATE) ** (-PLANT_LIFE_YR))


########################################################################
# BASELINE VALUES — define all manipulated inputs here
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
    'estcol_bottom':       0.0277777777,
    'estcol_feed_stage':   4,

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
# ASPEN INPUT PATHS — all variables that must be reset before start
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
# EQUIPMENT COST CORRELATIONS  Ce = material_factor * (a + b*S^n)
# All base costs in USD at Jan 2010 CEPCI = 532.9
########################################################################

EQ_PARAMS = {
    'pressure_vessel':  {'a': 11600,  'b': 34,      'n': 0.85, 'mf': 1.0},
    'sieve_tray':       {'a': 130,    'b': 440,     'n': 1.8,  'mf': 1.0},
    'reboiler_kettle':  {'a': 29000,  'b': 400,     'n': 0.9,  'mf': 1.0},
    'condenser_tube':   {'a': 28000,  'b': 54,      'n': 1.2,  'mf': 1.0},
    'reflux_drum':      {'a': 5800,   'b': 1600,    'n': 0.7,  'mf': 1.0},
    'filter':           {'a': 128000, 'b': 89000,   'n': 0.5,  'mf': 1.0},
    'reactor_jacketed': {'a': 61500,  'b': 32500,   'n': 0.8,  'mf': 1.3},
    'heat_exchanger':   {'a': 28000,  'b': 54,      'n': 1.2,  'mf': 1.0},
    'pump_centrifugal': {'a': 8000,   'b': 240,     'n': 0.9,  'mf': 1.0},
    'static_mixer':     {'a': 570,    'b': 1170,    'n': 0.4,  'mf': 1.0},
    'furnace':          {'a': 80000,  'b': 109000,  'n': 0.8,  'mf': 1.0},
}


def Ce(equip_type, S):
    p = EQ_PARAMS[equip_type]
    if S is None or S <= 0:
        print(f"  ⚠️  Ce({equip_type}): S={S} invalid — returning 0")
        return 0.0
    Ce_usd_2010 = p['mf'] * (p['a'] + p['b'] * (S ** p['n']))
    return Ce_usd_2010 * USD_TO_EUR * CEPCI_RATIO


########################################################################
# UNIT CONVERSIONS
########################################################################

LBS_TO_KG   = 0.453592
L_TO_M3     = 0.001
M3HR_TO_LS  = 1000 / 3600
KGHR_TO_KGS = 1 / 3600
GCC_TO_KGM3 = 1000
W_TO_KW     = 1e-3
W_TO_MW     = 1e-6


########################################################################
# ASPEN CONNECTION
########################################################################

APCase = Cxs.CxsCase()
APCase.CaseFilePath = os.path.abspath('Biodiesel Production from Vegetable Oil.bkp')
APCase.AttachToRunningCase()
APCase.Visible = False
APCase.SuppressDialogs = True
APCase.DisplayAlerts = False
APCase.Solver.SuppressDialogs = True
APCase.Solver.Initialize()


########################################################################
# ASPEN HELPERS
########################################################################

def wait_aplus_status(aplus_case, timeout=120):
    elapsed = 0.0
    poll = 0.5
    terminal = [
        "Results Available",
        "Results Available With Errors",
        "Errors",
        "Costing: Evaluated"
    ]
    while elapsed < timeout:
        status = str(aplus_case.Status)
        if any(t in status for t in terminal):
            return status
        time.sleep(poll)
        elapsed += poll
    return f"TIMEOUT after {timeout}s"


def set_val(path, value):
    try:
        APCase.BatchSet(path, Cxs.CxsStandardAttributes.Value, float(value))
    except Exception as e:
        print(f"  ⚠️ Set error {path}: {e}")


def get(path, label=""):
    try:
        val = APCase.BatchGet(path, Cxs.CxsStandardAttributes.Value)
        if val is None:
            print(f"  ⚠️ None: {label or path}")
            return 0.0
        return float(val)
    except Exception as e:
        print(f"  ⚠️ Error {label or path}: {e}")
        return 0.0


def clamp_feed_stage(feed_stage, nstage):
    lo = 1
    hi = int(nstage) + 1
    return max(lo, min(int(feed_stage), hi))


def sanitize_baseline():
    b = dict(BASELINE)
    b['meohcol_feed_stage'] = clamp_feed_stage(b['meohcol_feed_stage'], b['meohcol_stages'])
    b['estcol_feed_stage'] = clamp_feed_stage(b['estcol_feed_stage'], b['estcol_stages'])
    b['glycrcol_feed_stage'] = clamp_feed_stage(b['glycrcol_feed_stage'], b['glycrcol_stages'])
    b['hx1_temp'] = b['reactor_temp']
    return b


def reset_to_baseline():
    print("Resetting all manipulated variables to baseline...")

    b = sanitize_baseline()

    set_val(INPUT_PATHS['reactor_temp'],         b['reactor_temp'])
    set_val(INPUT_PATHS['reactor_restime'],      b['reactor_restime'])

    set_val(INPUT_PATHS['meohcol_stages'],       b['meohcol_stages'])
    set_val(INPUT_PATHS['meohcol_stages_lnk'],   b['meohcol_stages'])
    set_val(INPUT_PATHS['meohcol_rr'],           b['meohcol_rr'])
    set_val(INPUT_PATHS['meohcol_dist'],         b['meohcol_dist'])
    set_val(INPUT_PATHS['meohcol_feed_stage'],   b['meohcol_feed_stage'])

    set_val(INPUT_PATHS['washcol_stages'],       b['washcol_stages'])

    set_val(INPUT_PATHS['estcol_stages'],        b['estcol_stages'])
    set_val(INPUT_PATHS['estcol_rr'],            b['estcol_rr'])
    set_val(INPUT_PATHS['estcol_bottom'],        b['estcol_bottom'])
    set_val(INPUT_PATHS['estcol_feed_stage'],    b['estcol_feed_stage'])

    set_val(INPUT_PATHS['neutr_temp'],           b['neutr_temp'])

    set_val(INPUT_PATHS['glycrcol_stages'],      b['glycrcol_stages'])
    set_val(INPUT_PATHS['glycrcol_stages_lnk'],  b['glycrcol_stages'])
    set_val(INPUT_PATHS['glycrcol_rr'],          b['glycrcol_rr'])
    set_val(INPUT_PATHS['glycrcol_bottom'],      b['glycrcol_bottom'])
    set_val(INPUT_PATHS['glycrcol_feed_stage'],  b['glycrcol_feed_stage'])

    set_val(INPUT_PATHS['hx1_temp'],             b['hx1_temp'])
    set_val(INPUT_PATHS['b2_temp'],              b['b2_temp'])
    set_val(INPUT_PATHS['hx2_temp'],             b['hx2_temp'])

    APCase.Solver.Run()
    status = wait_aplus_status(APCase, timeout=180)
    print(f"Baseline reset status: {status}\n")
    return status


########################################################################
# FORCE BASELINE BEFORE STARTING
########################################################################

print("Resetting model to baseline before starting TAC calculation...")
baseline_status = reset_to_baseline()

print("Running baseline simulation...")
status = str(APCase.Status)
print(f"Status: {status}\n")


########################################################################
# PULL ALL DATA FROM ASPEN
########################################################################

print("=" * 60)
print("  PULLING DATA FROM ASPEN")
print("=" * 60)

# ---- Duties (W) ----
reb_glycrcol_W = get("Top.appModel.Blocks.GLYCRCOL.Output.REB_DUTY", "REB_GLYCRCOL")
reb_meohcol_W = get("Top.appModel.Blocks.MEOHCOL.Output.REB_DUTY", "REB_MEOHCOL")
reb_estcol_W = get("Top.appModel.Blocks.ESTCOL.Output.REB_DUTY", "REB_ESTCOL (furnace)")

# ---- Pump electricity (W) ----
pump1_W = get("Top.appModel.Blocks.PUMP1.Output.ELEC_POWER", "PUMP1_ELEC")
pump2_W = get("Top.appModel.Blocks.PUMP2.Output.ELEC_POWER", "PUMP2_ELEC")
pump3_W = get("Top.appModel.Blocks.PUMP3.Output.ELEC_POWER", "PUMP3_ELEC")

# ---- Feed streams (kg/hr) ----
meoh_kghr = get("Top.appModel.Streams.MEOH.SharedData.Substreams.MIXED.ResolvedMassFlow", "MEOH feed")
naoh_kghr = get("Top.appModel.Streams.NAOH.SharedData.Substreams.MIXED.ResolvedMassFlow", "NAOH feed")
oil_kghr = get("Top.appModel.Streams.OIL.SharedData.Substreams.MIXED.ResolvedMassFlow", "OIL feed")
h3po4_kghr = get("Top.appModel.Streams.H3PO4.SharedData.Substreams.MIXED.ResolvedMassFlow", "H3PO4 feed")
water_kghr = get("Top.appModel.Streams.WATER.SharedData.Substreams.MIXED.ResolvedMassFlow", "WATER feed")

# ---- Waste streams (kg/hr) ----
meohwat_kghr = get("Top.appModel.Streams.MEOHWAT.SharedData.Substreams.MIXED.ResolvedMassFlow", "MEOHWAT waste")
watmeoh_kghr = get("Top.appModel.Streams.WATMEOH.SharedData.Substreams.MIXED.ResolvedMassFlow", "WATMEOH waste")
solids_kghr = get("Top.appModel.Streams.SOLIDS.SharedData.Substreams.MIXED.ResolvedMassFlow", "SOLIDS waste")

# ---- Product stream (kg/hr) ----
fame_kghr = get("Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.ResolvedMassFlow", "FAME product")

# ---- WASHCOL throughput streams for shell mass scaling (kg/hr) ----
flow_est4 = get("Top.appModel.Streams.EST4.SharedData.Substreams.MIXED.ResolvedMassFlow", "EST4 (washcol in)")
flow_aqu1 = get("Top.appModel.Streams.AQU1.SharedData.Substreams.MIXED.ResolvedMassFlow", "AQU1 (washcol in)")

# ---- ESTCOL throughput streams for WASHCOL scaling denominator (kg/hr) ----
flow_meohwat = get("Top.appModel.Streams.MEOHWAT.SharedData.Substreams.MIXED.ResolvedMassFlow", "MEOHWAT (estcol out)")
flow_fame = get("Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.ResolvedMassFlow", "FAME (estcol out)")
flow_oilrec = get("Top.appModel.Streams.OILREC.SharedData.Substreams.MIXED.ResolvedMassFlow", "OILREC (estcol out)")

# ---- Pressure vessel shell masses: DISTILLATION + WASHCOL only (LBS → kg) ----
mass_glycrcol_kg = get("Top.appModel.AllRecords.2f0f7789-4bf7-41e6-b761-05f83d1fcfc6.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186", "GLYCRCOL shell") * LBS_TO_KG
mass_estcol_kg = get("Top.appModel.AllRecords.9bd28c00-64d5-416d-b06c-2780ed255a2b.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186", "ESTCOL shell") * LBS_TO_KG
mass_meohcol_kg = get("Top.appModel.AllRecords.a61b2ccc-54d5-41cd-a0be-038b39c84f4b.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186", "MEOHCOL shell") * LBS_TO_KG
mass_washcol_raw = get("Top.appModel.AllRecords.fa6f966c-d236-4c62-8b28-63d43e0788e9.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186", "WASHCOL shell") * LBS_TO_KG

# ---- Column tray diameters (m) — for sieve_tray correlation ----
diam_glycrcol = get("Top.appModel.AllRecords.2f0f7789-4bf7-41e6-b761-05f83d1fcfc6.01DDAC58-D612-4EF9-9473-BF506DBAF050", "GLYCRCOL diam")
diam_estcol = get("Top.appModel.AllRecords.9bd28c00-64d5-416d-b06c-2780ed255a2b.01DDAC58-D612-4EF9-9473-BF506DBAF050", "ESTCOL diam")
diam_meohcol = get("Top.appModel.AllRecords.a61b2ccc-54d5-41cd-a0be-038b39c84f4b.01DDAC58-D612-4EF9-9473-BF506DBAF050", "MEOHCOL diam")

# ---- Reboiler HEX areas (m²) — for reboiler_kettle correlation ----
area_reb_glycrcol = get("Top.appModel.AllRecords.70047713-32a0-4685-8a82-80b2f5c25422.73F2EA7F-8B71-4DAC-9802-D948DDB9A459", "REB_GLYCRCOL area")
area_reb_estcol = get("Top.appModel.AllRecords.0100521d-5175-4001-8cc8-3719636989be.73F2EA7F-8B71-4DAC-9802-D948DDB9A459", "REB_ESTCOL area")
area_reb_meohcol = get("Top.appModel.AllRecords.8f62116d-11b6-455c-aa08-1d136d3ac029.73F2EA7F-8B71-4DAC-9802-D948DDB9A459", "REB_MEOHCOL area")

# ---- Condenser HEX areas (m²) — for condenser_tube correlation ----
area_cond_glycrcol = get("Top.appModel.AllRecords.55951622-c754-4874-a5a6-5a0b565e8588.FC6ACD47-6C84-423E-A5F5-CA0901B6404F", "COND_GLYCRCOL area")
area_cond_estcol = get("Top.appModel.AllRecords.5d8ff252-b3a8-482c-abef-65c5e79ea151.FC6ACD47-6C84-423E-A5F5-CA0901B6404F", "COND_ESTCOL area")
area_cond_meohcol = get("Top.appModel.AllRecords.ca41b0d0-21be-4ad3-a758-a633c77069aa.FC6ACD47-6C84-423E-A5F5-CA0901B6404F", "COND_MEOHCOL area")

# ---- Standalone heat exchanger areas (m²) — for heat_exchanger correlation ----
area_hx1 = get("Top.appModel.AllRecords.b4978273-9f7f-41ca-8e61-dbaad2b6080a.FC6ACD47-6C84-423E-A5F5-CA0901B6404F", "HX1 area")
area_b2 = get("Top.appModel.AllRecords.9eaa5bda-e2ee-4a75-a67b-e59617301096.FC6ACD47-6C84-423E-A5F5-CA0901B6404F", "B2 area")
area_hx2 = get("Top.appModel.AllRecords.8e568113-1cfb-49fc-9449-bebe476f226b.FC6ACD47-6C84-423E-A5F5-CA0901B6404F", "HX2 area")

# ---- Reflux drum volumes (L → m³) — for reflux_drum correlation ----
vol_rd_glycrcol_m3 = get("Top.appModel.AllRecords.e5807e41-5204-4df5-9c13-4b0b8e5d996b.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB", "RD_GLYCRCOL vol") * L_TO_M3
vol_rd_estcol_m3 = get("Top.appModel.AllRecords.7571e636-c82e-430b-971d-4ab2fd01b3dc.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB", "RD_ESTCOL vol") * L_TO_M3
vol_rd_meohcol_m3 = get("Top.appModel.AllRecords.8905c330-d312-44eb-bac5-bd70b4dd70ec.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB", "RD_MEOHCOL vol") * L_TO_M3

# ---- Filter capacity (L → m³) — for filter correlation ----
vol_filter_m3 = get("Top.appModel.AllRecords.69619360-282a-4950-aba3-370479f374f5.BD21FBC1-673A-441F-B621-B520510AF2E5", "FILTER vol") * L_TO_M3

# ---- Reactor volumes (L → m³) — for reactor_jacketed correlation ----
vol_neutr_m3 = get("Top.appModel.AllRecords.a9f8de88-b17c-4e61-87d9-c18ae05e6859.6BD8042D-8792-415A-9B24-FD19A2CA95AF", "NEUTR vol") * L_TO_M3
vol_reactor_m3 = get("Top.appModel.AllRecords.5921d1d0-092b-425b-9eab-94ee736a5c89.6BD8042D-8792-415A-9B24-FD19A2CA95AF", "REACTOR vol") * L_TO_M3

# ---- Pump volumetric flows (m³/hr → L/s) — for pump_centrifugal correlation ----
flow_pump1_ls = get("Top.appModel.AllRecords.56f55749-4eb0-4c95-be61-91dbe4e3b94a.E7CBAB2B-7590-4E87-AD98-87BFA176C80D", "PUMP1 flow") * M3HR_TO_LS
flow_pump2_ls = get("Top.appModel.AllRecords.05386ed2-60d5-4f63-989a-2e50fff24376.E7CBAB2B-7590-4E87-AD98-87BFA176C80D", "PUMP2 flow") * M3HR_TO_LS
flow_pump3_ls = get("Top.appModel.AllRecords.fe59fec9-c8d4-426c-a957-c4b58d73d629.E7CBAB2B-7590-4E87-AD98-87BFA176C80D", "PUMP3 flow") * M3HR_TO_LS

# ---- Mixer volumetric flows (kg/hr + g/cc → L/s) — for static_mixer correlation ----
mix1_kghr = get("Top.appModel.Streams.MIX1.SharedData.Substreams.MIXED.ResolvedMassFlow", "MIX1 flow")
mix3_kghr = get("Top.appModel.Streams.MIX3.SharedData.Substreams.MIXED.ResolvedMassFlow", "MIX3 flow")
stream2_kghr = get("Top.appModel.Streams.2.SharedData.Substreams.MIXED.ResolvedMassFlow", "STREAM2 flow")
rho_mix1_gcc = get("Top.appModel.Streams.MIX1.SharedData.Substreams.MIXED.ResolvedMassDensity", "MIX1 density")
rho_mix3_gcc = get("Top.appModel.Streams.MIX3.SharedData.Substreams.MIXED.ResolvedMassDensity", "MIX3 density")
rho_stream2_gcc = get("Top.appModel.Streams.2.SharedData.Substreams.MIXED.ResolvedMassDensity", "STREAM2 density")

# ---- Number of stages — for tray count calculation ----
nstages_glycrcol = int(get("Top.appModel.Blocks.GLYCRCOL.Input.NSTAGE", "GLYCRCOL stages"))
nstages_estcol = int(get("Top.appModel.Blocks.ESTCOL.Input.NSTAGE", "ESTCOL stages"))
nstages_meohcol = int(get("Top.appModel.Blocks.MEOHCOL.Input.NSTAGE", "MEOHCOL stages"))


########################################################################
# DERIVED QUANTITIES
########################################################################

ntrays_glycrcol = max(nstages_glycrcol - 2, 0)
ntrays_estcol = max(nstages_estcol - 2, 0)
ntrays_meohcol = max(nstages_meohcol - 2, 0)

tot_flow_washcol = flow_est4 + flow_aqu1
tot_flow_estcol = flow_meohwat + flow_fame + flow_oilrec

if mass_washcol_raw > 0:
    mass_washcol_kg = mass_washcol_raw
    washcol_method = "direct from Aspen"
elif tot_flow_estcol > 0:
    washcol_scale = tot_flow_washcol / tot_flow_estcol
    mass_washcol_kg = mass_estcol_kg * washcol_scale
    washcol_method = f"scaled from ESTCOL (ratio={washcol_scale:.4f})"
else:
    mass_washcol_kg = mass_estcol_kg
    washcol_method = "fallback = ESTCOL mass"


def mixer_Ls(kghr, gcc):
    if gcc <= 0 or kghr <= 0:
        return 0.0
    return (kghr * KGHR_TO_KGS / (gcc * GCC_TO_KGM3)) * 1000


mix1_ls = mixer_Ls(mix1_kghr, rho_mix1_gcc)
mix3_ls = mixer_Ls(mix3_kghr, rho_mix3_gcc)
stream2_ls = mixer_Ls(stream2_kghr, rho_stream2_gcc)

furnace_duty_MW = abs(reb_estcol_W) * W_TO_MW

print(f"\n  Derived quantities:")
print(f"  WASHCOL shell mass: {mass_washcol_kg:.1f} kg ({washcol_method})")
print(f"  Ntrays: GLYCRCOL={ntrays_glycrcol}, ESTCOL={ntrays_estcol}, MEOHCOL={ntrays_meohcol}")
print(f"  Furnace duty: {furnace_duty_MW:.4f} MW")
print(f"  MIX1={mix1_ls:.4f} L/s | MIX3={mix3_ls:.4f} L/s | STREAM2={stream2_ls:.4f} L/s")
print(f"  PUMP1={flow_pump1_ls:.4f} L/s | PUMP2={flow_pump2_ls:.4f} L/s | PUMP3={flow_pump3_ls:.4f} L/s")


########################################################################
# CAPEX BREAKDOWN
########################################################################

print("\n" + "=" * 60)
print("  CAPEX BREAKDOWN (EUR 2026)")
print("=" * 60)
print(f"  {'Equipment':<25}  {'S (sizing param)':>18}  {'Ce (EUR 2026)':>14}")
print(f"  {'─' * 60}")

capex = {}

capex['PV_GLYCRCOL'] = Ce('pressure_vessel', mass_glycrcol_kg)
capex['PV_ESTCOL'] = Ce('pressure_vessel', mass_estcol_kg)
capex['PV_MEOHCOL'] = Ce('pressure_vessel', mass_meohcol_kg)
capex['PV_WASHCOL'] = Ce('pressure_vessel', mass_washcol_kg)

capex['TRAYS_GLYCRCOL'] = Ce('sieve_tray', diam_glycrcol) * ntrays_glycrcol
capex['TRAYS_ESTCOL'] = Ce('sieve_tray', diam_estcol) * ntrays_estcol
capex['TRAYS_MEOHCOL'] = Ce('sieve_tray', diam_meohcol) * ntrays_meohcol

capex['REB_GLYCRCOL'] = Ce('reboiler_kettle', area_reb_glycrcol)
capex['REB_MEOHCOL'] = Ce('reboiler_kettle', area_reb_meohcol)
capex['REB_ESTCOL'] = Ce('reboiler_kettle', area_reb_estcol)
capex['FURNACE_ESTCOL'] = Ce('furnace', furnace_duty_MW)

capex['COND_GLYCRCOL'] = Ce('condenser_tube', area_cond_glycrcol)
capex['COND_ESTCOL'] = Ce('condenser_tube', area_cond_estcol)
capex['COND_MEOHCOL'] = Ce('condenser_tube', area_cond_meohcol)

capex['RD_GLYCRCOL'] = Ce('reflux_drum', vol_rd_glycrcol_m3)
capex['RD_ESTCOL'] = Ce('reflux_drum', vol_rd_estcol_m3)
capex['RD_MEOHCOL'] = Ce('reflux_drum', vol_rd_meohcol_m3)

capex['HX1'] = Ce('heat_exchanger', area_hx1)
capex['HX2'] = Ce('heat_exchanger', area_hx2)
capex['B2'] = Ce('heat_exchanger', area_b2)

capex['FILTER'] = Ce('filter', vol_filter_m3)

capex['REACTOR_MAIN'] = Ce('reactor_jacketed', vol_reactor_m3)
capex['REACTOR_NEUTR'] = Ce('reactor_jacketed', vol_neutr_m3)

capex['PUMP1'] = Ce('pump_centrifugal', flow_pump1_ls)
capex['PUMP2'] = Ce('pump_centrifugal', flow_pump2_ls)
capex['PUMP3'] = Ce('pump_centrifugal', flow_pump3_ls)

capex['MIX1'] = Ce('static_mixer', mix1_ls)
capex['MIX3'] = Ce('static_mixer', mix3_ls)
capex['STREAM2_MIX'] = Ce('static_mixer', stream2_ls)

sizing_params = {
    'PV_GLYCRCOL': f"{mass_glycrcol_kg:.0f} kg shell",
    'PV_ESTCOL': f"{mass_estcol_kg:.0f} kg shell",
    'PV_MEOHCOL': f"{mass_meohcol_kg:.0f} kg shell",
    'PV_WASHCOL': f"{mass_washcol_kg:.0f} kg shell",
    'TRAYS_GLYCRCOL': f"{diam_glycrcol:.3f} m × {ntrays_glycrcol} trays",
    'TRAYS_ESTCOL': f"{diam_estcol:.3f} m × {ntrays_estcol} trays",
    'TRAYS_MEOHCOL': f"{diam_meohcol:.3f} m × {ntrays_meohcol} trays",
    'REB_GLYCRCOL': f"{area_reb_glycrcol:.3f} m²",
    'REB_MEOHCOL': f"{area_reb_meohcol:.3f} m²",
    'REB_ESTCOL': f"{area_reb_estcol:.3f} m²",
    'FURNACE_ESTCOL': f"{furnace_duty_MW:.4f} MW",
    'COND_GLYCRCOL': f"{area_cond_glycrcol:.3f} m²",
    'COND_ESTCOL': f"{area_cond_estcol:.3f} m²",
    'COND_MEOHCOL': f"{area_cond_meohcol:.3f} m²",
    'RD_GLYCRCOL': f"{vol_rd_glycrcol_m3:.4f} m³",
    'RD_ESTCOL': f"{vol_rd_estcol_m3:.4f} m³",
    'RD_MEOHCOL': f"{vol_rd_meohcol_m3:.4f} m³",
    'HX1': f"{area_hx1:.3f} m²",
    'HX2': f"{area_hx2:.3f} m²",
    'B2': f"{area_b2:.3f} m²",
    'FILTER': f"{vol_filter_m3:.4f} m³",
    'REACTOR_MAIN': f"{vol_reactor_m3:.4f} m³",
    'REACTOR_NEUTR': f"{vol_neutr_m3:.4f} m³",
    'PUMP1': f"{flow_pump1_ls:.4f} L/s",
    'PUMP2': f"{flow_pump2_ls:.4f} L/s",
    'PUMP3': f"{flow_pump3_ls:.4f} L/s",
    'MIX1': f"{mix1_ls:.4f} L/s",
    'MIX3': f"{mix3_ls:.4f} L/s",
    'STREAM2_MIX': f"{stream2_ls:.4f} L/s",
}

for name, val in capex.items():
    s_str = sizing_params.get(name, "")
    print(f"  {name:<25}  {s_str:>18}  €{val:>12,.0f}")

C_T = sum(capex.values())
CAPEX_2026 = LANG_FACTOR * C_T

print(f"  {'─' * 60}")
print(f"  {'C_T (bare equipment):':<25}  {'':>18}  €{C_T:>12,.0f}")
print(f"  {'Lang factor × C_T:':<25}  {'× ' + str(LANG_FACTOR):>18}  €{CAPEX_2026:>12,.0f}")


########################################################################
# OPEX BREAKDOWN
########################################################################

print("\n" + "=" * 60)
print("  OPEX BREAKDOWN")
print("=" * 60)

Qr_steam_W = abs(reb_glycrcol_W) + abs(reb_meohcol_W)
C_S = Qr_steam_W * COST_STEAM_PER_J

C_FURNACE = abs(reb_estcol_W) * COST_FURNACE_PER_J

C_F = (meoh_kghr * KGHR_TO_KGS * PRICE_MEOH +
       naoh_kghr * KGHR_TO_KGS * PRICE_NAOH +
       oil_kghr * KGHR_TO_KGS * PRICE_OIL +
       h3po4_kghr * KGHR_TO_KGS * PRICE_H3PO4 +
       water_kghr * KGHR_TO_KGS * PRICE_WATER)

F_W = (meohwat_kghr + watmeoh_kghr + solids_kghr) * KGHR_TO_KGS
C_W = F_W * COST_WASTE_PER_KG

C_M = MAINTENANCE_FACTOR * CAPEX_2026 / (OPEX_HOURS_PER_YR * 3600)

W_pump_kW = (abs(pump1_W) + abs(pump2_W) + abs(pump3_W)) * W_TO_KW
C_E = W_pump_kW * (COST_ELEC_PER_KWH / 3600)

OPEX_per_s = C_S + C_FURNACE + C_F + C_W + C_M + C_E
OPEX_annual = OPEX_per_s * OPEX_HOURS_PER_YR * 3600

print(f"  {'Component':<35} {'€/s':>12}  {'€/yr':>14}")
print(f"  {'─' * 63}")
print(f"  {'C_S  Steam (GLYCRCOL+MEOHCOL reb)':<35} {C_S:>12.6f}  {C_S * OPEX_HOURS_PER_YR * 3600:>14,.0f}")
print(f"  {'C_FURNACE  ESTCOL reboiler fuel':<35} {C_FURNACE:>12.6f}  {C_FURNACE * OPEX_HOURS_PER_YR * 3600:>14,.0f}")
print(f"  {'C_F  Feedstock':<35} {C_F:>12.6f}  {C_F * OPEX_HOURS_PER_YR * 3600:>14,.0f}")
print(f"       MeOH   {meoh_kghr:.2f} kg/hr × €{PRICE_MEOH:.3f}/kg")
print(f"       NaOH   {naoh_kghr:.2f} kg/hr × €{PRICE_NAOH:.3f}/kg")
print(f"       Oil    {oil_kghr:.2f} kg/hr × €{PRICE_OIL:.3f}/kg")
print(f"       H3PO4  {h3po4_kghr:.2f} kg/hr × €{PRICE_H3PO4:.3f}/kg")
print(f"  {'C_W  Waste treatment':<35} {C_W:>12.6f}  {C_W * OPEX_HOURS_PER_YR * 3600:>14,.0f}")
print(f"       MEOHWAT+WATMEOH+SOLIDS = {(meohwat_kghr + watmeoh_kghr + solids_kghr):.2f} kg/hr")
print(f"  {'C_M  Maintenance (10% CAPEX/yr)':<35} {C_M:>12.6f}  {C_M * OPEX_HOURS_PER_YR * 3600:>14,.0f}")
print(f"  {'C_E  Electricity (3 pumps)':<35} {C_E:>12.6f}  {C_E * OPEX_HOURS_PER_YR * 3600:>14,.0f}")
print(f"       Pump power: {W_pump_kW:.3f} kW × €{COST_ELEC_PER_KWH}/kWh")
print(f"  {'─' * 63}")
print(f"  {'OPEX TOTAL':<35} {OPEX_per_s:>12.6f}  {OPEX_annual:>14,.0f}")


########################################################################
# TAC
########################################################################

print("\n" + "=" * 60)
print("  TOTAL ANNUALISED COST (TAC)")
print("=" * 60)

Annual_CAPEX = CAPEX_2026 * CRF
TAC = Annual_CAPEX + OPEX_annual
fame_kgyr = fame_kghr * OPEX_HOURS_PER_YR
prod_TAC = TAC / fame_kgyr if fame_kgyr > 0 else None

print(f"  CRF ({INTEREST_RATE*100:.0f}%, {PLANT_LIFE_YR} yr):            {CRF:.4f} yr⁻¹")
print(f"  CAPEX_2026:                           €{CAPEX_2026:>15,.0f}")
print(f"  Annual CAPEX (CAPEX × CRF):           €{Annual_CAPEX:>15,.0f}/yr")
print(f"  Annual OPEX:                          €{OPEX_annual:>15,.0f}/yr")
print(f"  {'─' * 50}")
print(f"  TAC:                                  €{TAC:>15,.0f}/yr")
print(f"  FAME production:                      {fame_kgyr:>15,.0f} kg/yr")
if prod_TAC is not None:
    print(f"  Production-based TAC:                 €{prod_TAC:>15,.4f}/kg FAME")

print("\n" + "=" * 60)
print("  FINAL SUMMARY")
print("=" * 60)
summary = [
    ("Aspen status", f"{status}"),
    ("Baseline reset status", f"{baseline_status}"),
    ("CEPCI ratio (2026/2010)", f"{CEPCI_RATIO:.4f}"),
    ("USD to EUR", f"{USD_TO_EUR}"),
    ("CRF", f"{CRF:.4f} yr⁻¹"),
    ("C_T bare equipment", f"€{C_T:,.0f}"),
    ("CAPEX_2026 (Lang × C_T)", f"€{CAPEX_2026:,.0f}"),
    ("Annual CAPEX (×CRF)", f"€{Annual_CAPEX:,.0f}/yr"),
    ("Steam OPEX", f"€{C_S * OPEX_HOURS_PER_YR * 3600:,.0f}/yr"),
    ("Furnace OPEX", f"€{C_FURNACE * OPEX_HOURS_PER_YR * 3600:,.0f}/yr"),
    ("Feedstock OPEX", f"€{C_F * OPEX_HOURS_PER_YR * 3600:,.0f}/yr"),
    ("Waste Treatment OPEX", f"€{C_W * OPEX_HOURS_PER_YR * 3600:,.0f}/yr"),
    ("Maintenance OPEX", f"€{C_M * OPEX_HOURS_PER_YR * 3600:,.0f}/yr"),
    ("Electricity OPEX", f"€{C_E * OPEX_HOURS_PER_YR * 3600:,.0f}/yr"),
    ("Annual OPEX total", f"€{OPEX_annual:,.0f}/yr"),
    ("TAC", f"€{TAC:,.0f}/yr"),
    ("FAME production", f"{fame_kgyr:,.0f} kg/yr"),
    ("Production-based TAC", f"€{prod_TAC:.4f}/kg FAME" if prod_TAC is not None else "N/A"),
]
for label, val in summary:
    print(f"  {label:<35} {val:>20}")