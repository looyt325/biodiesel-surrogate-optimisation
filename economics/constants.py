"""
Economic assumptions, utility prices, equipment-cost correlations,
and unit conversions shared by all sampling methods.

Both Latin Hypercube Sampling and random sampling use exactly the same
economic evaluation basis.
"""


# ============================================================================
# CURRENCY AND COST-INDEX BASIS
# ============================================================================

USD_TO_GBP = 0.75
EUR_TO_GBP = 1 / 1.15

CEPCI_2010 = 532.9
CEPCI_2026 = 853.9

CEPCI_RATIO = CEPCI_2026 / CEPCI_2010


# ============================================================================
# CAPITAL-COST BASIS
# ============================================================================

WASHCOL_FACTOR = 1.1

LANG_FACTOR = 4.0

LOCATION_FACTOR_2026_UK = 1.25

INTEREST_RATE = 0.15

PLANT_LIFE_YR = 10

CRF = INTEREST_RATE / (
    1 - (1 + INTEREST_RATE) ** (-PLANT_LIFE_YR)
)


# ============================================================================
# OPERATING BASIS
# ============================================================================

OPEX_HOURS_PER_YR = 8000

MAINTENANCE_FACTOR = 0.03


# ============================================================================
# RAW-MATERIAL PRICES
# ============================================================================

PRICE_MEOH_GBP_PER_KG = (
    915 / 1000
    * USD_TO_GBP
)

PRICE_NAOH_GBP_PER_KG = (
    0.27
    * USD_TO_GBP
)

PRICE_OIL_GBP_PER_KG = (
    1187 / 1000
    * USD_TO_GBP
)

PRICE_H3PO4_GBP_PER_KG = (
    1.46
    * USD_TO_GBP
)

PRICE_WATER_GBP_PER_KG = 0.0


# ============================================================================
# UTILITY COST BASIS
# ============================================================================

NATURAL_GAS_GBP_PER_KWH = 0.042

ELECTRICITY_GBP_PER_KWH = 0.210

WASTE_DISPOSAL_GBP_PER_KG = 0.22


# Steam assumptions

LATENT_HEAT_STEAM_KJ_PER_KG = 2189.0

BOILER_EFFICIENCY = 0.80

TURBINE_EFFICIENCY = 0.85

TURBINE_ENTHALPY_DROP_KJ_PER_KG = 500.0


# Cooling-water assumptions

CW_RHOCP_KJ_PER_M3K = 4180.0

CW_DELTA_T_K = 10.0

CW_PUMPING_ENERGY_KWH_PER_M3 = 0.4

CW_MAKEUP_WATER_GBP_PER_M3 = 0.004


# Furnace assumptions

FURNACE_FUEL_GBP_PER_KWH = (
    NATURAL_GAS_GBP_PER_KWH
)


# Electricity and furnace cost conversions

COST_ELEC_GBP_PER_KWH = (
    ELECTRICITY_GBP_PER_KWH
)

COST_ELEC_GBP_PER_J = (
    COST_ELEC_GBP_PER_KWH
    / 3.6e6
)

COST_FURNACE_GBP_PER_J = (
    FURNACE_FUEL_GBP_PER_KWH
    / 3.6e6
)


# ============================================================================
# EQUIPMENT COST CORRELATIONS
# ============================================================================

EQ_PARAMS = {
    "pressure_vessel": {
        "a": 11600,
        "b": 34,
        "n": 0.85,
        "FM": 1.0,
    },

    "sieve_tray": {
        "a": 130,
        "b": 440,
        "n": 1.8,
        "FM": 1.0,
    },

    "reboiler_kettle": {
        "a": 29000,
        "b": 400,
        "n": 0.9,
        "FM": 1.0,
    },

    "condenser_tube": {
        "a": 28000,
        "b": 54,
        "n": 1.2,
        "FM": 1.0,
    },

    "reflux_drum": {
        "a": 5800,
        "b": 1600,
        "n": 0.7,
        "FM": 1.0,
    },

    "filter": {
        "a": 128000,
        "b": 89000,
        "n": 0.5,
        "FM": 1.0,
    },

    "reactor_jacketed": {
        "a": 61500,
        "b": 32500,
        "n": 0.8,
        "FM": 1.3,
    },

    "heat_exchanger": {
        "a": 28000,
        "b": 54,
        "n": 1.2,
        "FM": 1.0,
    },

    "pump_centrifugal": {
        "a": 8000,
        "b": 240,
        "n": 0.9,
        "FM": 1.0,
    },

    "static_mixer": {
        "a": 570,
        "b": 1170,
        "n": 0.4,
        "FM": 1.0,
    },

    "furnace": {
        "a": 80000,
        "b": 109000,
        "n": 0.8,
        "FM": 1.0,
    },
}


# ============================================================================
# UNIT CONVERSIONS
# ============================================================================

LBS_TO_KG = 0.453592

L_TO_M3 = 0.001

M3HR_TO_LS = 1000 / 3600

GCC_TO_KGM3 = 1000

W_TO_MW = 1e-6

W_TO_KW = 1e-3

KJ_TO_J = 1000.0