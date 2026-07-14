"""
Shared total annualised cost calculation.

This module contains the capital-cost, utility-cost, operating-cost,
product-cost and purity calculations used by both Latin Hypercube
Sampling and ordinary random sampling.

The calculation is independent of the sampling method.
"""

from economics.constants import (
    USD_TO_GBP,
    CEPCI_RATIO,
    WASHCOL_FACTOR,
    LANG_FACTOR,
    LOCATION_FACTOR_2026_UK,
    CRF,
    OPEX_HOURS_PER_YR,
    MAINTENANCE_FACTOR,
    PRICE_MEOH_GBP_PER_KG,
    PRICE_NAOH_GBP_PER_KG,
    PRICE_OIL_GBP_PER_KG,
    PRICE_H3PO4_GBP_PER_KG,
    PRICE_WATER_GBP_PER_KG,
    NATURAL_GAS_GBP_PER_KWH,
    ELECTRICITY_GBP_PER_KWH,
    WASTE_DISPOSAL_GBP_PER_KG,
    LATENT_HEAT_STEAM_KJ_PER_KG,
    BOILER_EFFICIENCY,
    TURBINE_EFFICIENCY,
    TURBINE_ENTHALPY_DROP_KJ_PER_KG,
    CW_RHOCP_KJ_PER_M3K,
    CW_DELTA_T_K,
    CW_PUMPING_ENERGY_KWH_PER_M3,
    CW_MAKEUP_WATER_GBP_PER_M3,
    COST_ELEC_GBP_PER_KWH,
    COST_FURNACE_GBP_PER_J,
    EQ_PARAMS,
    LBS_TO_KG,
    L_TO_M3,
    M3HR_TO_LS,
    GCC_TO_KGM3,
    W_TO_MW,
    W_TO_KW,
    KJ_TO_J,
)


# ============================================================================
# EQUIPMENT COST HELPERS
# ============================================================================

def bare_cost_2010_usd(equipment_type, size):
    """
    Calculate the bare equipment cost in 2010 USD.

    Parameters
    ----------
    equipment_type : str
        Key in EQ_PARAMS.

    size : float
        Equipment sizing parameter used by the selected correlation.

    Returns
    -------
    float
        Bare equipment cost in 2010 USD.
    """

    if size is None or size <= 0:
        return 0.0

    parameters = EQ_PARAMS[equipment_type]

    return parameters["FM"] * (
        parameters["a"]
        + parameters["b"] * (size ** parameters["n"])
    )


def equipment_cost_gbp(equipment_type, size):
    """
    Convert a bare 2010 USD equipment cost into 2026 UK GBP.

    Parameters
    ----------
    equipment_type : str
        Key in EQ_PARAMS.

    size : float
        Equipment sizing parameter.

    Returns
    -------
    float
        Updated equipment cost in GBP.
    """

    if size is None or size <= 0:
        return 0.0

    base_cost_usd_2010 = bare_cost_2010_usd(
        equipment_type,
        size,
    )

    return (
        base_cost_usd_2010
        * CEPCI_RATIO
        * LOCATION_FACTOR_2026_UK
        * USD_TO_GBP
    )


# ============================================================================
# FLOW AND SIZE HELPERS
# ============================================================================

def mixer_litres_per_second_from_kgs(
    mass_flow_kgs,
    density_gcc,
):
    """
    Convert mass flow and density to volumetric flow in litres per second.

    Parameters
    ----------
    mass_flow_kgs : float or None
        Mass flow in kg/s.

    density_gcc : float or None
        Density in g/cm3.

    Returns
    -------
    float
        Volumetric flow in L/s.
    """

    if (
        mass_flow_kgs is None
        or density_gcc is None
        or density_gcc <= 0
    ):
        return 0.0

    return (
        mass_flow_kgs
        / (density_gcc * GCC_TO_KGM3)
        * 1000
    )


# ============================================================================
# UTILITY COST HELPERS
# ============================================================================

def steam_unit_cost_gbp_per_kg():
    """
    Calculate net steam cost in GBP/kg.

    The calculation includes boiler fuel use and a turbine power credit.
    """

    fuel_term = NATURAL_GAS_GBP_PER_KWH * (
        (LATENT_HEAT_STEAM_KJ_PER_KG / 3600.0)
        / BOILER_EFFICIENCY
    )

    power_credit = ELECTRICITY_GBP_PER_KWH * (
        TURBINE_EFFICIENCY
        * TURBINE_ENTHALPY_DROP_KJ_PER_KG
        / 3600.0
    )

    return fuel_term - power_credit


def steam_cost_gbp_per_second(reboiler_duty_watts):
    """
    Calculate steam cost in GBP/s.

    Parameters
    ----------
    reboiler_duty_watts : float or None
        Positive reboiler heat duty in W.

    Returns
    -------
    float
        Steam cost in GBP/s.
    """

    if (
        reboiler_duty_watts is None
        or reboiler_duty_watts <= 0
    ):
        return 0.0

    steam_mass_flow_kgs = (
        reboiler_duty_watts
        / (
            LATENT_HEAT_STEAM_KJ_PER_KG
            * KJ_TO_J
        )
    )

    return (
        steam_mass_flow_kgs
        * steam_unit_cost_gbp_per_kg()
    )


def cooling_water_unit_cost_gbp_per_m3():
    """
    Calculate cooling-water cost in GBP/m3.
    """

    return (
        CW_PUMPING_ENERGY_KWH_PER_M3
        * ELECTRICITY_GBP_PER_KWH
        + CW_MAKEUP_WATER_GBP_PER_M3
    )


def cooling_water_cost_gbp_per_second(
    condenser_duty_watts,
):
    """
    Calculate cooling-water cost in GBP/s.

    Parameters
    ----------
    condenser_duty_watts : float or None
        Positive condenser duty in W.

    Returns
    -------
    float
        Cooling-water cost in GBP/s.
    """

    if (
        condenser_duty_watts is None
        or condenser_duty_watts <= 0
    ):
        return 0.0

    cooling_water_flow_m3s = (
        condenser_duty_watts
        / (
            CW_RHOCP_KJ_PER_M3K
            * KJ_TO_J
            * CW_DELTA_T_K
        )
    )

    return (
        cooling_water_flow_m3s
        * cooling_water_unit_cost_gbp_per_m3()
    )


# ============================================================================
# TAC CALCULATION
# ============================================================================

def compute_tac(outputs, sample):
    """
    Calculate CAPEX, OPEX, TAC, product TAC and FAME purity.

    Parameters
    ----------
    outputs : dict
        Combined Aspen process, equipment-sizing and economic outputs.

    sample : dict
        Input sample used for the Aspen run.

    Returns
    -------
    dict
        Economic and product-performance results.
    """

    try:
        # --------------------------------------------------------------------
        # Column tray counts
        # --------------------------------------------------------------------

        number_of_trays_glycrcol = max(
            int(sample["glycrcol_stages"]) - 2,
            0,
        )

        number_of_trays_estcol = max(
            int(sample["estcol_stages"]) - 2,
            0,
        )

        number_of_trays_meohcol = max(
            int(sample["meohcol_stages"]) - 2,
            0,
        )

        # --------------------------------------------------------------------
        # Convert equipment masses
        # --------------------------------------------------------------------

        mass_glycrcol_kg = (
            outputs.get("mass_glycrcol_lbs") or 0
        ) * LBS_TO_KG

        mass_estcol_kg = (
            outputs.get("mass_estcol_lbs") or 0
        ) * LBS_TO_KG

        mass_meohcol_kg = (
            outputs.get("mass_meohcol_lbs") or 0
        ) * LBS_TO_KG

        mass_washcol_kg = (
            outputs.get("mass_washcol_lbs") or 0
        ) * LBS_TO_KG

        if mass_washcol_kg <= 0:
            mass_washcol_kg = (
                mass_estcol_kg
                * WASHCOL_FACTOR
            )

        # --------------------------------------------------------------------
        # Convert vessel and reflux-drum volumes
        # --------------------------------------------------------------------

        volume_rd_glycrcol_m3 = (
            outputs.get("vol_rd_glycrcol_L") or 0
        ) * L_TO_M3

        volume_rd_estcol_m3 = (
            outputs.get("vol_rd_estcol_L") or 0
        ) * L_TO_M3

        volume_rd_meohcol_m3 = (
            outputs.get("vol_rd_meohcol_L") or 0
        ) * L_TO_M3

        volume_filter_m3 = (
            outputs.get("vol_filter_L") or 0
        ) * L_TO_M3

        volume_neutralisation_m3 = (
            outputs.get("vol_neutr_L") or 0
        ) * L_TO_M3

        volume_reactor_m3 = (
            outputs.get("vol_reactor_L") or 0
        ) * L_TO_M3

        # --------------------------------------------------------------------
        # Convert pump and mixer flowrates
        # --------------------------------------------------------------------

        flow_pump1_ls = (
            outputs.get("flow_pump1_m3hr") or 0
        ) * M3HR_TO_LS

        flow_pump2_ls = (
            outputs.get("flow_pump2_m3hr") or 0
        ) * M3HR_TO_LS

        flow_pump3_ls = (
            outputs.get("flow_pump3_m3hr") or 0
        ) * M3HR_TO_LS

        flow_mix1_ls = (
            mixer_litres_per_second_from_kgs(
                outputs.get("mix1_kgs"),
                outputs.get("rho_mix1_gcc"),
            )
        )

        flow_mix3_ls = (
            mixer_litres_per_second_from_kgs(
                outputs.get("mix3_kgs"),
                outputs.get("rho_mix3_gcc"),
            )
        )

        flow_stream2_ls = (
            mixer_litres_per_second_from_kgs(
                outputs.get("stream2_kgs"),
                outputs.get("rho_stream2_gcc"),
            )
        )

        # --------------------------------------------------------------------
        # Furnace duty
        # --------------------------------------------------------------------

        furnace_duty_mw = abs(
            outputs.get("reb_estcol_W") or 0
        ) * W_TO_MW

        # --------------------------------------------------------------------
        # Individual equipment costs
        # --------------------------------------------------------------------

        equipment_costs = {
            "PV_GLYCRCOL": equipment_cost_gbp(
                "pressure_vessel",
                mass_glycrcol_kg,
            ),

            "PV_ESTCOL": equipment_cost_gbp(
                "pressure_vessel",
                mass_estcol_kg,
            ),

            "PV_MEOHCOL": equipment_cost_gbp(
                "pressure_vessel",
                mass_meohcol_kg,
            ),

            "PV_WASHCOL": equipment_cost_gbp(
                "pressure_vessel",
                mass_washcol_kg,
            ),

            "TRAYS_GLYCRCOL": (
                equipment_cost_gbp(
                    "sieve_tray",
                    outputs.get("diam_glycrcol_m") or 0,
                )
                * number_of_trays_glycrcol
            ),

            "TRAYS_ESTCOL": (
                equipment_cost_gbp(
                    "sieve_tray",
                    outputs.get("diam_estcol_m") or 0,
                )
                * number_of_trays_estcol
            ),

            "TRAYS_MEOHCOL": (
                equipment_cost_gbp(
                    "sieve_tray",
                    outputs.get("diam_meohcol_m") or 0,
                )
                * number_of_trays_meohcol
            ),

            "REB_GLYCRCOL": equipment_cost_gbp(
                "reboiler_kettle",
                outputs.get("area_reb_glycrcol") or 0,
            ),

            "REB_MEOHCOL": equipment_cost_gbp(
                "reboiler_kettle",
                outputs.get("area_reb_meohcol") or 0,
            ),

            "REB_ESTCOL": equipment_cost_gbp(
                "reboiler_kettle",
                outputs.get("area_reb_estcol") or 0,
            ),

            "FURNACE_ESTCOL": equipment_cost_gbp(
                "furnace",
                furnace_duty_mw,
            ),

            "COND_GLYCRCOL": equipment_cost_gbp(
                "condenser_tube",
                outputs.get("area_cond_glycrcol") or 0,
            ),

            "COND_ESTCOL": equipment_cost_gbp(
                "condenser_tube",
                outputs.get("area_cond_estcol") or 0,
            ),

            "COND_MEOHCOL": equipment_cost_gbp(
                "condenser_tube",
                outputs.get("area_cond_meohcol") or 0,
            ),

            "HX1": equipment_cost_gbp(
                "heat_exchanger",
                outputs.get("area_hx1") or 0,
            ),

            "HX2": equipment_cost_gbp(
                "heat_exchanger",
                outputs.get("area_hx2") or 0,
            ),

            "B2": equipment_cost_gbp(
                "heat_exchanger",
                outputs.get("area_b2") or 0,
            ),

            "RD_GLYCRCOL": equipment_cost_gbp(
                "reflux_drum",
                volume_rd_glycrcol_m3,
            ),

            "RD_ESTCOL": equipment_cost_gbp(
                "reflux_drum",
                volume_rd_estcol_m3,
            ),

            "RD_MEOHCOL": equipment_cost_gbp(
                "reflux_drum",
                volume_rd_meohcol_m3,
            ),

            "FILTER": equipment_cost_gbp(
                "filter",
                volume_filter_m3,
            ),

            "REACTOR_MAIN": equipment_cost_gbp(
                "reactor_jacketed",
                volume_reactor_m3,
            ),

            "REACTOR_NEUTR": equipment_cost_gbp(
                "reactor_jacketed",
                volume_neutralisation_m3,
            ),

            "PUMP1": equipment_cost_gbp(
                "pump_centrifugal",
                flow_pump1_ls,
            ),

            "PUMP2": equipment_cost_gbp(
                "pump_centrifugal",
                flow_pump2_ls,
            ),

            "PUMP3": equipment_cost_gbp(
                "pump_centrifugal",
                flow_pump3_ls,
            ),

            "MIX1": equipment_cost_gbp(
                "static_mixer",
                flow_mix1_ls,
            ),

            "MIX3": equipment_cost_gbp(
                "static_mixer",
                flow_mix3_ls,
            ),

            "STREAM2_MIX": equipment_cost_gbp(
                "static_mixer",
                flow_stream2_ls,
            ),
        }

        purchased_equipment_cost = sum(
            equipment_costs.values()
        )

        capital_cost_2026 = (
            LANG_FACTOR
            * purchased_equipment_cost
        )

        # --------------------------------------------------------------------
        # Heat duties
        # --------------------------------------------------------------------

        steam_reboiler_duty_watts = (
            abs(outputs.get("reb_glycrcol_W") or 0)
            + abs(outputs.get("reb_meohcol_W") or 0)
        )

        furnace_reboiler_duty_watts = abs(
            outputs.get("reb_estcol_W") or 0
        )

        condenser_duty_total_watts = (
            abs(outputs.get("cond_glycrcol_W") or 0)
            + abs(outputs.get("cond_estcol_W") or 0)
            + abs(outputs.get("cond_meohcol_W") or 0)
        )

        # --------------------------------------------------------------------
        # Utility costs
        # --------------------------------------------------------------------

        steam_cost_per_second = (
            steam_cost_gbp_per_second(
                steam_reboiler_duty_watts
            )
        )

        furnace_cost_per_second = (
            furnace_reboiler_duty_watts
            * COST_FURNACE_GBP_PER_J
        )

        cooling_water_cost_per_second = (
            cooling_water_cost_gbp_per_second(
                condenser_duty_total_watts
            )
        )

        # --------------------------------------------------------------------
        # Feed cost
        # --------------------------------------------------------------------

        feed_cost_per_second = (
            (outputs.get("meoh_feed_kgs") or 0)
            * PRICE_MEOH_GBP_PER_KG

            + (outputs.get("naoh_feed_kgs") or 0)
            * PRICE_NAOH_GBP_PER_KG

            + (outputs.get("oil_feed_kgs") or 0)
            * PRICE_OIL_GBP_PER_KG

            + (outputs.get("h3po4_feed_kgs") or 0)
            * PRICE_H3PO4_GBP_PER_KG

            + (outputs.get("water_feed_kgs") or 0)
            * PRICE_WATER_GBP_PER_KG
        )

        # --------------------------------------------------------------------
        # Waste cost
        # --------------------------------------------------------------------

        waste_flow_kgs = (
            (outputs.get("meohwat_kgs") or 0)
            + (outputs.get("watmeoh_kgs") or 0)
            + (outputs.get("solids_kgs") or 0)
        )

        waste_cost_per_second = (
            waste_flow_kgs
            * WASTE_DISPOSAL_GBP_PER_KG
        )

        # --------------------------------------------------------------------
        # Maintenance cost
        # --------------------------------------------------------------------

        maintenance_cost_per_second = (
            MAINTENANCE_FACTOR
            * capital_cost_2026
            / (
                OPEX_HOURS_PER_YR
                * 3600
            )
        )

        # --------------------------------------------------------------------
        # Pump electricity cost
        # --------------------------------------------------------------------

        pump_power_kw = (
            abs(outputs.get("pump1_W") or 0)
            + abs(outputs.get("pump2_W") or 0)
            + abs(outputs.get("pump3_W") or 0)
        ) * W_TO_KW

        electricity_cost_per_second = (
            pump_power_kw
            * (
                COST_ELEC_GBP_PER_KWH
                / 3600
            )
        )

        # --------------------------------------------------------------------
        # Total annual OPEX and TAC
        # --------------------------------------------------------------------

        operating_cost_per_second = (
            steam_cost_per_second
            + furnace_cost_per_second
            + cooling_water_cost_per_second
            + feed_cost_per_second
            + waste_cost_per_second
            + maintenance_cost_per_second
            + electricity_cost_per_second
        )

        annual_operating_cost = (
            operating_cost_per_second
            * OPEX_HOURS_PER_YR
            * 3600
        )

        total_annualised_cost = (
            capital_cost_2026
            * CRF
            + annual_operating_cost
        )

        # --------------------------------------------------------------------
        # Product-specific TAC
        # --------------------------------------------------------------------

        fame_mass_kg_per_year = (
            (outputs.get("fame_total_kgs") or 0)
            * OPEX_HOURS_PER_YR
            * 3600
        )

        if fame_mass_kg_per_year > 0:
            product_tac_gbp_per_kg = (
                total_annualised_cost
                / fame_mass_kg_per_year
            )
        else:
            product_tac_gbp_per_kg = None

        # --------------------------------------------------------------------
        # FAME purity
        # --------------------------------------------------------------------

        fame_component_sum_kgs = sum(
            outputs.get(component_key) or 0
            for component_key in [
                "fame_methyl_o_kgs",
                "fame_methyl_p_kgs",
                "fame_methyl_m_kgs",
                "fame_methyl_s_kgs",
                "fame_methy_li_kgs",
            ]
        )

        fame_total_kgs = (
            outputs.get("fame_total_kgs") or 0
        )

        if fame_total_kgs > 0:
            fame_purity = (
                fame_component_sum_kgs
                / fame_total_kgs
            )
        else:
            fame_purity = None

        # --------------------------------------------------------------------
        # Return results
        # --------------------------------------------------------------------

        return {
            "C_T": purchased_equipment_cost,
            "CAPEX_2026": capital_cost_2026,
            "OPEX_annual": annual_operating_cost,
            "TAC": total_annualised_cost,
            "prod_TAC": product_tac_gbp_per_kg,
            "fame_purity": fame_purity,
            "fame_kgyr": fame_mass_kg_per_year,

            "steam_unit_cost_gbp_per_kg":
                steam_unit_cost_gbp_per_kg(),

            "cooling_water_unit_cost_gbp_per_m3":
                cooling_water_unit_cost_gbp_per_m3(),

            "opex_steam_gbps":
                steam_cost_per_second,

            "opex_furnace_gbps":
                furnace_cost_per_second,

            "opex_cooling_water_gbps":
                cooling_water_cost_per_second,

            "opex_feed_gbps":
                feed_cost_per_second,

            "opex_waste_gbps":
                waste_cost_per_second,

            "opex_maint_gbps":
                maintenance_cost_per_second,

            "opex_elec_gbps":
                electricity_cost_per_second,
        }

    except Exception as error:
        print(
            f"  ⚠️ TAC calculation error: {error}"
        )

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