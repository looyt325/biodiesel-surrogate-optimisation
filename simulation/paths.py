"""
Aspen input, output, sizing and economic variable paths.

These paths describe the shared biodiesel Aspen model. They are used by
both Latin Hypercube Sampling and ordinary random sampling workflows.

Do not place sampling-method-specific logic in this file.
"""


# ============================================================================
# ASPEN INPUT PATHS
# ============================================================================

INPUT_PATHS = {
    "reactor_temp":
        "Top.appModel.Blocks.REACTOR.Input.TEMP",

    "reactor_restime":
        "Top.appModel.Blocks.REACTOR.Input.RES_TIME",

    "meohcol_stages":
        "Top.appModel.Blocks.MEOHCOL.Input.NSTAGE",

    "meohcol_stages_lnk":
        "Top.appModel.Blocks.MEOHCOL.Input.TRAY2.1",

    "meohcol_rr":
        "Top.appModel.Blocks.MEOHCOL.Input.BASIS_RR",

    "meohcol_dist":
        "Top.appModel.Blocks.MEOHCOL.Input.BASIS_D",

    "meohcol_feed_stage":
        "Top.appModel.Blocks.MEOHCOL.Input.FEED_STAGE.REACOUT",

    "washcol_stages":
        "Top.appModel.Blocks.WASHCOL.Input.NSTAGE",

    "estcol_stages":
        "Top.appModel.Blocks.ESTCOL.Input.NSTAGE",

    "estcol_rr":
        "Top.appModel.Blocks.ESTCOL.Input.BASIS_RR",

    "estcol_bottom":
        "Top.appModel.Blocks.ESTCOL.Input.BASIS_B",

    "estcol_feed_stage":
        "Top.appModel.Blocks.ESTCOL.Input.FEED_STAGE.EST4",

    "neutr_temp":
        "Top.appModel.Blocks.NEUTR.Input.TEMP",

    "glycrcol_stages":
        "Top.appModel.Blocks.GLYCRCOL.Input.NSTAGE",

    "glycrcol_stages_lnk":
        "Top.appModel.Blocks.GLYCRCOL.Input.TRAY2.1",

    "glycrcol_rr":
        "Top.appModel.Blocks.GLYCRCOL.Input.BASIS_RR",

    "glycrcol_bottom":
        "Top.appModel.Blocks.GLYCRCOL.Input.BASIS_B",

    "glycrcol_feed_stage":
        "Top.appModel.Blocks.GLYCRCOL.Input.FEED_STAGE.AQU3",

    "hx1_temp":
        "Top.appModel.Blocks.HX1.Input.TEMP",

    "b2_temp":
        "Top.appModel.Blocks.B2.Input.TEMP",

    "hx2_temp":
        "Top.appModel.Blocks.HX2.Input.TEMP",
}


# ============================================================================
# ASPEN PROCESS AND EQUIPMENT OUTPUT PATHS
# ============================================================================

OUTPUT_PATHS = {
    "reacout_temp_K":
        "Top.appModel.Streams.REACOUT.SharedData.Substreams.MIXED.ResolvedTemperature",

    "fame_total_kgs":
        "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "fame_methyl_o_kgs":
        "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-O",

    "fame_methyl_p_kgs":
        "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-P",

    "fame_methyl_m_kgs":
        "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-M",

    "fame_methyl_s_kgs":
        "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-S",

    "fame_methy_li_kgs":
        "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHY-LI",

    "glycerol_kgs":
        "Top.appModel.Streams.GLYCEROL.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "glycerol_purity":
        "Top.appModel.Streams.GLYCEROL.SharedData.Substreams.MIXED.MassFractions.GLYCEROL",

    "meohrec_kgs":
        "Top.appModel.Streams.MEOHREC.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "reb_glycrcol_W":
        "Top.appModel.Blocks.GLYCRCOL.Output.REB_DUTY",

    "reb_meohcol_W":
        "Top.appModel.Blocks.MEOHCOL.Output.REB_DUTY",

    "reb_estcol_W":
        "Top.appModel.Blocks.ESTCOL.Output.REB_DUTY",

    "cond_glycrcol_W":
        "Top.appModel.Blocks.GLYCRCOL.Output.COND_DUTY",

    "cond_estcol_W":
        "Top.appModel.Blocks.ESTCOL.Output.COND_DUTY",

    "cond_meohcol_W":
        "Top.appModel.Blocks.MEOHCOL.Output.COND_DUTY",

    "pump1_W":
        "Top.appModel.Blocks.PUMP1.Output.ELEC_POWER",

    "pump2_W":
        "Top.appModel.Blocks.PUMP2.Output.ELEC_POWER",

    "pump3_W":
        "Top.appModel.Blocks.PUMP3.Output.ELEC_POWER",

    "meohwat_kgs":
        "Top.appModel.Streams.MEOHWAT.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "watmeoh_kgs":
        "Top.appModel.Streams.WATMEOH.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "solids_kgs":
        "Top.appModel.Streams.SOLIDS.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "meoh_feed_kgs":
        "Top.appModel.Streams.MEOH.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "naoh_feed_kgs":
        "Top.appModel.Streams.NAOH.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "oil_feed_kgs":
        "Top.appModel.Streams.OIL.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "h3po4_feed_kgs":
        "Top.appModel.Streams.H3PO4.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "water_feed_kgs":
        "Top.appModel.Streams.WATER.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "flow_est4_kgs":
        "Top.appModel.Streams.EST4.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "flow_aqu1_kgs":
        "Top.appModel.Streams.AQU1.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "flow_oilrec_kgs":
        "Top.appModel.Streams.OILREC.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "mass_glycrcol_lbs":
        "Top.appModel.AllRecords.2f0f7789-4bf7-41e6-b761-05f83d1fcfc6.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",

    "mass_estcol_lbs":
        "Top.appModel.AllRecords.9bd28c00-64d5-416d-b06c-2780ed255a2b.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",

    "mass_meohcol_lbs":
        "Top.appModel.AllRecords.a61b2ccc-54d5-41cd-a0be-038b39c84f4b.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",

    "mass_washcol_lbs":
        "Top.appModel.AllRecords.fa6f966c-d236-4c62-8b28-63d43e0788e9.48F8F5D8-7B8D-4DED-A429-7C43E0E8D186",

    "diam_glycrcol_m":
        "Top.appModel.AllRecords.2f0f7789-4bf7-41e6-b761-05f83d1fcfc6.01DDAC58-D612-4EF9-9473-BF506DBAF050",

    "diam_estcol_m":
        "Top.appModel.AllRecords.9bd28c00-64d5-416d-b06c-2780ed255a2b.01DDAC58-D612-4EF9-9473-BF506DBAF050",

    "diam_washcol_m":
        "Top.appModel.AllRecords.fa6f966c-d236-4c62-8b28-63d43e0788e9.01DDAC58-D612-4EF9-9473-BF506DBAF050",

    "diam_meohcol_m":
        "Top.appModel.AllRecords.a61b2ccc-54d5-41cd-a0be-038b39c84f4b.01DDAC58-D612-4EF9-9473-BF506DBAF050",

    "area_cond_glycrcol":
        "Top.appModel.AllRecords.55951622-c754-4874-a5a6-5a0b565e8588.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",

    "area_cond_estcol":
        "Top.appModel.AllRecords.5d8ff252-b3a8-482c-abef-65c5e79ea151.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",

    "area_cond_meohcol":
        "Top.appModel.AllRecords.ca41b0d0-21be-4ad3-a758-a633c77069aa.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",

    "area_hx1":
        "Top.appModel.AllRecords.b4978273-9f7f-41ca-8e61-dbaad2b6080a.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",

    "area_b2":
        "Top.appModel.AllRecords.9eaa5bda-e2ee-4a75-a67b-e59617301096.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",

    "area_hx2":
        "Top.appModel.AllRecords.8e568113-1cfb-49fc-9449-bebe476f226b.FC6ACD47-6C84-423E-A5F5-CA0901B6404F",

    "area_reb_glycrcol":
        "Top.appModel.AllRecords.70047713-32a0-4685-8a82-80b2f5c25422.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",

    "area_reb_estcol":
        "Top.appModel.AllRecords.0100521d-5175-4001-8cc8-3719636989be.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",

    "area_reb_meohcol":
        "Top.appModel.AllRecords.8f62116d-11b6-455c-aa08-1d136d3ac029.73F2EA7F-8B71-4DAC-9802-D948DDB9A459",

    "vol_rd_glycrcol_L":
        "Top.appModel.AllRecords.e5807e41-5204-4df5-9c13-4b0b8e5d996b.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",

    "vol_rd_estcol_L":
        "Top.appModel.AllRecords.7571e636-c82e-430b-971d-4ab2fd01b3dc.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",

    "vol_rd_meohcol_L":
        "Top.appModel.AllRecords.8905c330-d312-44eb-bac5-bd70b4dd70ec.DE54E0D7-256C-4F02-BF8C-C4B28CC3EDBB",

    "vol_filter_L":
        "Top.appModel.AllRecords.69619360-282a-4950-aba3-370479f374f5.BD21FBC1-673A-441F-B621-B520510AF2E5",

    "vol_neutr_L":
        "Top.appModel.AllRecords.a9f8de88-b17c-4e61-87d9-c18ae05e6859.6BD8042D-8792-415A-9B24-FD19A2CA95AF",

    "vol_reactor_L":
        "Top.appModel.AllRecords.5921d1d0-092b-425b-9eab-94ee736a5c89.6BD8042D-8792-415A-9B24-FD19A2CA95AF",

    "flow_pump1_m3hr":
        "Top.appModel.AllRecords.56f55749-4eb0-4c95-be61-91dbe4e3b94a.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",

    "flow_pump2_m3hr":
        "Top.appModel.AllRecords.05386ed2-60d5-4f63-989a-2e50fff24376.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",

    "flow_pump3_m3hr":
        "Top.appModel.AllRecords.fe59fec9-c8d4-426c-a957-c4b58d73d629.E7CBAB2B-7590-4E87-AD98-87BFA176C80D",

    "mix1_kgs":
        "Top.appModel.Streams.MIX1.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "mix3_kgs":
        "Top.appModel.Streams.MIX3.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "stream2_kgs":
        "Top.appModel.Streams.2.SharedData.Substreams.MIXED.ResolvedMassFlow",

    "rho_mix1_gcc":
        "Top.appModel.Streams.MIX1.SharedData.Substreams.MIXED.ResolvedMassDensity",

    "rho_mix3_gcc":
        "Top.appModel.Streams.MIX3.SharedData.Substreams.MIXED.ResolvedMassDensity",

    "rho_stream2_gcc":
        "Top.appModel.Streams.2.SharedData.Substreams.MIXED.ResolvedMassDensity",
}


# ============================================================================
# ASPEN ECONOMIC SUMMARY PATHS
# ============================================================================

ASPEN_ECON_PATHS = {
    "aspen_total_project_capital_cost":
        "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Project Capital Cost",

    "aspen_total_operating_cost":
        "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Operating Cost",

    "aspen_total_utilities_cost":
        "Top.appModel.Sizing and Costing.ExecutiveSummary.INVESTMENT:.Total Utilities Cost",
}