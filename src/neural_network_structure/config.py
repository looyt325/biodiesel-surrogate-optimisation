SEED = 42
# 1. Fixed Windows path using a raw string (r"...") to avoid escape character issues
FILE_NAME = r"..\Biodiesel Model\data\biodiesel_sampling_results_random_final.xlsx"

INPUTS = [
    "in_reactor_temp_K",
    "in_reactor_restime_s",
    "in_meohcol_stages",
    "in_meohcol_rr",
    "in_meohcol_dist_kgs",
    "in_meohcol_feed_stage",
    "in_washcol_stages",
    "in_estcol_stages",
    "in_estcol_rr",
    "in_estcol_bottom_kgs",
    "in_estcol_feed_stage",
    "in_neutr_temp_K",
    "in_glycrcol_stages",
    "in_glycrcol_rr",
    "in_glycrcol_bottom_kgs",
    "in_glycrcol_feed_stage",
    "in_hx1_temp_K",
    "in_hx2_temp_K",
]

OUTPUTS = [
    "tac_prod_TAC_GBP_per_kg",
    "tac_fame_purity",
    "glycerol_purity",
]

TEST_SIZE = 0.2
N_SPLITS = 5
BATCH_SIZE = 32
LEARNING_RATE = 0.001
PATIENCE = 30
TOP_N_PLOTS = 15

# 2. Fixed the hidden SyntaxError inside the tuple-based architectures
ARCHITECTURES = [
    (2,), (4,), (6,), (8,), (10,), (12,), (15,), (18,), (20,), (24,), (30,),
    (2, 2), (4, 2), (4, 4), (6, 3), (6, 6), (8, 4), (8, 8),
    (10, 5), (10, 10), (12, 6), (12, 12), (15, 8), (15, 15),
    (20, 10), (20, 20), (24, 12), (30, 10), (30, 15), (30, 20), (30, 30)
]

EPOCH_GRID = [100, 200, 300, 500, 700, 1000]