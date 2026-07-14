import os
import time
import clr
import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

clr.AddReference('C:\\Program Files\\AspenTech\\AprSystem V15.0\\GUI\\Xeq\\AspenTech.AspenCxs.dll')
import AspenTech.AspenCxs as Cxs

#################### Helper Functions ##################################

def wait_aplus_status(aplus_case, timeout=90):
    elapsed = 0
    terminal_statuses = ["Results Available", "Results Available With Errors", "Errors", "Costing: Evaluated"]
    while elapsed < timeout:
        status = aplus_case.Status
        if any(s in status for s in terminal_statuses):
            return status
        time.sleep(0.5)
        elapsed += 0.5
    return f"TIMEOUT after {timeout}s"


def set_value(apcase, path, value):
    try:
        apcase.BatchSet(path, Cxs.CxsStandardAttributes.Value, float(value))
    except Exception as e:
        print(f"  ⚠️ Error setting {path}: {e}")


def get_value(apcase, path):
    try:
        return apcase.BatchGet(path, Cxs.CxsStandardAttributes.Value)
    except Exception as e:
        print(f"  ⚠️ Error reading {path}: {e}")
        return None


def compute_total_duty(output_values):
    duty_keys = [
        'reactor_net_duty_kW', 'meoh_condenser_kW', 'reboiler_meoh_kW',
        'est_condenser_kW', 'reboiler_est_kW', 'glyc_condenser_kW', 'reboiler_glyc_kW'
    ]
    total = 0
    for k in duty_keys:
        v = output_values.get(k)
        if v is not None:
            total += abs(v)
    return total


def get_outputs_and_purity(output_map):
    """Pull all outputs + compute FAME purity + total duty in one go."""
    output_values = {name: get_value(APCase, path) for name, path in output_map.items()}
    try:
        fame_sum = sum([
            output_values[k] or 0 for k in
            ['fame_methyl_o_kghr', 'fame_methyl_p_kghr', 'fame_methyl_m_kghr',
             'fame_methyl_s_kghr', 'fame_methy_li_kghr']
        ])
        fame_total = output_values['fame_total_kghr']
        fame_purity = fame_sum / fame_total if fame_total and fame_total > 0 else None
    except Exception:
        fame_purity = None
    total_duty = compute_total_duty(output_values)
    return output_values, fame_purity, total_duty


def style_row(ws, row_idx, headers, value_cols_4dp, status_col):
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=row_idx, column=col_idx)
        cell.font = body_font
        cell.border = thin_border
        if col_idx in value_cols_4dp:
            cell.alignment = Alignment(horizontal="right")
            cell.number_format = '0.0000'
        elif col_idx == status_col:
            cell.alignment = Alignment(horizontal="center")
        elif col_idx <= 7:  # label columns (mode + up to 3 var name/value pairs)
            cell.alignment = Alignment(horizontal="left")
        else:
            cell.alignment = Alignment(horizontal="right")
            cell.number_format = '#,##0.00'


def add_section_header(ws, title, n_cols):
    if ws.max_row > 1:
        ws.append([])
    ws.append([title])
    ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=n_cols)
    for c in range(1, n_cols + 1):
        ws.cell(row=ws.max_row, column=c).fill = section_fill
        ws.cell(row=ws.max_row, column=c).font = section_font

########################################################################

APCase = Cxs.CxsCase()
APCase.CaseFilePath = os.path.abspath('Biodiesel Production from Vegetable Oil.bkp')
APCase.AttachToRunningCase()
APCase.Visible = True
APCase.SuppressDialogs = True
APCase.DisplayAlerts = False
APCase.Solver.SuppressDialogs = True
APCase.Solver.Initialize()

print("Running baseline simulation (design specs assumed already freed)...")
APCase.Solver.Run()
baseline_status = wait_aplus_status(APCase, timeout=120)
print(f"Baseline status: {baseline_status}\n")

######################### Variable Definitions ##########################
# All candidate variables in one place — reused across OAT / 2D / 3D blocks.
# 'linked_path' = must change together with main path (stages <-> 3-phase tray)

VARS = {
    'reactor_temp': {
        'path': "Top.appModel.Blocks.REACTOR.Input.TEMP",
        'linked_path': None,
        'range': np.linspace(40, 80, 4),     # small test range
        'baseline': 60.0
    },
    'reactor_restime': {
        'path': "Top.appModel.Blocks.REACTOR.Input.RES_TIME",
        'linked_path': None,
        'range': np.linspace(0.5, 2.0, 4),
        'baseline': 1.0
    },
    'meohcol_rr': {
        'path': "Top.appModel.Blocks.MEOHCOL.Input.BASIS_RR",
        'linked_path': None,
        'range': np.linspace(0.5, 4.0, 4),
        'baseline': 2.0
    },
    'meohcol_dist': {
        'path': "Top.appModel.Blocks.MEOHCOL.Input.BASIS_D",
        'linked_path': None,
        'range': np.linspace(80, 180, 4),
        'baseline': 111.0
    },
    'meohcol_stages': {
        'path': "Top.appModel.Blocks.MEOHCOL.Input.NSTAGE",
        'linked_path': "Top.appModel.Blocks.MEOHCOL.Input.TRAY2.1",  # must move together
        'range': np.array([5, 7, 9, 11]),
        'baseline': 7.0
    },
    'estcol_rr': {
        'path': "Top.appModel.Blocks.ESTCOL.Input.BASIS_RR",
        'linked_path': None,
        'range': np.linspace(0.5, 3.0, 4),
        'baseline': 1.0
    },
    'estcol_bottom': {
        'path': "Top.appModel.Blocks.ESTCOL.Input.BASIS_B",
        'linked_path': None,
        'range': np.linspace(50, 200, 4),
        'baseline': 100.0
    },
    'estcol_stages': {
        'path': "Top.appModel.Blocks.ESTCOL.Input.NSTAGE",
        'linked_path': None,   # no 3-phase tray on ESTCOL per your note
        'range': np.array([4, 6, 8, 10]),
        'baseline': 6.0
    },
    'glycrcol_rr': {
        'path': "Top.appModel.Blocks.GLYCRCOL.Input.BASIS_RR",
        'linked_path': None,
        'range': np.linspace(0.5, 4.0, 4),
        'baseline': 2.0
    },
    'glycrcol_bottom': {
        'path': "Top.appModel.Blocks.GLYCRCOL.Input.BASIS_B",
        'linked_path': None,
        'range': np.linspace(50, 150, 4),
        'baseline': 103.0
    },
    'glycrcol_stages': {
        'path': "Top.appModel.Blocks.GLYCRCOL.Input.NSTAGE",
        'linked_path': "Top.appModel.Blocks.GLYCRCOL.Input.TRAY2.1",  # must move together
        'range': np.array([4, 6, 8, 10]),
        'baseline': 6.0
    },
}

def set_var(name, val):
    """Set a variable AND its linked path (e.g. stages + 3-phase tray) together."""
    v = VARS[name]
    set_value(APCase, v['path'], val)
    if v.get('linked_path'):
        set_value(APCase, v['linked_path'], val)

def reset_var(name):
    set_var(name, VARS[name]['baseline'])

def reset_all():
    for name in VARS:
        reset_var(name)
    APCase.Solver.Run()
    wait_aplus_status(APCase, timeout=60)

######################### OAT Configuration (small) #####################
# One variable at a time, 4 points each — quick screening only

oat_vars = [
    'reactor_temp', 'reactor_restime',
    'meohcol_rr', 'meohcol_dist', 'meohcol_stages',
    'estcol_rr', 'estcol_bottom', 'estcol_stages',
    'glycrcol_rr', 'glycrcol_bottom', 'glycrcol_stages',
]

######################### 2D Configuration (small) #######################
# Pairs of variables that are mechanistically linked (stage count vs RR)
# 3 x 3 = 9 runs per block — small but shows interaction trend

twod_blocks = [
    {'name': 'MEOHCOL_stages_vs_RR', 'var1': 'meohcol_stages', 'var2': 'meohcol_rr',
     'range1': np.array([5, 7, 9]), 'range2': np.linspace(1.0, 3.0, 3)},
    {'name': 'ESTCOL_stages_vs_RR', 'var1': 'estcol_stages', 'var2': 'estcol_rr',
     'range1': np.array([4, 6, 8]), 'range2': np.linspace(0.5, 2.5, 3)},
    {'name': 'GLYCRCOL_stages_vs_RR', 'var1': 'glycrcol_stages', 'var2': 'glycrcol_rr',
     'range1': np.array([4, 6, 8]), 'range2': np.linspace(1.0, 3.0, 3)},
]

######################### 3D Configuration (small) #######################
# Stages + RR + flow rate together for ONE column, 2x2x2 = 8 runs
# Keeps it manageable while showing a genuine 3-way interaction

threed_blocks = [
    {
        'name': 'MEOHCOL_3D_stages_RR_dist',
        'var1': 'meohcol_stages', 'range1': np.array([6, 9]),
        'var2': 'meohcol_rr',     'range2': np.array([1.0, 3.0]),
        'var3': 'meohcol_dist',   'range3': np.array([90, 150]),
    },
    {
        'name': 'ESTCOL_3D_stages_RR_bottom',
        'var1': 'estcol_stages', 'range1': np.array([5, 8]),
        'var2': 'estcol_rr',     'range2': np.array([0.5, 2.0]),
        'var3': 'estcol_bottom', 'range3': np.array([75, 150]),
    },
]

######################### Output Configuration ###########################

output_map = {
    'fame_total_kghr':     "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'fame_methyl_o_kghr':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-O",
    'fame_methyl_p_kghr':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-P",
    'fame_methyl_m_kghr':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-M",
    'fame_methyl_s_kghr':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHYL-S",
    'fame_methy_li_kghr':  "Top.appModel.Streams.FAME.SharedData.Substreams.MIXED.MassComponentFlows.METHY-LI",
    'glycerol_total_kghr': "Top.appModel.Streams.GLYCEROL.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'meohrec_total_kghr':  "Top.appModel.Streams.MEOHREC.SharedData.Substreams.MIXED.ResolvedMassFlow",
    'reactor_net_duty_kW': "Top.appModel.Blocks.REACTOR.Output.QNET",
    'meoh_condenser_kW':   "Top.appModel.Blocks.MEOHCOL.Output.COND_DUTY",
    'reboiler_meoh_kW':    "Top.appModel.Blocks.MEOHCOL.Output.REB_DUTY",
    'est_condenser_kW':    "Top.appModel.Blocks.ESTCOL.Output.COND_DUTY",
    'reboiler_est_kW':     "Top.appModel.Blocks.ESTCOL.Output.REB_DUTY",
    'glyc_condenser_kW':   "Top.appModel.Blocks.GLYCRCOL.Output.COND_DUTY",
    'reboiler_glyc_kW':    "Top.appModel.Blocks.GLYCRCOL.Output.REB_DUTY",
}

headers = (
    ['Mode', 'Var1 Name', 'Var1 Value', 'Var2 Name', 'Var2 Value', 'Var3 Name', 'Var3 Value'] +
    list(output_map.keys()) +
    ['FAME Purity (w/w)', 'Total Abs Duty (kW)', 'Run Status', 'Converged']
)
STATUS_COL = len(headers) - 1
VALUE_4DP_COLS = [3, 5, 7, len(headers) - 3]  # var values + purity

######################### Excel Initialization ###########################

excel_file = "biodiesel_quick_sensitivity_TEST.xlsx"
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Quick Sensitivity"
ws.append(headers)

header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
for col_idx in range(1, len(headers) + 1):
    cell = ws.cell(row=1, column=col_idx)
    cell.fill = header_fill
    cell.font = header_font
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

section_fill = PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid")
section_font = Font(name="Segoe UI", size=11, bold=True, color="1F497D")
body_font    = Font(name="Segoe UI", size=10)
thin_border  = Border(left=Side(style='thin', color='D9D9D9'), right=Side(style='thin', color='D9D9D9'),
                      top=Side(style='thin', color='D9D9D9'), bottom=Side(style='thin', color='D9D9D9'))

oat_runs   = sum(len(VARS[v]['range']) for v in oat_vars)
twod_runs  = sum(len(b['range1']) * len(b['range2']) for b in twod_blocks)
threed_runs= sum(len(b['range1']) * len(b['range2']) * len(b['range3']) for b in threed_blocks)
total_runs = oat_runs + twod_runs + threed_runs
run_count = 0

print(f"Planned runs -> OAT: {oat_runs} | 2D: {twod_runs} | 3D: {threed_runs} | TOTAL: {total_runs}\n")

######################### STAGE 1: OAT ###################################

print("=== STAGE 1: ONE-AT-A-TIME (OAT) QUICK SCREEN ===")

for var_name in oat_vars:
    v = VARS[var_name]
    add_section_header(ws, f"OAT BLOCK: {var_name.upper()}", len(headers))
    print(f"\n🚀 OAT sweep: {var_name}")

    for val in v['range']:
        run_count += 1
        print(f"  [{run_count}/{total_runs}] {var_name} = {val:.2f}", end=" ... ")

        set_var(var_name, val)

        try:
            APCase.Solver.Run()
            status = wait_aplus_status(APCase, timeout=90)
        except Exception as e:
            status = f"EXCEPTION: {e}"
            print(f"\n  ❌ Exception: {e}")

        converged = "Results Available" in status and "Error" not in status
        output_values, fame_purity, total_duty = get_outputs_and_purity(output_map)

        row_data = (
            ["OAT", var_name, float(val), "-", "-", "-", "-"] +
            [output_values[k] for k in output_map.keys()] +
            [fame_purity, total_duty, status, converged]
        )
        ws.append(row_data)
        style_row(ws, ws.max_row, headers, VALUE_4DP_COLS, STATUS_COL)

        if converged:
            print(f"✅ Purity={fame_purity if fame_purity is None else round(fame_purity,4)} | "
                  f"Total Duty={total_duty:.1f} kW")
        else:
            print(f"⚠️ Not converged | {status}")

        wb.save(excel_file)

    print(f"  🔄 Resetting {var_name} → baseline")
    reset_var(var_name)
    APCase.Solver.Run()
    wait_aplus_status(APCase, timeout=60)

######################### STAGE 2: 2D #####################################

print("\n=== STAGE 2: 2D INTERACTION SWEEPS ===")

for block in twod_blocks:
    name1, name2 = block['var1'], block['var2']
    add_section_header(ws, f"2D BLOCK: {block['name']}", len(headers))
    print(f"\n🚀 2D sweep: {name1} vs {name2}")

    for val1 in block['range1']:
        for val2 in block['range2']:
            run_count += 1
            print(f"  [{run_count}/{total_runs}] {name1}={val1}, {name2}={val2:.2f}", end=" ... ")

            set_var(name1, val1)
            set_var(name2, val2)

            try:
                APCase.Solver.Run()
                status = wait_aplus_status(APCase, timeout=90)
            except Exception as e:
                status = f"EXCEPTION: {e}"
                print(f"\n  ❌ Exception: {e}")

            converged = "Results Available" in status and "Error" not in status
            output_values, fame_purity, total_duty = get_outputs_and_purity(output_map)

            row_data = (
                ["2D", name1, float(val1), name2, float(val2), "-", "-"] +
                [output_values[k] for k in output_map.keys()] +
                [fame_purity, total_duty, status, converged]
            )
            ws.append(row_data)
            style_row(ws, ws.max_row, headers, VALUE_4DP_COLS, STATUS_COL)

            if converged:
                print(f"✅ Purity={fame_purity if fame_purity is None else round(fame_purity,4)} | "
                      f"Total Duty={total_duty:.1f} kW")
            else:
                print(f"⚠️ Not converged | {status}")

            wb.save(excel_file)

    print(f"  🔄 Resetting {name1}, {name2} → baseline")
    reset_var(name1)
    reset_var(name2)
    APCase.Solver.Run()
    wait_aplus_status(APCase, timeout=60)

######################### STAGE 3: 3D #####################################

print("\n=== STAGE 3: 3D INTERACTION SWEEPS ===")

for block in threed_blocks:
    name1, name2, name3 = block['var1'], block['var2'], block['var3']
    add_section_header(ws, f"3D BLOCK: {block['name']}", len(headers))
    print(f"\n🚀 3D sweep: {name1} x {name2} x {name3}")

    for val1 in block['range1']:
        for val2 in block['range2']:
            for val3 in block['range3']:
                run_count += 1
                print(f"  [{run_count}/{total_runs}] {name1}={val1}, {name2}={val2:.2f}, "
                      f"{name3}={val3:.1f}", end=" ... ")

                set_var(name1, val1)
                set_var(name2, val2)
                set_var(name3, val3)

                try:
                    APCase.Solver.Run()
                    status = wait_aplus_status(APCase, timeout=90)
                except Exception as e:
                    status = f"EXCEPTION: {e}"
                    print(f"\n  ❌ Exception: {e}")

                converged = "Results Available" in status and "Error" not in status
                output_values, fame_purity, total_duty = get_outputs_and_purity(output_map)

                row_data = (
                    ["3D", name1, float(val1), name2, float(val2), name3, float(val3)] +
                    [output_values[k] for k in output_map.keys()] +
                    [fame_purity, total_duty, status, converged]
                )
                ws.append(row_data)
                style_row(ws, ws.max_row, headers, VALUE_4DP_COLS, STATUS_COL)

                if converged:
                    print(f"✅ Purity={fame_purity if fame_purity is None else round(fame_purity,4)} | "
                          f"Total Duty={total_duty:.1f} kW")
                else:
                    print(f"⚠️ Not converged | {status}")

                wb.save(excel_file)

    print(f"  🔄 Resetting {name1}, {name2}, {name3} → baseline")
    reset_var(name1)
    reset_var(name2)
    reset_var(name3)
    APCase.Solver.Run()
    wait_aplus_status(APCase, timeout=60)

######################### Final Formatting ################################

for col in ws.columns:
    max_len = max((len(str(cell.value)) for cell in col if cell.value), default=10)
    col_letter = openpyxl.utils.get_column_letter(col[0].column)
    ws.column_dimensions[col_letter].width = max(max_len + 4, 14)

wb.save(excel_file)
print(f"\n{'='*65}")
print(f" ✨ QUICK SENSITIVITY COMPLETE — {run_count} total runs")
print(f"    Saved to: {excel_file}")
print(f"{'='*65}")