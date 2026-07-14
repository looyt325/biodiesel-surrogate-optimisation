"""
Data loading and validation utilities.
"""

import numpy as np
import pandas as pd

from sklearn.model_selection import train_test_split

from .config import (
    INPUT_COLUMNS,
    OUTPUT_COLUMNS,
    TEST_SIZE,
    RANDOM_SEED,
)


def load_sampling_data(
    excel_path,
):
    """
    Load successful Aspen sampling results.

    Parameters
    ----------
    excel_path : str or pathlib.Path
        Path to the sampling workbook.

    Returns
    -------
    pandas.DataFrame
        Clean data containing model inputs and outputs.
    """

    required_columns = (
        INPUT_COLUMNS
        + OUTPUT_COLUMNS
    )

    try:
        dataframe = pd.read_excel(
            excel_path,
            sheet_name="SUCCESS",
            usecols=required_columns,
        )

    except ValueError as error:
        raise ValueError(
            "Could not read the required columns from "
            f"{excel_path}. Check that the workbook contains "
            "a SUCCESS sheet and that all neural-network "
            "input/output columns are present."
        ) from error

    original_rows = len(
        dataframe
    )

    for column in required_columns:
        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

    dataframe = dataframe.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    dataframe = dataframe.dropna(
        subset=required_columns
    )

    dataframe = dataframe.drop_duplicates(
        subset=required_columns
    )

    dataframe = dataframe.reset_index(
        drop=True
    )

    removed_rows = (
        original_rows
        - len(dataframe)
    )

    if len(dataframe) < 20:
        raise ValueError(
            "Too few valid samples remain after cleaning. "
            f"Only {len(dataframe)} valid rows were found."
        )

    print(
        f"Loaded rows:          {original_rows}"
    )

    print(
        f"Removed rows:         {removed_rows}"
    )

    print(
        f"Usable rows:          {len(dataframe)}"
    )

    return dataframe


def split_development_test(
    dataframe,
):
    """
    Create a fixed development/test split.

    Cross-validation is performed only on the development set.
    The test set remains untouched until the final architecture is selected.
    """

    x = dataframe[
        INPUT_COLUMNS
    ].to_numpy(
        dtype=np.float64
    )

    y = dataframe[
        OUTPUT_COLUMNS
    ].to_numpy(
        dtype=np.float64
    )

    (
        x_development,
        x_test,
        y_development,
        y_test,
    ) = train_test_split(
        x,
        y,
        test_size=TEST_SIZE,
        random_state=RANDOM_SEED,
        shuffle=True,
    )

    print(
        f"Development samples:  {len(x_development)}"
    )

    print(
        f"Final test samples:   {len(x_test)}"
    )

    return (
        x_development,
        x_test,
        y_development,
        y_test,
    )