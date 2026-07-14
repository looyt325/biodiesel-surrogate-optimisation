"""
Shared output utilities for all biodiesel sampling methods.
"""

from .excel_writer import (
    ExcelResultWriter,
    build_input_row,
    add_outputs_to_row,
    add_tac_to_row,
    add_runtime_to_row,
    TRACE_COLUMN_NAMES,
    INPUT_COLUMN_NAMES,
    OUTPUT_COLUMN_NAMES,
    TAC_COLUMN_NAMES,
    HARDWARE_COLUMN_NAMES,
    COMPUTATIONAL_COLUMN_NAMES,
    SUCCESS_FIELDNAMES,
    FAILED_FIELDNAMES,
)

from .runtime_logger import (
    RuntimeLogger,
    get_hardware_info,
    find_aspen_processes,
)


__all__ = [
    "ExcelResultWriter",
    "build_input_row",
    "add_outputs_to_row",
    "add_tac_to_row",
    "add_runtime_to_row",
    "RuntimeLogger",
    "get_hardware_info",
    "find_aspen_processes",
    "TRACE_COLUMN_NAMES",
    "INPUT_COLUMN_NAMES",
    "OUTPUT_COLUMN_NAMES",
    "TAC_COLUMN_NAMES",
    "HARDWARE_COLUMN_NAMES",
    "COMPUTATIONAL_COLUMN_NAMES",
    "SUCCESS_FIELDNAMES",
    "FAILED_FIELDNAMES",
]