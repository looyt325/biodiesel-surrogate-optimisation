"""
Complete neural-network surrogate experiment.

This module:

1. Loads and cleans Aspen sampling data.
2. Creates a development/test split.
3. Performs coarse and fine cross-validation grid searches.
4. Selects the best architecture and epoch count.
5. Trains the final neural network.
6. Evaluates it on the untouched test set.
7. Saves test inputs, actual outputs, predictions and residuals.
8. Saves the trained model, scalers, metrics and figures.
"""

import json

import joblib
import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

from sklearn.model_selection import (
    train_test_split,
)

from sklearn.preprocessing import (
    StandardScaler,
)

from .config import (
    INPUT_COLUMNS,
    OUTPUT_COLUMNS,
    RANDOM_SEED,
    BATCH_SIZE,
    NN_RESULTS_ROOT,
)

from .data import (
    load_sampling_data,
    split_development_test,
)

from .model import (
    build_model,
)

from .grid_search import (
    architecture_name,
    get_coarse_architectures,
    get_fine_architectures,
    run_grid_search,
    select_best_configuration,
)

from .plotting import (
    plot_one_layer_results,
    plot_two_layer_heatmap,
    plot_epoch_comparison,
    plot_parity_plots,
    plot_residuals,
    plot_training_history,
)


# ============================================================================
# TEST METRICS
# ============================================================================

def calculate_test_metrics(
    y_actual,
    y_predicted,
):
    """
    Calculate original-unit test metrics for each output.

    Parameters
    ----------
    y_actual : numpy.ndarray
        Actual output values.

    y_predicted : numpy.ndarray
        Neural-network predictions in original units.

    Returns
    -------
    pandas.DataFrame
        MSE, RMSE, MAE, R², normalised RMSE, bias and maximum error.
    """

    rows = []

    for output_index, output_name in enumerate(
        OUTPUT_COLUMNS
    ):
        actual = y_actual[
            :,
            output_index,
        ]

        predicted = y_predicted[
            :,
            output_index,
        ]

        residual = (
            actual
            - predicted
        )

        mse = mean_squared_error(
            actual,
            predicted,
        )

        rmse = float(
            np.sqrt(mse)
        )

        mae = mean_absolute_error(
            actual,
            predicted,
        )

        r2 = r2_score(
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

        normalised_rmse = (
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
                float(mse),

            "rmse":
                float(rmse),

            "mae":
                float(mae),

            "r2":
                float(r2),

            "nrmse_range":
                float(normalised_rmse),

            "relative_mae":
                float(relative_mae),

            "mean_residual_bias":
                float(
                    np.mean(residual)
                ),

            "maximum_absolute_error":
                float(
                    np.max(
                        np.abs(residual)
                    )
                ),

            "actual_minimum":
                float(
                    np.min(actual)
                ),

            "actual_maximum":
                float(
                    np.max(actual)
                ),
        })

    return pd.DataFrame(
        rows
    )


# ============================================================================
# WORST-PREDICTION ANALYSIS
# ============================================================================

def save_worst_predictions(
    predictions,
    output_directory,
    number_of_cases=10,
):
    """
    Save the test cases with the largest absolute prediction errors.

    One CSV file is produced for each output.

    The saved rows include:

    - all original neural-network inputs;
    - actual output value;
    - predicted output value;
    - residual;
    - absolute error;
    - percentage error where defined.
    """

    for output_name in OUTPUT_COLUMNS:
        actual_column = (
            f"actual_{output_name}"
        )

        predicted_column = (
            f"predicted_{output_name}"
        )

        residual_column = (
            f"residual_{output_name}"
        )

        absolute_error_column = (
            f"absolute_error_{output_name}"
        )

        percentage_error_column = (
            f"percentage_error_{output_name}"
        )

        analysis_dataframe = (
            predictions.copy()
        )

        analysis_dataframe[
            absolute_error_column
        ] = np.abs(
            analysis_dataframe[
                residual_column
            ]
        )

        actual_values = (
            analysis_dataframe[
                actual_column
            ].to_numpy(
                dtype=float
            )
        )

        absolute_errors = (
            analysis_dataframe[
                absolute_error_column
            ].to_numpy(
                dtype=float
            )
        )

        percentage_errors = np.full(
            shape=len(
                analysis_dataframe
            ),
            fill_value=np.nan,
            dtype=float,
        )

        nonzero_mask = (
            np.abs(actual_values)
            > 1e-12
        )

        percentage_errors[
            nonzero_mask
        ] = (
            absolute_errors[
                nonzero_mask
            ]
            / np.abs(
                actual_values[
                    nonzero_mask
                ]
            )
            * 100.0
        )

        analysis_dataframe[
            percentage_error_column
        ] = percentage_errors

        display_columns = (
            INPUT_COLUMNS
            + [
                actual_column,
                predicted_column,
                residual_column,
                absolute_error_column,
                percentage_error_column,
            ]
        )

        worst_cases = (
            analysis_dataframe[
                display_columns
            ]
            .sort_values(
                by=absolute_error_column,
                ascending=False,
            )
            .head(
                number_of_cases
            )
            .reset_index(
                drop=True
            )
        )

        worst_cases.to_csv(
            output_directory
            / (
                "worst_cases_"
                f"{output_name}.csv"
            ),
            index=False,
        )


# ============================================================================
# MAIN EXPERIMENT
# ============================================================================

def run_nn_experiment(
    *,
    sampling_method,
    excel_path,
):
    """
    Run the complete neural-network experiment for one sampling method.

    Parameters
    ----------
    sampling_method : str
        Either 'random' or 'lhs'.

    excel_path : str or pathlib.Path
        Path to the relevant Aspen sampling workbook.

    Returns
    -------
    dict
        Selected configuration, test metrics and output directory.
    """

    clean_method = (
        str(sampling_method)
        .strip()
        .lower()
    )

    if clean_method not in {
        "random",
        "lhs",
    }:
        raise ValueError(
            "sampling_method must be either "
            "'random' or 'lhs'."
        )

    output_directory = (
        NN_RESULTS_ROOT
        / clean_method
    )

    plots_directory = (
        output_directory
        / "plots"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    plots_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    print()
    print("=" * 80)

    print(
        "NEURAL-NETWORK EXPERIMENT: "
        f"{clean_method.upper()}"
    )

    print("=" * 80)

    # ========================================================================
    # LOAD AND CLEAN DATA
    # ========================================================================

    dataframe = load_sampling_data(
        excel_path
    )

    dataframe.to_csv(
        output_directory
        / "cleaned_dataset.csv",
        index=False,
    )

    (
        x_development,
        x_test,
        y_development,
        y_test,
    ) = split_development_test(
        dataframe
    )

    # ========================================================================
    # COARSE GRID SEARCH
    # ========================================================================

    coarse_architectures = (
        get_coarse_architectures()
    )

    coarse_results = (
        run_grid_search(
            x=x_development,
            y=y_development,
            architectures=coarse_architectures,
            stage_name="coarse",
            output_directory=output_directory,
        )
    )

    coarse_best = (
        select_best_configuration(
            coarse_results
        )
    )

    print()
    print(
        "Best coarse architecture:",
        coarse_best,
    )

    # ========================================================================
    # FINE GRID SEARCH
    # ========================================================================

    fine_architectures = (
        get_fine_architectures(
            coarse_best[
                "hidden_layers"
            ]
        )
    )

    fine_results = (
        run_grid_search(
            x=x_development,
            y=y_development,
            architectures=fine_architectures,
            stage_name="fine",
            output_directory=output_directory,
        )
    )

    combined_results = pd.concat(
        [
            coarse_results,
            fine_results,
        ],
        ignore_index=True,
    )

    combined_results = (
        combined_results
        .drop_duplicates(
            subset=[
                "architecture",
                "epochs",
            ],
            keep="last",
        )
        .sort_values(
            by=[
                "mean_cv_mse",
                "std_cv_mse",
                "hidden_layer_count",
                "nodes_layer_1",
                "nodes_layer_2",
                "epochs",
            ],
            ascending=True,
        )
        .reset_index(
            drop=True
        )
    )

    combined_results.to_csv(
        output_directory
        / "all_grid_results.csv",
        index=False,
    )

    best_configuration = (
        select_best_configuration(
            combined_results
        )
    )

    best_hidden_layers = (
        best_configuration[
            "hidden_layers"
        ]
    )

    best_epochs = (
        best_configuration[
            "epochs"
        ]
    )

    best_architecture_text = (
        architecture_name(
            best_hidden_layers
        )
    )

    print()
    print("=" * 80)
    print("SELECTED CONFIGURATION")
    print("=" * 80)

    print(
        "Hidden layers:       ",
        best_hidden_layers,
    )

    print(
        "Epochs:              ",
        best_epochs,
    )

    print(
        "Mean CV MSE:         ",
        best_configuration[
            "mean_cv_mse"
        ],
    )

    print(
        "CV MSE std. dev.:    ",
        best_configuration[
            "std_cv_mse"
        ],
    )

    # ========================================================================
    # FIT FINAL SCALERS
    # ========================================================================

    x_scaler = StandardScaler()
    y_scaler = StandardScaler()

    x_development_scaled = (
        x_scaler.fit_transform(
            x_development
        )
    )

    x_test_scaled = (
        x_scaler.transform(
            x_test
        )
    )

    y_development_scaled = (
        y_scaler.fit_transform(
            y_development
        )
    )

    # ========================================================================
    # DIAGNOSTIC TRAINING HISTORY
    # ========================================================================

    (
        x_history_train,
        x_history_validation,
        y_history_train,
        y_history_validation,
    ) = train_test_split(
        x_development_scaled,
        y_development_scaled,
        test_size=0.20,
        random_state=RANDOM_SEED,
        shuffle=True,
    )

    diagnostic_model = build_model(
        input_dimension=len(
            INPUT_COLUMNS
        ),
        output_dimension=len(
            OUTPUT_COLUMNS
        ),
        hidden_layers=best_hidden_layers,
        seed=RANDOM_SEED,
    )

    diagnostic_history = (
        diagnostic_model.fit(
            x_history_train,
            y_history_train,
            validation_data=(
                x_history_validation,
                y_history_validation,
            ),
            epochs=best_epochs,
            batch_size=BATCH_SIZE,
            shuffle=True,
            verbose=1,
        )
    )

    plot_training_history(
        diagnostic_history,
        plots_directory
        / "training_history.png",
    )

    # ========================================================================
    # FINAL MODEL TRAINING
    # ========================================================================

    final_model = build_model(
        input_dimension=len(
            INPUT_COLUMNS
        ),
        output_dimension=len(
            OUTPUT_COLUMNS
        ),
        hidden_layers=best_hidden_layers,
        seed=RANDOM_SEED,
    )

    final_model.fit(
        x_development_scaled,
        y_development_scaled,
        epochs=best_epochs,
        batch_size=BATCH_SIZE,
        shuffle=True,
        verbose=1,
    )

    # ========================================================================
    # FINAL TEST PREDICTIONS
    # ========================================================================

    y_test_predicted_scaled = (
        final_model.predict(
            x_test_scaled,
            verbose=0,
        )
    )

    y_test_predicted = (
        y_scaler.inverse_transform(
            y_test_predicted_scaled
        )
    )

    test_metrics = (
        calculate_test_metrics(
            y_test,
            y_test_predicted,
        )
    )

    test_metrics.to_csv(
        output_directory
        / "final_test_metrics.csv",
        index=False,
    )

    # ========================================================================
    # SAVE TEST INPUTS, ACTUAL VALUES AND PREDICTIONS
    # ========================================================================

    predictions = pd.DataFrame(
        x_test,
        columns=INPUT_COLUMNS,
    )

    predictions.insert(
        0,
        "test_case_id",
        np.arange(
            1,
            len(predictions) + 1,
        ),
    )

    for output_index, output_name in enumerate(
        OUTPUT_COLUMNS
    ):
        actual_values = (
            y_test[
                :,
                output_index,
            ]
        )

        predicted_values = (
            y_test_predicted[
                :,
                output_index,
            ]
        )

        residual_values = (
            actual_values
            - predicted_values
        )

        predictions[
            f"actual_{output_name}"
        ] = actual_values

        predictions[
            f"predicted_{output_name}"
        ] = predicted_values

        predictions[
            f"residual_{output_name}"
        ] = residual_values

        predictions[
            f"absolute_error_{output_name}"
        ] = np.abs(
            residual_values
        )

    predictions.to_csv(
        output_directory
        / "final_test_predictions.csv",
        index=False,
    )

    save_worst_predictions(
        predictions=predictions,
        output_directory=output_directory,
        number_of_cases=10,
    )

    # ========================================================================
    # SAVE MODEL AND SCALERS
    # ========================================================================

    final_model.save(
        output_directory
        / "biodiesel_surrogate.keras"
    )

    joblib.dump(
        x_scaler,
        output_directory
        / "x_scaler.joblib",
    )

    joblib.dump(
        y_scaler,
        output_directory
        / "y_scaler.joblib",
    )

    metadata = {
        "sampling_method":
            clean_method,

        "data_file":
            str(excel_path),

        "total_clean_samples":
            int(
                len(dataframe)
            ),

        "development_samples":
            int(
                len(x_development)
            ),

        "test_samples":
            int(
                len(x_test)
            ),

        "input_columns":
            INPUT_COLUMNS,

        "output_columns":
            OUTPUT_COLUMNS,

        "hidden_layers":
            list(
                best_hidden_layers
            ),

        "epochs":
            int(
                best_epochs
            ),

        "mean_cv_mse":
            float(
                best_configuration[
                    "mean_cv_mse"
                ]
            ),

        "std_cv_mse":
            float(
                best_configuration[
                    "std_cv_mse"
                ]
            ),

        "random_seed":
            RANDOM_SEED,
    }

    with open(
        output_directory
        / "model_metadata.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            metadata,
            file,
            indent=4,
        )

    # ========================================================================
    # PLOTS
    # ========================================================================

    plot_one_layer_results(
        combined_results,
        plots_directory
        / "one_layer_grid_search.png",
    )

    plot_two_layer_heatmap(
        combined_results,
        plots_directory
        / "two_layer_grid_search_heatmap.png",
    )

    plot_epoch_comparison(
        combined_results,
        best_architecture_text,
        plots_directory
        / "selected_architecture_epochs.png",
    )

    plot_parity_plots(
        y_test,
        y_test_predicted,
        OUTPUT_COLUMNS,
        plots_directory,
    )

    plot_residuals(
        y_test,
        y_test_predicted,
        OUTPUT_COLUMNS,
        plots_directory,
    )

    # ========================================================================
    # FINAL TERMINAL SUMMARY
    # ========================================================================

    print()
    print("=" * 80)
    print("FINAL TEST METRICS")
    print("=" * 80)

    print(
        test_metrics.to_string(
            index=False
        )
    )

    print()
    print(
        "Model saved to:",
        output_directory
        / "biodiesel_surrogate.keras",
    )

    print(
        "Test predictions saved to:",
        output_directory
        / "final_test_predictions.csv",
    )

    print(
        "Worst prediction files saved to:",
        output_directory,
    )

    print(
        "All results saved to:",
        output_directory,
    )

    return {
        "best_configuration":
            best_configuration,

        "test_metrics":
            test_metrics,

        "predictions":
            predictions,

        "output_directory":
            output_directory,
    }