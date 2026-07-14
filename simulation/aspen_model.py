"""
Shared Aspen Plus model interface.

This module handles:

- Aspen connection
- input application
- solver control
- process convergence monitoring
- fixed economics waiting
- process, equipment-sizing and economic output extraction

Aspen automatically runs sizing and costing after process results become
available. The CXS case status does not reliably expose the same costing
status shown in the Aspen interface, so this implementation waits for the
configured economics timeout and then reads the latest sizing results.
"""

import os
import time

import clr

from config import (
    ASPEN_CASE_FILE,
    ASPEN_VISIBLE,
    ASPEN_SUPPRESS_DIALOGS,
    ASPEN_DISPLAY_ALERTS,
    TIMEOUT_SIM,
    TIMEOUT_ECON,
    POLL_INTERVAL,
    BASELINE_INPUTS,
)

from simulation.paths import (
    INPUT_PATHS,
    OUTPUT_PATHS,
    ASPEN_ECON_PATHS,
)

from simulation.feed_stages import (
    sanitise_sample_feed_stages,
)


# ============================================================================
# ASPEN CXS LIBRARY
# ============================================================================

clr.AddReference(
    r"C:\Program Files\AspenTech\AprSystem V15.0"
    r"\GUI\Xeq\AspenTech.AspenCxs.dll"
)

import AspenTech.AspenCxs as Cxs


# ============================================================================
# ASPEN MODEL
# ============================================================================

class AspenModel:
    """
    Controller for the Aspen Plus biodiesel model.
    """

    def __init__(self):
        self.case = None

    # ========================================================================
    # CONNECTION
    # ========================================================================

    def connect(self):
        """
        Attach to the already-running Aspen case.
        """

        self.case = Cxs.CxsCase()

        self.case.CaseFilePath = os.path.abspath(
            ASPEN_CASE_FILE
        )

        self.case.AttachToRunningCase()

        self.case.Visible = (
            ASPEN_VISIBLE
        )

        self.case.SuppressDialogs = (
            ASPEN_SUPPRESS_DIALOGS
        )

        self.case.DisplayAlerts = (
            ASPEN_DISPLAY_ALERTS
        )

        self.case.Solver.SuppressDialogs = (
            ASPEN_SUPPRESS_DIALOGS
        )

        self.case.Solver.Initialize()

        print(
            "[ASPEN] Connected to:",
            self.case.CaseFilePath,
        )

        return self

    def ensure_connected(self):
        """
        Raise an error when Aspen is not connected.
        """

        if self.case is None:
            raise RuntimeError(
                "Aspen is not connected. "
                "Call AspenModel.connect() first."
            )

    # ========================================================================
    # BASIC READ AND WRITE
    # ========================================================================

    def set_value(
        self,
        path,
        value,
    ):
        """
        Write one numeric value to Aspen.
        """

        self.ensure_connected()

        try:
            self.case.BatchSet(
                path,
                Cxs.CxsStandardAttributes.Value,
                float(value),
            )

            return True

        except Exception as error:
            print(
                f"  ⚠️ Aspen set error for "
                f"{path}: {error}"
            )

            return False

    def get_value(
        self,
        path,
    ):
        """
        Read one numeric value from Aspen.
        """

        self.ensure_connected()

        try:
            value = self.case.BatchGet(
                path,
                Cxs.CxsStandardAttributes.Value,
            )

            if value is None:
                return None

            return float(value)

        except Exception:
            return None

    def get_status(self):
        """
        Return Aspen's current CXS case status.
        """

        self.ensure_connected()

        try:
            return str(
                self.case.Status
            )

        except Exception:
            return "UNKNOWN"

    # ========================================================================
    # SOLVER CONTROL
    # ========================================================================

    def reinitialise(
        self,
        run_id="REINIT",
    ):
        """
        Reinitialise the Aspen solver.
        """

        self.ensure_connected()

        print(
            f"  [{run_id}] "
            "Reinitialising simulation..."
        )

        try:
            self.case.Solver.Initialize()

            return True

        except Exception as error:
            print(
                f"  [{run_id}] "
                f"⚠️ Reinitialisation failed: "
                f"{error}"
            )

            return False

    def run_solver(self):
        """
        Start the Aspen solver.
        """

        self.ensure_connected()

        self.case.Solver.Run()

    # ========================================================================
    # COLUMN HELPERS
    # ========================================================================

    def set_stage_and_link(
        self,
        stage_key,
        link_key,
        value,
    ):
        """
        Set a column stage count and its linked tray field.
        """

        self.set_value(
            INPUT_PATHS[stage_key],
            value,
        )

        if link_key in INPUT_PATHS:
            self.set_value(
                INPUT_PATHS[link_key],
                value,
            )

    # ========================================================================
    # INPUT APPLICATION
    # ========================================================================

    def apply_inputs(
        self,
        sample,
    ):
        """
        Apply one complete input sample to Aspen.
        """

        self.ensure_connected()

        clean_sample = (
            sanitise_sample_feed_stages(
                sample
            )
        )

        # Reactor
        self.set_value(
            INPUT_PATHS["reactor_temp"],
            clean_sample["reactor_temp"],
        )

        self.set_value(
            INPUT_PATHS["reactor_restime"],
            clean_sample["reactor_restime"],
        )

        # Methanol recovery column
        self.set_stage_and_link(
            "meohcol_stages",
            "meohcol_stages_lnk",
            clean_sample["meohcol_stages"],
        )

        self.set_value(
            INPUT_PATHS["meohcol_rr"],
            clean_sample["meohcol_rr"],
        )

        self.set_value(
            INPUT_PATHS["meohcol_dist"],
            clean_sample["meohcol_dist"],
        )

        self.set_value(
            INPUT_PATHS[
                "meohcol_feed_stage"
            ],
            clean_sample[
                "meohcol_feed_stage"
            ],
        )

        # Wash column
        self.set_value(
            INPUT_PATHS["washcol_stages"],
            clean_sample["washcol_stages"],
        )

        # Ester column
        self.set_value(
            INPUT_PATHS["estcol_stages"],
            clean_sample["estcol_stages"],
        )

        self.set_value(
            INPUT_PATHS["estcol_rr"],
            clean_sample["estcol_rr"],
        )

        self.set_value(
            INPUT_PATHS["estcol_bottom"],
            clean_sample["estcol_bottom"],
        )

        self.set_value(
            INPUT_PATHS[
                "estcol_feed_stage"
            ],
            clean_sample[
                "estcol_feed_stage"
            ],
        )

        # Neutralisation
        self.set_value(
            INPUT_PATHS["neutr_temp"],
            clean_sample["neutr_temp"],
        )

        # Glycerol column
        self.set_stage_and_link(
            "glycrcol_stages",
            "glycrcol_stages_lnk",
            clean_sample["glycrcol_stages"],
        )

        self.set_value(
            INPUT_PATHS["glycrcol_rr"],
            clean_sample["glycrcol_rr"],
        )

        self.set_value(
            INPUT_PATHS["glycrcol_bottom"],
            clean_sample["glycrcol_bottom"],
        )

        self.set_value(
            INPUT_PATHS[
                "glycrcol_feed_stage"
            ],
            clean_sample[
                "glycrcol_feed_stage"
            ],
        )

        # Heat exchangers
        self.set_value(
            INPUT_PATHS["hx1_temp"],
            clean_sample["hx1_temp"],
        )

        self.set_value(
            INPUT_PATHS["b2_temp"],
            clean_sample["b2_temp"],
        )

        self.set_value(
            INPUT_PATHS["hx2_temp"],
            clean_sample["hx2_temp"],
        )

        return clean_sample

    def apply_baseline(self):
        """
        Apply the baseline process inputs.
        """

        return self.apply_inputs(
            dict(BASELINE_INPUTS)
        )

    # ========================================================================
    # OUTPUT EXTRACTION
    # ========================================================================

    def get_process_outputs(self):
        """
        Read process and equipment-sizing outputs.
        """

        return {
            name: self.get_value(path)
            for name, path
            in OUTPUT_PATHS.items()
        }

    def get_aspen_economic_outputs(self):
        """
        Read Aspen economic summary outputs.
        """

        return {
            name: self.get_value(path)
            for name, path
            in ASPEN_ECON_PATHS.items()
        }

    def get_all_outputs(self):
        """
        Read process, sizing and economic outputs.
        """

        outputs = (
            self.get_process_outputs()
        )

        outputs.update(
            self.get_aspen_economic_outputs()
        )

        return outputs

    # ========================================================================
    # SIZING OUTPUT CHECK
    # ========================================================================

    def get_sizing_outputs(self):
        """
        Read the key equipment-sizing results.

        Missing keys in OUTPUT_PATHS are skipped.
        """

        sizing_keys = [
            # Column masses
            "mass_glycrcol_lbs",
            "mass_estcol_lbs",
            "mass_meohcol_lbs",
            "mass_washcol_lbs",

            # Column diameters
            "diam_glycrcol_m",
            "diam_estcol_m",
            "diam_meohcol_m",
            "diam_washcol_m",

            # Condenser areas
            "area_cond_glycrcol",
            "area_cond_estcol",
            "area_cond_meohcol",

            # Heat exchanger areas
            "area_hx1",
            "area_hx2",
            "area_b2",

            # Reboiler areas
            "area_reb_glycrcol",
            "area_reb_estcol",
            "area_reb_meohcol",

            # Reflux drum and vessel volumes
            "vol_rd_glycrcol_L",
            "vol_rd_estcol_L",
            "vol_rd_meohcol_L",
            "vol_filter_L",
            "vol_neutr_L",
            "vol_reactor_L",

            # Pump design flows
            "flow_pump1_m3hr",
            "flow_pump2_m3hr",
            "flow_pump3_m3hr",
        ]

        sizing_outputs = {}

        for key in sizing_keys:
            path = OUTPUT_PATHS.get(key)

            if path is None:
                continue

            sizing_outputs[key] = (
                self.get_value(path)
            )

        return sizing_outputs

    @staticmethod
    def count_readable_values(
        values,
    ):
        """
        Count non-None values in a dictionary.
        """

        return sum(
            value is not None
            for value in values.values()
        )

    # ========================================================================
    # WAIT FOR MAIN SIMULATION
    # ========================================================================

    def wait_for_simulation(
        self,
        run_id,
        timeout=TIMEOUT_SIM,
    ):
        """
        Wait for the main Aspen simulation to finish.
        """

        self.ensure_connected()

        elapsed = 0.0
        last_status = ""

        while elapsed < timeout:
            status = self.get_status()

            if status != last_status:
                print(
                    f"  [{run_id}] "
                    f"{elapsed:>6.1f}s  "
                    f"{status}"
                )

                last_status = status

            status_upper = (
                status.upper()
            )

            if (
                "RESULTS AVAILABLE"
                in status_upper
            ):
                simulation_ok = (
                    "ERROR"
                    not in status_upper
                )

                return (
                    status,
                    simulation_ok,
                )

            if "ERRORS" in status_upper:
                return (
                    status,
                    False,
                )

            time.sleep(
                POLL_INTERVAL
            )

            elapsed += (
                POLL_INTERVAL
            )

        final_status = (
            self.get_status()
        )

        print(
            f"  [{run_id}] "
            f"Simulation timeout after "
            f"{timeout}s. "
            f"Last status: {final_status}"
        )

        return (
            f"TIMEOUT ({final_status})",
            False,
        )

    # ========================================================================
    # WAIT FOR AUTOMATIC ASPEN ECONOMICS
    # ========================================================================

    def wait_for_economics(
        self,
        run_id,
        timeout=TIMEOUT_ECON,
        minimum_readable_values=5,
    ):
        """
        Wait for Aspen's automatic sizing and costing calculation.

        Aspen's CXS case status may not expose the temporary
        'Costing: Evaluated' message visible in the Aspen interface.

        Therefore this method deliberately waits for the full configured
        economics timeout. At the end of that period, it reads the current
        sizing outputs.

        The sample is accepted if at least `minimum_readable_values` sizing
        outputs can be read.

        Returns
        -------
        tuple
            status, economics_ok, sizing_outputs, detection_method
        """

        self.ensure_connected()

        print(
            f"  [{run_id}] "
            "Main results are available."
        )

        print(
            f"  [{run_id}] "
            f"Waiting {timeout:.1f}s for Aspen's "
            "automatic sizing and costing..."
        )

        elapsed = 0.0
        last_status = ""

        while elapsed < timeout:
            status = self.get_status()

            if status != last_status:
                print(
                    f"  [{run_id}] economics "
                    f"{elapsed:>6.1f}s  "
                    f"{status}"
                )

                last_status = status

            remaining = max(
                timeout - elapsed,
                0.0,
            )

            print(
                f"  [{run_id}] "
                f"Economics wait remaining: "
                f"{remaining:.1f}s",
                end="\r",
                flush=True,
            )

            sleep_time = min(
                POLL_INTERVAL,
                remaining,
            )

            if sleep_time <= 0:
                break

            time.sleep(
                sleep_time
            )

            elapsed += (
                sleep_time
            )

        print()

        final_status = (
            self.get_status()
        )

        sizing_outputs = (
            self.get_sizing_outputs()
        )

        readable_count = (
            self.count_readable_values(
                sizing_outputs
            )
        )

        total_count = len(
            sizing_outputs
        )

        print(
            f"  [{run_id}] "
            f"Economics wait completed."
        )

        print(
            f"  [{run_id}] "
            f"Readable sizing values: "
            f"{readable_count}/{total_count}"
        )

        economics_ok = (
            readable_count
            >= minimum_readable_values
        )

        if economics_ok:
            print(
                f"  [{run_id}] "
                "Sizing outputs accepted after "
                "the full economics wait ✅"
            )

            return (
                final_status,
                True,
                sizing_outputs,
                "fixed_timeout",
            )

        print(
            f"  [{run_id}] "
            "❌ Too few sizing values were readable "
            "after the economics wait."
        )

        return (
            (
                "ECON_OUTPUTS_UNAVAILABLE "
                f"({final_status})"
            ),
            False,
            sizing_outputs,
            "fixed_timeout_failed",
        )

    # ========================================================================
    # BASELINE TEST
    # ========================================================================

    def run_baseline_test(self):
        """
        Run the baseline simulation before sampling starts.
        """

        print()
        print("=" * 60)
        print("STARTUP BASE CASE TEST")
        print("=" * 60)

        self.reinitialise(
            "BASETEST"
        )

        self.apply_baseline()

        try:
            self.run_solver()

        except Exception as error:
            print(
                "  [BASETEST] "
                f"❌ Solver.Run() failed: "
                f"{error}"
            )

            return False

        (
            simulation_status,
            simulation_ok,
        ) = self.wait_for_simulation(
            "BASETEST",
            timeout=TIMEOUT_SIM,
        )

        if not simulation_ok:
            print(
                "  [BASETEST] "
                f"❌ Simulation failed: "
                f"{simulation_status}"
            )

            return False

        print(
            "  [BASETEST] "
            "✅ Main simulation converged"
        )

        (
            economics_status,
            economics_ok,
            sizing_outputs,
            economics_detection_method,
        ) = self.wait_for_economics(
            "BASETEST",
            timeout=TIMEOUT_ECON,
        )

        if not economics_ok:
            print(
                "  [BASETEST] "
                f"❌ Sizing outputs unavailable: "
                f"{economics_status}"
            )

            return False

        outputs = (
            self.get_all_outputs()
        )

        print(
            "  [BASETEST] "
            "Economics detection method:",
            economics_detection_method,
        )

        print(
            "  [BASETEST] "
            "REACOUT temperature:",
            outputs.get(
                "reacout_temp_K"
            ),
        )

        print(
            "  [BASETEST] "
            "FAME flow:",
            outputs.get(
                "fame_total_kgs"
            ),
        )

        print(
            "  [BASETEST] "
            "Glycerol purity:",
            outputs.get(
                "glycerol_purity"
            ),
        )

        print(
            "  [BASETEST] "
            "HX1 area:",
            outputs.get(
                "area_hx1"
            ),
        )

        print(
            "  [BASETEST] "
            "HX2 area:",
            outputs.get(
                "area_hx2"
            ),
        )

        print(
            "  [BASETEST] "
            "B2 area:",
            outputs.get(
                "area_b2"
            ),
        )

        print(
            "  [BASETEST] "
            "Economics status:",
            economics_status,
        )

        print("=" * 60)
        print()

        return True