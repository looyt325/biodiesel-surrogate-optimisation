"""
Cross-validated neural-network architecture and epoch grid search.

The grid search evaluates:

- one or two hidden layers;
- independently varying node counts;
- several fixed epoch checkpoints;
- mean cross-validation MSE.

Each cross-validation fold is scaled independently to prevent data leakage.

The model is trained incrementally. For example, for epoch checkpoints:

    100, 200, 300, 400, 500

the network is trained for:

    100 epochs
    then 100 more
    then 100 more
    then 100 more
    then 100 more

Validation prediction is performed only at the requested checkpoints instead
of after every individual training epoch.
"""

import itertools
import time

import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_squared_error,
)

from sklearn.model_selection import (
    KFold,
)

from sklearn.preprocessing import (
    StandardScaler,
)

from .config import (
    BATCH_SIZE,
    COARSE_NODE_OPTIONS,
    EPOCH_OPTIONS,
    CV_FOLDS,
    FINE_NODE_RADIUS,
    MAX_NODES_PER_LAYER,
    RANDOM_SEED,
    USE_EXHAUSTIVE_NODE_GRID,
)

from .model import (
    build_model,
)


# ============================================================================
# ARCHITECTURE GENERATION
# ============================================================================

def generate_architectures(
    node_options,
):
    """
    Generate one- and two-hidden-layer architectures.

    Two-layer architectures may contain different numbers of nodes.
    """

    architectures = []

    for nodes in node_options:
        architectures.append(
            (
                int(nodes),
            )
        )

    for (
        first_layer_nodes,
        second_layer_nodes,
    ) in itertools.product(
        node_options,
        node_options,
    ):
        architectures.append(
            (
                int(first_layer_nodes),
                int(second_layer_nodes),
            )
        )

    return architectures


def architecture_name(
    hidden_layers,
):
    """
    Convert an architecture tuple into a readable name.
    """

    return "x".join(
        str(nodes)
        for nodes in hidden_layers
    )


def get_coarse_architectures():
    """
    Return the first-stage architecture grid.
    """

    if USE_EXHAUSTIVE_NODE_GRID:
        node_options = list(
            range(
                1,
                MAX_NODES_PER_LAYER + 1,
            )
        )

    else:
        node_options = list(
            COARSE_NODE_OPTIONS
        )

    return generate_architectures(
        node_options
    )


def get_fine_architectures(
    best_architecture,
):
    """
    Generate a finer node grid around the best coarse architecture.
    """

    layer_node_options = []

    for best_nodes in best_architecture:
        lower_bound = max(
            1,
            best_nodes - FINE_NODE_RADIUS,
        )

        upper_bound = min(
            MAX_NODES_PER_LAYER,
            best_nodes + FINE_NODE_RADIUS,
        )

        layer_node_options.append(
            list(
                range(
                    lower_bound,
                    upper_bound + 1,
                )
            )
        )

    if len(best_architecture) == 1:
        return [
            (
                nodes,
            )
            for nodes
            in layer_node_options[0]
        ]

    return [
        (
            first_nodes,
            second_nodes,
        )
        for (
            first_nodes,
            second_nodes,
        ) in itertools.product(
            layer_node_options[0],
            layer_node_options[1],
        )
    ]


# ============================================================================
# CROSS-VALIDATION
# ============================================================================

def run_architecture_cv(
    *,
    x,
    y,
    hidden_layers,
    epoch_options,
):
    """
    Evaluate one architecture using K-fold cross-validation.

    Each fold has independent input and output scalers. This prevents
    validation data from influencing scaling parameters.

    Validation MSE is calculated manually from model predictions at each
    requested epoch checkpoint.
    """

    sorted_epoch_options = sorted(
        set(
            int(epoch)
            for epoch in epoch_options
        )
    )

    kfold = KFold(
        n_splits=CV_FOLDS,
        shuffle=True,
        random_state=RANDOM_SEED,
    )

    fold_epoch_scores = {
        epoch: []
        for epoch in sorted_epoch_options
    }

    fold_checkpoint_times = {
        epoch: []
        for epoch in sorted_epoch_options
    }

    architecture_text = (
        architecture_name(
            hidden_layers
        )
    )

    for fold_number, (
        train_indices,
        validation_indices,
    ) in enumerate(
        kfold.split(x),
        start=1,
    ):
        print(
            f"        Fold "
            f"{fold_number}/{CV_FOLDS}",
            flush=True,
        )

        x_train_raw = x[
            train_indices
        ]

        x_validation_raw = x[
            validation_indices
        ]

        y_train_raw = y[
            train_indices
        ]

        y_validation_raw = y[
            validation_indices
        ]

        x_scaler = StandardScaler()
        y_scaler = StandardScaler()

        x_train = (
            x_scaler.fit_transform(
                x_train_raw
            )
        )

        x_validation = (
            x_scaler.transform(
                x_validation_raw
            )
        )

        y_train = (
            y_scaler.fit_transform(
                y_train_raw
            )
        )

        y_validation = (
            y_scaler.transform(
                y_validation_raw
            )
        )

        model_seed = (
            RANDOM_SEED
            + fold_number
        )

        model = build_model(
            input_dimension=x.shape[1],
            output_dimension=y.shape[1],
            hidden_layers=hidden_layers,
            seed=model_seed,
        )

        previously_completed_epochs = 0

        for target_epoch in sorted_epoch_options:
            additional_epochs = (
                target_epoch
                - previously_completed_epochs
            )

            if additional_epochs <= 0:
                continue

            checkpoint_start = (
                time.perf_counter()
            )

            model.fit(
                x_train,
                y_train,
                epochs=additional_epochs,
                batch_size=BATCH_SIZE,
                shuffle=True,
                verbose=0,
            )

            y_validation_predicted = (
                model.predict(
                    x_validation,
                    verbose=0,
                )
            )

            validation_mse = (
                mean_squared_error(
                    y_validation,
                    y_validation_predicted,
                )
            )

            checkpoint_time = (
                time.perf_counter()
                - checkpoint_start
            )

            fold_epoch_scores[
                target_epoch
            ].append(
                float(
                    validation_mse
                )
            )

            fold_checkpoint_times[
                target_epoch
            ].append(
                float(
                    checkpoint_time
                )
            )

            print(
                f"            "
                f"{architecture_text} | "
                f"epoch {target_epoch:>4} | "
                f"validation MSE="
                f"{validation_mse:.6g} | "
                f"{checkpoint_time:.2f}s",
                flush=True,
            )

            previously_completed_epochs = (
                target_epoch
            )

    rows = []

    for epoch in sorted_epoch_options:
        scores = np.asarray(
            fold_epoch_scores[
                epoch
            ],
            dtype=float,
        )

        times = np.asarray(
            fold_checkpoint_times[
                epoch
            ],
            dtype=float,
        )

        rows.append({
            "architecture":
                architecture_text,

            "hidden_layer_count":
                len(hidden_layers),

            "nodes_layer_1":
                hidden_layers[0],

            "nodes_layer_2":
                (
                    hidden_layers[1]
                    if len(hidden_layers) == 2
                    else 0
                ),

            "epochs":
                epoch,

            "mean_cv_mse":
                float(
                    np.mean(scores)
                ),

            "std_cv_mse":
                float(
                    np.std(
                        scores,
                        ddof=1,
                    )
                ),

            "min_fold_mse":
                float(
                    np.min(scores)
                ),

            "max_fold_mse":
                float(
                    np.max(scores)
                ),

            "mean_checkpoint_time_s":
                float(
                    np.mean(times)
                ),

            "fold_mse_values":
                ";".join(
                    f"{value:.10g}"
                    for value in scores
                ),
        })

    return rows


# ============================================================================
# GRID SEARCH
# ============================================================================

def run_grid_search(
    *,
    x,
    y,
    architectures,
    stage_name,
    output_directory,
):
    """
    Run cross-validation over a collection of architectures.
    """

    all_results = []

    total_architectures = len(
        architectures
    )

    print()
    print("=" * 75)

    print(
        f"{stage_name.upper()} GRID SEARCH"
    )

    print(
        f"Architectures: {total_architectures}"
    )

    print(
        f"Epoch choices: {EPOCH_OPTIONS}"
    )

    print(
        f"CV folds:      {CV_FOLDS}"
    )

    print("=" * 75)

    grid_start_time = (
        time.perf_counter()
    )

    for (
        architecture_index,
        architecture,
    ) in enumerate(
        architectures,
        start=1,
    ):
        architecture_start_time = (
            time.perf_counter()
        )

        print()
        print(
            f"[{architecture_index:>4}/"
            f"{total_architectures}] "
            f"Architecture "
            f"{architecture_name(architecture)}",
            flush=True,
        )

        architecture_results = (
            run_architecture_cv(
                x=x,
                y=y,
                hidden_layers=architecture,
                epoch_options=EPOCH_OPTIONS,
            )
        )

        all_results.extend(
            architecture_results
        )

        current_results = (
            pd.DataFrame(
                all_results
            )
        )

        current_results = (
            current_results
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

        current_results.to_csv(
            output_directory
            / f"{stage_name}_grid_results.csv",
            index=False,
        )

        best_so_far = (
            current_results.iloc[0]
        )

        architecture_elapsed = (
            time.perf_counter()
            - architecture_start_time
        )

        grid_elapsed = (
            time.perf_counter()
            - grid_start_time
        )

        average_architecture_time = (
            grid_elapsed
            / architecture_index
        )

        estimated_remaining = (
            average_architecture_time
            * (
                total_architectures
                - architecture_index
            )
        )

        print(
            f"    Architecture time: "
            f"{architecture_elapsed:.1f}s"
        )

        print(
            f"    Best so far: "
            f"{best_so_far['architecture']}, "
            f"{int(best_so_far['epochs'])} epochs, "
            f"CV MSE="
            f"{best_so_far['mean_cv_mse']:.6g}"
        )

        print(
            f"    Estimated remaining: "
            f"{estimated_remaining / 60.0:.1f} min"
        )

    final_results = (
        pd.DataFrame(
            all_results
        )
    )

    final_results = (
        final_results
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

    final_results.to_csv(
        output_directory
        / f"{stage_name}_grid_results.csv",
        index=False,
    )

    return final_results


# ============================================================================
# BEST CONFIGURATION
# ============================================================================

def select_best_configuration(
    results,
):
    """
    Select the configuration with the lowest mean CV MSE.

    Tie-break order:

    1. lower mean CV MSE;
    2. lower CV MSE standard deviation;
    3. fewer hidden layers;
    4. fewer nodes;
    5. fewer epochs.
    """

    best_row = (
        results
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
        .iloc[0]
    )

    hidden_layer_count = int(
        best_row[
            "hidden_layer_count"
        ]
    )

    if hidden_layer_count == 1:
        hidden_layers = (
            int(
                best_row[
                    "nodes_layer_1"
                ]
            ),
        )

    else:
        hidden_layers = (
            int(
                best_row[
                    "nodes_layer_1"
                ]
            ),
            int(
                best_row[
                    "nodes_layer_2"
                ]
            ),
        )

    return {
        "hidden_layers":
            hidden_layers,

        "epochs":
            int(
                best_row[
                    "epochs"
                ]
            ),

        "mean_cv_mse":
            float(
                best_row[
                    "mean_cv_mse"
                ]
            ),

        "std_cv_mse":
            float(
                best_row[
                    "std_cv_mse"
                ]
            ),
    }