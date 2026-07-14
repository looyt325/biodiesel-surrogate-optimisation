from src.biodiesel_sampling.constants_aspen import OUTPUT_PATHS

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

COST_ELEC_GBP_PER_KWH = ELECTRICITY_GBP_PER_KWH
COST_ELEC_GBP_PER_J = COST_ELEC_GBP_PER_KWH / 3.6e6
COST_FURNACE_GBP_PER_J = NATURAL_GAS_GBP_PER_KWH / 3.6e6

LBS_TO_KG = 0.453592
L_TO_M3 = 0.001
M3HR_TO_LS = 1000 / 3600
GCC_TO_KGM3 = 1000
W_TO_MW = 1e-6
W_TO_KW = 1e-3
KJ_TO_J = 1000.0

EQ_PARAMS = {
    "pressure_vessel": {"a": 11600, "b": 34, "n": 0.85, "FM": 1.0},
    "sieve_tray": {"a": 130, "b": 440, "n": 1.8, "FM": 1.0},
    "reboiler_kettle": {"a": 29000, "b": 400, "n": 0.9, "FM": 1.0},
    "condenser_tube": {"a": 28000, "b": 54, "n": 1.2, "FM": 1.0},
    "reflux_drum": {"a": 5800, "b": 1600, "n": 0.7, "FM": 1.0},
    "filter": {"a": 128000, "b": 89000, "n": 0.5, "FM": 1.0},
    "reactor_jacketed": {"a": 61500, "b": 32500, "n": 0.8, "FM": 1.3},
    "heat_exchanger": {"a": 28000, "b": 54, "n": 1.2, "FM": 1.0},
    "pump_centrifugal": {"a": 8000, "b": 240, "n": 0.9, "FM": 1.0},
    "static_mixer": {"a": 570, "b": 1170, "n": 0.4, "FM": 1.0},
    "furnace": {"a": 80000, "b": 109000, "n": 0.8, "FM": 1.0},
}


def bare_cost_2010_usd(equip_type, size):
    if size is None or size <= 0:
        return 0.0
    p = EQ_PARAMS[equip_type]
    return p["FM"] * (p["a"] + p["b"] * (size ** p["n"]))


def Ce(equip_type, size):
    if size is None or size <= 0:
        return 0.0
    return bare_cost_2010_usd(equip_type, size) * CEPCI_RATIO * LOCATION_FACTOR_2026_UK * USD_TO_GBP


def mixer_ls_from_kgs(kgs, gcc):
    if not kgs or not gcc or gcc <= 0:
        return 0.0
    return (kgs / (gcc * GCC_TO_KGM3)) * 1000


def steam_unit_cost_gbp_per_kg():
    fuel_term = NATURAL_GAS_GBP_PER_KWH * ((LATENT_HEAT_STEAM_KJ_PER_KG / 3600.0) / BOILER_EFFICIENCY)
    power_credit = ELECTRICITY_GBP_PER_KWH * TURBINE_EFFICIENCY * (TURBINE_ENTHALPY_DROP_KJ_PER_KG / 3600.0)
    return fuel_term - power_credit


def steam_cost_gbp_per_s(q_reb_w):
    if q_reb_w is None or q_reb_w <= 0:
        return 0.0
    m_steam_kg_per_s = q_reb_w / (LATENT_HEAT_STEAM_KJ_PER_KG * KJ_TO_J)
    return m_steam_kg_per_s * steam_unit_cost_gbp_per_kg()


def cooling_water_unit_cost_gbp_per_m3():
    return CW_PUMPING_ENERGY_KWH_PER_M3 * ELECTRICITY_GBP_PER_KWH + CW_MAKEUP_WATER_GBP_PER_M3


def cooling_water_cost_gbp_per_s(q_cond_w):
    if q_cond_w is None or q_cond_w <= 0:
        return 0.0
    m3_per_s = q_cond_w / (CW_RHOCP_KJ_PER_M3K * KJ_TO_J * CW_DELTA_T_K)
    return m3_per_s * cooling_water_unit_cost_gbp_per_m3()


def econ_ready(outputs):
    sizing_keys = [
        "mass_glycrcol_lbs",
        "mass_estcol_lbs",
        "mass_meohcol_lbs",
        "diam_glycrcol_m",
        "diam_estcol_m",
        "diam_meohcol_m",
        "area_hx1",
        "area_hx2",
        "area_b2",
        "area_reb_glycrcol",
        "area_reb_estcol",
        "area_reb_meohcol",
    ]
    econ_keys = [
        "aspen_total_project_capital_cost",
        "aspen_total_operating_cost",
        "aspen_total_utilities_cost",
    ]
    return any(outputs.get(k) is not None for k in sizing_keys + econ_keys)


def compute_TAC(o, s):
    try:
        ntrays_glycrcol = max(int(s["glycrcol_stages"]) - 2, 0)
        ntrays_estcol = max(int(s["estcol_stages"]) - 2, 0)
        ntrays_meohcol = max(int(s["meohcol_stages"]) - 2, 0)

        mass_glycrcol_kg = (o.get("mass_glycrcol_lbs") or 0) * LBS_TO_KG
        mass_estcol_kg = (o.get("mass_estcol_lbs") or 0) * LBS_TO_KG
        mass_meohcol_kg = (o.get("mass_meohcol_lbs") or 0) * LBS_TO_KG
        mass_washcol_kg = (o.get("mass_washcol_lbs") or 0) * LBS_TO_KG
        if mass_washcol_kg <= 0:
            mass_washcol_kg = mass_estcol_kg * WASHCOL_FACTOR

        vol_rd_glycrcol_m3 = (o.get("vol_rd_glycrcol_L") or 0) * L_TO_M3
        vol_rd_estcol_m3 = (o.get("vol_rd_estcol_L") or 0) * L_TO_M3
        vol_rd_meohcol_m3 = (o.get("vol_rd_meohcol_L") or 0) * L_TO_M3
        vol_filter_m3 = (o.get("vol_filter_L") or 0) * L_TO_M3
        vol_neutr_m3 = (o.get("vol_neutr_L") or 0) * L_TO_M3
        vol_reactor_m3 = (o.get("vol_reactor_L") or 0) * L_TO_M3

        flow_pump1_ls = (o.get("flow_pump1_m3hr") or 0) * M3HR_TO_LS
        flow_pump2_ls = (o.get("flow_pump2_m3hr") or 0) * M3HR_TO_LS
        flow_pump3_ls = (o.get("flow_pump3_m3hr") or 0) * M3HR_TO_LS

        mix1_ls = mixer_ls_from_kgs(o.get("mix1_kgs"), o.get("rho_mix1_gcc"))
        mix3_ls = mixer_ls_from_kgs(o.get("mix3_kgs"), o.get("rho_mix3_gcc"))
        stream2_ls = mixer_ls_from_kgs(o.get("stream2_kgs"), o.get("rho_stream2_gcc"))

        furnace_mw = abs(o.get("reb_estcol_W") or 0) * W_TO_MW

        capex = {
            "PV_GLYCRCOL": Ce("pressure_vessel", mass_glycrcol_kg),
            "PV_ESTCOL": Ce("pressure_vessel", mass_estcol_kg),
            "PV_MEOHCOL": Ce("pressure_vessel", mass_meohcol_kg),
            "PV_WASHCOL": Ce("pressure_vessel", mass_washcol_kg),
            "TRAYS_GLYCRCOL": Ce("sieve_tray", o.get("diam_glycrcol_m") or 0) * ntrays_glycrcol,
            "TRAYS_ESTCOL": Ce("sieve_tray", o.get("diam_estcol_m") or 0) * ntrays_estcol,
            "TRAYS_MEOHCOL": Ce("sieve_tray", o.get("diam_meohcol_m") or 0) * ntrays_meohcol,
            "REB_GLYCRCOL": Ce("reboiler_kettle", o.get("area_reb_glycrcol") or 0),
            "REB_MEOHCOL": Ce("reboiler_kettle", o.get("area_reb_meohcol") or 0),
            "REB_ESTCOL": Ce("reboiler_kettle", o.get("area_reb_estcol") or 0),
            "FURNACE_ESTCOL": Ce("furnace", furnace_mw),
            "COND_GLYCRCOL": Ce("condenser_tube", o.get("area_cond_glycrcol") or 0),
            "COND_ESTCOL": Ce("condenser_tube", o.get("area_cond_estcol") or 0),
            "COND_MEOHCOL": Ce("condenser_tube", o.get("area_cond_meohcol") or 0),
            "HX1": Ce("heat_exchanger", o.get("area_hx1") or 0),
            "HX2": Ce("heat_exchanger", o.get("area_hx2") or 0),
            "B2": Ce("heat_exchanger", o.get("area_b2") or 0),
            "RD_GLYCRCOL": Ce("reflux_drum", vol_rd_glycrcol_m3),
            "RD_ESTCOL": Ce("reflux_drum", vol_rd_estcol_m3),
            "RD_MEOHCOL": Ce("reflux_drum", vol_rd_meohcol_m3),
            "FILTER": Ce("filter", vol_filter_m3),
            "REACTOR_MAIN": Ce("reactor_jacketed", vol_reactor_m3),
            "REACTOR_NEUTR": Ce("reactor_jacketed", vol_neutr_m3),
            "PUMP1": Ce("pump_centrifugal", flow_pump1_ls),
            "PUMP2": Ce("pump_centrifugal", flow_pump2_ls),
            "PUMP3": Ce("pump_centrifugal", flow_pump3_ls),
            "MIX1": Ce("static_mixer", mix1_ls),
            "MIX3": Ce("static_mixer", mix3_ls),
            "STREAM2_MIX": Ce("static_mixer", stream2_ls),
        }

        C_T = sum(capex.values())
        CAPEX_2026 = LANG_FACTOR * C_T

        qr_steam_w = abs(o.get("reb_glycrcol_W") or 0) + abs(o.get("reb_meohcol_W") or 0)
        qr_furnace_w = abs(o.get("reb_estcol_W") or 0)
        qc_total_w = (
            abs(o.get("cond_glycrcol_W") or 0)
            + abs(o.get("cond_estcol_W") or 0)
            + abs(o.get("cond_meohcol_W") or 0)
        )

        C_S = steam_cost_gbp_per_s(qr_steam_w)
        C_H = qr_furnace_w * COST_FURNACE_GBP_PER_J
        C_CW = cooling_water_cost_gbp_per_s(qc_total_w)

        C_F = (
            (o.get("meoh_feed_kgs") or 0) * PRICE_MEOH_GBP_PER_KG
            + (o.get("naoh_feed_kgs") or 0) * PRICE_NAOH_GBP_PER_KG
            + (o.get("oil_feed_kgs") or 0) * PRICE_OIL_GBP_PER_KG
            + (o.get("h3po4_feed_kgs") or 0) * PRICE_H3PO4_GBP_PER_KG
            + (o.get("water_feed_kgs") or 0) * PRICE_WATER_GBP_PER_KG
        )

        F_W = (o.get("meohwat_kgs") or 0) + (o.get("watmeoh_kgs") or 0) + (o.get("solids_kgs") or 0)
        C_W = F_W * WASTE_DISPOSAL_GBP_PER_KG

        C_M = MAINTENANCE_FACTOR * CAPEX_2026 / (OPEX_HOURS_PER_YR * 3600)

        W_pump_kw = (
            abs(o.get("pump1_W") or 0) + abs(o.get("pump2_W") or 0) + abs(o.get("pump3_W") or 0)
        ) * W_TO_KW
        C_E = W_pump_kw * (COST_ELEC_GBP_PER_KWH / 3600)

        OPEX_per_s = C_S + C_H + C_CW + C_F + C_W + C_M + C_E
        OPEX_annual = OPEX_per_s * OPEX_HOURS_PER_YR * 3600
        TAC = CAPEX_2026 * CRF + OPEX_annual

        fame_kgyr = (o.get("fame_total_kgs") or 0) * OPEX_HOURS_PER_YR * 3600
        prod_TAC = TAC / fame_kgyr if fame_kgyr > 0 else None

        fame_sum = sum(
            o.get(k) or 0
            for k in [
                "fame_methyl_o_kgs",
                "fame_methyl_p_kgs",
                "fame_methyl_m_kgs",
                "fame_methyl_s_kgs",
                "fame_methy_li_kgs",
            ]
        )
        fame_total = o.get("fame_total_kgs") or 0
        fame_purity = fame_sum / fame_total if fame_total > 0 else None

        return {
            "C_T": C_T,
            "CAPEX_2026": CAPEX_2026,
            "OPEX_annual": OPEX_annual,
            "TAC": TAC,
            "prod_TAC": prod_TAC,
            "fame_purity": fame_purity,
            "fame_kgyr": fame_kgyr,
            "steam_unit_cost_gbp_per_kg": steam_unit_cost_gbp_per_kg(),
            "cooling_water_unit_cost_gbp_per_m3": cooling_water_unit_cost_gbp_per_m3(),
            "opex_steam_gbps": C_S,
            "opex_furnace_gbps": C_H,
            "opex_cooling_water_gbps": C_CW,
            "opex_feed_gbps": C_F,
            "opex_waste_gbps": C_W,
            "opex_maint_gbps": C_M,
            "opex_elec_gbps": C_E,
        }

    except Exception:
        return {
            "C_T": None,
            "CAPEX_2026": None,
            "OPEX_annual": None,
            "TAC": None,
            "prod_TAC": None,
            "fame_purity": None,
            "fame_kgyr": None,
            "steam_unit_cost_gbp_per_kg": None,
            "cooling_water_unit_cost_gbp_per_m3": None,
            "opex_steam_gbps": None,
            "opex_furnace_gbps": None,
            "opex_cooling_water_gbps": None,
            "opex_feed_gbps": None,
            "opex_waste_gbps": None,
            "opex_maint_gbps": None,
            "opex_elec_gbps": None,
        }