"""
Shared configuration for the biodiesel sampling studies.

All values in this module are common to both Latin Hypercube Sampling
and ordinary random sampling.

Sampling-method-specific behaviour belongs in the sampler modules or
the corresponding entry-point files.
"""

from pathlib import Path


# ============================================================================
# PROJECT PATHS
# ============================================================================

PROJECT_ROOT = Path(__file__).resolve().parent

ASPEN_CASE_FILE = (
    PROJECT_ROOT
    / "Biodiesel Production from Vegetable Oil$backup.bkp"
)

RESULTS_ROOT = PROJECT_ROOT / "results"
LHS_RESULTS_DIRECTORY = RESULTS_ROOT / "lhs"
RANDOM_RESULTS_DIRECTORY = RESULTS_ROOT / "random"


# ============================================================================
# ASPEN CONNECTION SETTINGS
# ============================================================================

ASPEN_VISIBLE = True
ASPEN_SUPPRESS_DIALOGS = True
ASPEN_DISPLAY_ALERTS = False

TIMEOUT_SIM = 180
TIMEOUT_ECON = 60
POLL_INTERVAL = 2.0


# ============================================================================
# SHARED RUN SETTINGS
# ============================================================================

TARGET_SAMPLES = 700
MAX_ATTEMPTS = 700

RANDOM_SEED = 42

STOP_ON_USER_COMMAND = True
RETRY_FAILED_SAMPLE = False

MANUAL_LAPTOP_MODEL = (
    "Acer Aspire 3 15 (Model A315-44P-R6X2)"
)


# ============================================================================
# SAMPLING BOUNDS
# ============================================================================

CONTINUOUS_BOUNDS = {
    "reactor_temp":    (323.0, 363.0),
    "reactor_restime": (1800.0, 10800.0),
    "meohcol_rr":      (1.5, 5.0),
    "meohcol_dist":    (0.0222, 0.0556),
    "estcol_rr":       (1.5, 4.0),
    "estcol_bottom":   (0.0069, 0.0694),
    "neutr_temp":      (298.0, 353.0),
    "glycrcol_rr":     (1.5, 5.0),
    "glycrcol_bottom": (0.0139, 0.0417),
    "hx2_temp":        (298.0, 363.0),
}

INTEGER_BOUNDS = {
    "meohcol_stages":  (4, 10),
    "washcol_stages":  (4, 10),
    "estcol_stages":   (4, 10),
    "glycrcol_stages": (4, 10),
}

# ============================================================================
# BASELINE PROCESS INPUTS
# ============================================================================

BASELINE_INPUTS = {
    "reactor_temp":        333.15,
    "reactor_restime":     3600.0,

    "meohcol_stages":      7,
    "meohcol_rr":          2.0,
    "meohcol_dist":        0.03083,
    "meohcol_feed_stage":  4,

    "washcol_stages":      6,

    "estcol_stages":       6,
    "estcol_rr":           2.0,
    "estcol_bottom":       0.02778,
    "estcol_feed_stage":   3,

    "neutr_temp":          333.15,

    "glycrcol_stages":     6,
    "glycrcol_rr":         2.0,
    "glycrcol_bottom":     0.02861,
    "glycrcol_feed_stage": 3,

    "hx1_temp":            333.15,
    "b2_temp":             298.15,
    "hx2_temp":            333.15,
}


# ============================================================================
# CONFIGURATION VALIDATION
# ============================================================================

def validate_shared_config() -> None:
    """Validate settings shared by every sampling study."""

    if not ASPEN_CASE_FILE.exists():
        raise FileNotFoundError(
            "Aspen case file could not be found:\n"
            f"{ASPEN_CASE_FILE}"
        )

    if TARGET_SAMPLES <= 0:
        raise ValueError(
            "TARGET_SAMPLES must be greater than zero."
        )

    if MAX_ATTEMPTS <= 0:
        raise ValueError(
            "MAX_ATTEMPTS must be greater than zero."
        )

    if RANDOM_SEED is not None and not isinstance(RANDOM_SEED, int):
        raise TypeError(
            "RANDOM_SEED must be an integer or None."
        )

    for variable, bounds in CONTINUOUS_BOUNDS.items():
        lower, upper = bounds

        if lower >= upper:
            raise ValueError(
                f"Invalid continuous bounds for {variable!r}: "
                f"{bounds}"
            )

    for variable, bounds in INTEGER_BOUNDS.items():
        lower, upper = bounds

        if lower > upper:
            raise ValueError(
                f"Invalid integer bounds for {variable!r}: "
                f"{bounds}"
            )


def create_result_directories() -> None:
    """Create the LHS and random-sampling result directories."""

    LHS_RESULTS_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    RANDOM_RESULTS_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )