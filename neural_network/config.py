"""
Configuration for neural-network surrogate modelling.
"""

from pathlib import Path


# ============================================================================
# REPRODUCIBILITY
# ============================================================================

RANDOM_SEED = 42


# ============================================================================
# DATA COLUMNS
# ============================================================================

INPUT_COLUMNS = [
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


OUTPUT_COLUMNS = [
    "tac_prod_TAC_GBP_per_kg",
    "tac_fame_purity",
    "glycerol_purity",
]


# ============================================================================
# DATA SPLITTING
# ============================================================================

TEST_SIZE = 0.20

CV_FOLDS = 5


# ============================================================================
# MODEL SETTINGS
# ============================================================================

ACTIVATION = "relu"

LEARNING_RATE = 0.001

BATCH_SIZE = 32


# ============================================================================
# GRID SEARCH
# ============================================================================

MAX_HIDDEN_LAYERS = 2

MAX_NODES_PER_LAYER = 30


# First-stage architecture search.
COARSE_NODE_OPTIONS = [
    5,
    10,
    15,
    20,
    25,
    30,
]


# Epochs are evaluated as checkpoints during the same training run.
EPOCH_OPTIONS = [
    100,
    200,
    300,
    400,
    500,
]


# Fine search examines values close to the best coarse architecture.
FINE_NODE_RADIUS = 3


# Set True only if you want every integer from 1 to 30 tested.
#
# This evaluates:
#   30 one-layer architectures
#   900 two-layer architectures
#
# It will be substantially slower.
USE_EXHAUSTIVE_NODE_GRID = False


# ============================================================================
# FILE LOCATIONS
# ============================================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RANDOM_DATA_FILE = (
    PROJECT_ROOT
    / "results"
    / "random"
    / "random_results.xlsx"
)

LHS_DATA_FILE = (
    PROJECT_ROOT
    / "results"
    / "lhs"
    / "biodiesel_sampling_results_FINAL_LHS.xlsx"
)

NN_RESULTS_ROOT = (
    PROJECT_ROOT
    / "nn_results"
)