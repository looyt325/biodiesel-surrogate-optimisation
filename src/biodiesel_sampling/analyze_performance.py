import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import load_workbook

from src.biodiesel_sampling.config import EXCEL_FILE, PLOTS_DIR


def load_sheet(sheet_name):
    wb = load_workbook(EXCEL_FILE, data_only=True)
    ws = wb[sheet_name]
    data = ws.values
    cols = next(data)
    return pd.DataFrame(data, columns=cols)


def convert_numeric(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def savefig(name):
    plt.tight_layout()
    plt.savefig(PLOTS_DIR / name, dpi=200, bbox_inches="tight")
    plt.close()


def main():
    df_s = load_sheet("SUCCESS")
    df_f = load_sheet("FAILED")

    numeric_cols = [
        "attempt_id",
        "tac_TAC_GBP_per_yr",
        "tac_prod_TAC_GBP_per_kg",
        "tac_fame_purity",
        "comp_wall_time_s",
        "comp_py_cpu_total_s",
        "comp_aspen_cpu_total_s",
        "comp_py_rss_after_mb",
        "comp_aspen_rss_after_mb",
    ]

    df_s = convert_numeric(df_s, numeric_cols)
    df_f = convert_numeric(df_f, ["attempt_id", "comp_wall_time_s", "comp_py_cpu_total_s", "comp_aspen_cpu_total_s"])

    df_s = df_s.sort_values("attempt_id")
    df_f = df_f.sort_values("attempt_id")

    df_all = pd.concat(
        [df_s.assign(outcome="SUCCESS"), df_f.assign(outcome="FAILED")],
        ignore_index=True,
        sort=False,
    ).sort_values("attempt_id")

    df_all["cum_success"] = (df_all["outcome"] == "SUCCESS").cumsum()
    df_all["cum_fail"] = (df_all["outcome"] == "FAILED").cumsum()

    summary = {
        "success_count": int((df_all["outcome"] == "SUCCESS").sum()),
        "fail_count": int((df_all["outcome"] == "FAILED").sum()),
        "mean_wall_time_s": float(df_s["comp_wall_time_s"].mean()) if not df_s.empty else None,
        "mean_py_cpu_s": float(df_s["comp_py_cpu_total_s"].mean()) if not df_s.empty else None,
        "mean_aspen_cpu_s": float(df_s["comp_aspen_cpu_total_s"].mean()) if not df_s.empty else None,
        "mean_tac_gbpyr": float(df_s["tac_TAC_GBP_per_yr"].mean()) if not df_s.empty else None,
        "mean_prod_tac_gbpkg": float(df_s["tac_prod_TAC_GBP_per_kg"].mean()) if not df_s.empty else None,
        "mean_fame_purity": float(df_s["tac_fame_purity"].mean()) if not df_s.empty else None,
    }
    pd.DataFrame([summary]).to_csv(PLOTS_DIR / "performance_summary.csv", index=False)

    plt.figure(figsize=(8, 5))
    plt.plot(df_all["attempt_id"], df_all["cum_success"], label="Cumulative success")
    plt.plot(df_all["attempt_id"], df_all["cum_fail"], label="Cumulative fail")
    plt.xlabel("Attempt ID")
    plt.ylabel("Count")
    plt.legend()
    savefig("01_cumulative_outcomes.png")

    if not df_s.empty:
        plt.figure(figsize=(8, 5))
        plt.plot(df_s["attempt_id"], df_s["comp_wall_time_s"], marker="o")
        plt.xlabel("Attempt ID")
        plt.ylabel("Wall time (s)")
        savefig("02_wall_time_success.png")

        plt.figure(figsize=(8, 5))
        plt.hist(df_s["comp_wall_time_s"].dropna(), bins=20)
        plt.xlabel("Wall time (s)")
        plt.ylabel("Frequency")
        savefig("03_wall_time_hist.png")

        plt.figure(figsize=(8, 5))
        plt.scatter(df_s["comp_wall_time_s"], df_s["tac_TAC_GBP_per_yr"], alpha=0.7)
        plt.xlabel("Wall time (s)")
        plt.ylabel("TAC (GBP/yr)")
        savefig("04_tac_vs_wall_time.png")

        plt.figure(figsize=(8, 5))
        plt.scatter(df_s["comp_aspen_cpu_total_s"], df_s["tac_TAC_GBP_per_yr"], alpha=0.7)
        plt.xlabel("Aspen CPU time (s)")
        plt.ylabel("TAC (GBP/yr)")
        savefig("05_tac_vs_aspen_cpu.png")

        plt.figure(figsize=(8, 5))
        plt.hist(df_s["tac_TAC_GBP_per_yr"].dropna(), bins=20)
        plt.xlabel("TAC (GBP/yr)")
        plt.ylabel("Frequency")
        savefig("06_tac_hist.png")

        plt.figure(figsize=(8, 5))
        plt.hist(df_s["tac_fame_purity"].dropna(), bins=20)
        plt.xlabel("FAME purity")
        plt.ylabel("Frequency")
        savefig("07_purity_hist.png")

        plt.figure(figsize=(8, 5))
        plt.boxplot(
            [
                df_s["comp_py_cpu_total_s"].dropna(),
                df_s["comp_aspen_cpu_total_s"].dropna(),
                df_s["comp_wall_time_s"].dropna(),
            ],
            labels=["Python CPU", "Aspen CPU", "Wall time"],
        )
        plt.ylabel("Seconds")
        savefig("08_compute_boxplot.png")

    print(f"Plots saved to: {PLOTS_DIR}")
    print(f"Summary CSV saved to: {PLOTS_DIR / 'performance_summary.csv'}")


if __name__ == "__main__":
    main()