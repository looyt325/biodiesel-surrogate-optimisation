"""
Post-training inference and test-set analysis.
"""

from pathlib import Path

import joblib
import keras
import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

from .config import (
    INPUT_COLUMNS,
    OUTPUT_COLUMNS,
    NN_RESULTS_ROOT,
)


def load_surrogate(
    sampling_method,
):
    """
    Load a trained model and its input/output scalers.
    """

    method = str(
        sampling_method
    ).strip().lower()

    model_directory = (
        NN_RESULTS_ROOT
        / method
    )

    model = keras.models.load_model(
        model_directory
        / "biodiesel_surrogate.keras"
    )

    x_scaler = joblib.load(
        model_directory
        / "x_scaler.joblib"
    )

    y_scaler = joblib.load(
        model_directory
        / "y_scaler.joblib"
    )

    return (
        model,
        x_scaler,
        y_scaler,
    )


def predict_dataframe(
    dataframe,
    sampling_method,
):
    """
    Predict all surrogate outputs for a dataframe of process inputs.
    """

    missing_columns = [
        column
        for column in INPUT_COLUMNS
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing input columns: "
            + ", ".join(
                missing_columns
            )
        )

    model, x_scaler, y_scaler = (
        load_surrogate(
            sampling_method
        )
    )

    x_original = dataframe[
        INPUT_COLUMNS
    ].to_numpy(
        dtype=float
    )

    x_scaled = x_scaler.transform(
        x_original
    )

    y_predicted_scaled = model.predict(
        x_scaled,
        verbose=0,
    )

    y_predicted = (
        y_scaler.inverse_transform(
            y_predicted_scaled
        )
    )

    prediction_dataframe = (
        dataframe.copy()
    )

    for output_index, output_name in enumerate(
        OUTPUT_COLUMNS
    ):
        prediction_dataframe[
            f"predicted_{output_name}"
        ] = y_predicted[
            :,
            output_index
        ]

    return prediction_dataframe


def calculate_detailed_metrics(
    prediction_file,
):
    """
    Calculate detailed metrics from saved final-test predictions.
    """

    predictions = pd.read_csv(
        prediction_file
    )

    rows = []

    for output_name in OUTPUT_COLUMNS:
        actual = predictions[
            f"actual_{output_name}"
        ].to_numpy(
            dtype=float
        )

        predicted = predictions[
            f"predicted_{output_name}"
        ].to_numpy(
            dtype=float
        )

        residual = (
            actual
            - predicted
        )

        mse = mean_squared_error(
            actual,
            predicted,
        )

        rmse = np.sqrt(
            mse
        )

        mae = mean_absolute_error(
            actual,
            predicted,
        )

        output_range = (
            np.max(actual)
            - np.min(actual)
        )

        mean_absolute_actual = (
            np.mean(
                np.abs(actual)
            )
        )

        nrmse_range = (
            rmse / output_range
            if output_range > 0
            else np.nan
        )

        relative_mae = (
            mae / mean_absolute_actual
            if mean_absolute_actual > 0
            else np.nan
        )

        rows.append({
            "output":
                output_name,

            "mse":
                mse,

            "rmse":
                rmse,

            "mae":
                mae,

            "r2":
                r2_score(
                    actual,
                    predicted,
                ),

            "nrmse_range":
                nrmse_range,

            "relative_mae":
                relative_mae,

            "mean_residual_bias":
                np.mean(
                    residual
                ),

            "maximum_absolute_error":
                np.max(
                    np.abs(residual)
                ),

            "actual_minimum":
                np.min(actual),

            "actual_maximum":
                np.max(actual),
        })

    return pd.DataFrame(
        rows
    )


def analyse_saved_test_predictions(
    sampling_method,
):
    """
    Analyse and save detailed metrics for one sampling method.
    """

    method = str(
        sampling_method
    ).strip().lower()

    result_directory = (
        NN_RESULTS_ROOT
        / method
    )

    prediction_file = (
        result_directory
        / "final_test_predictions.csv"
    )

    metrics = calculate_detailed_metrics(
        prediction_file
    )

    metrics.to_csv(
        result_directory
        / "detailed_test_metrics.csv",
        index=False,
    )

    print()
    print(
        f"DETAILED TEST METRICS: "
        f"{method.upper()}"
    )

    print(
        metrics.to_string(
            index=False
        )
    )

def extract_worst_predictions(
    sampling_method,
    number_of_cases=10,
):
    """
    Save the largest test prediction errors for each output.
    """

    method = str(
        sampling_method
    ).strip().lower()

    result_directory = (
        NN_RESULTS_ROOT
        / method
    )

    predictions = pd.read_csv(
        result_directory
        / "final_test_predictions.csv"
    )

    for output_name in OUTPUT_COLUMNS:
        actual_column = (
            f"actual_{output_name}"
        )

        predicted_column = (
            f"predicted_{output_name}"
        )

        error_column = (
            f"absolute_error_{output_name}"
        )

        predictions[
            error_column
        ] = np.abs(
            predictions[actual_column]
            - predictions[predicted_column]
        )

        worst_cases = (
            predictions
            .sort_values(
                error_column,
                ascending=False,
            )
            .head(
                number_of_cases
            )
        )

        worst_cases.to_csv(
            result_directory
            / f"worst_cases_{output_name}.csv",
            index=False,
        )


    return metrics