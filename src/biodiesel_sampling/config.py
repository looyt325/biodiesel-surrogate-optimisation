from pathlib import Path

TARGET_SAMPLES = 500
MAX_ATTEMPTS = 2000

OUTPUT_DIR = Path(r"C:\Users\Acer\OneDrive - University College London\UCL ChemE\2025-26\Summer Placement\Biodiesel Model\data")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EXCEL_FILE = str(OUTPUT_DIR / "biodiesel_sampling_results_random_final.xlsx")
PLOTS_DIR = OUTPUT_DIR / "plots"
PLOTS_DIR.mkdir(parents=True, exist_ok=True)

TIMEOUT_SIM = 180
TIMEOUT_ECON = 75
POLL_INTERVAL = 1.0

ASPEN_BACKUP_FILE = r"Biodiesel Production from Vegetable Oil$backup.bkp"
ASPEN_DLL_PATH = r"C:\Program Files\AspenTech\AprSystem V15.0\GUI\Xeq\AspenTech.AspenCxs.dll"

MANUAL_LAPTOP_MODEL = "Acer Aspire 3 15 (Model A315-44P-R6X2)"
VERBOSE = False