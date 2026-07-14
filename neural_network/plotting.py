"""
Plotting utilities for neural-network experiments.
"""

import numpy as np
import matplotlib.pyplot as plt


def plot_one_layer_results(
    results,
    output_path,
):
    """
    Plot best CV MSE against nodes for one-hidden-layer models.
    """

    one_layer = results[
        results["hidden_layer_count"] == 1
    ].copy()

    if one_layer.empty:
        return

    best_by_nodes = (
        one_layer
        .sort_values("mean_cv_mse")
        .groupby(
            "nodes_layer_1",
            as_index=False,
        )
        .first()
        .sort_values("nodes_layer_1")
    )

    plt.figure(
        figsize=(8, 5)
    )

    plt.plot(
        best_by_nodes["nodes_layer_1"],
        best_by_nodes["mean_cv_mse"],
        marker="o",
    )

    plt.xlabel(
        "Nodes in hidden layer"
    )

    plt.ylabel(
        "Mean cross-validation MSE"
    )

    plt.title(
        "One-Hidden-Layer Architecture Search"
    )

    plt.grid(
        alpha=0.3
    )

    plt.tight_layout()

    plt.savefig(
        output_path,
        dpi=300,
        bbox_inches="tight",
    )

    plt.close()


def plot_two_layer_heatmap(
    results,
    output_path,
):
    """
    Plot the best CV MSE for each two-layer node combination.
    """

    two_layer = results[
        results["hidden_layer_count"] == 2
    ].copy()

    if two_layer.empty:
        return

    best_architectures = (
        two_layer
        .sort_values("mean_cv_mse")
        .groupby(
            [
                "nodes_layer_1",
                "nodes_layer_2",
            ],
            as_index=False,
        )
        .first()
    )

    heatmap_table = (
        best_architectures.pivot(
            index="nodes_layer_1",
            columns="nodes_layer_2",
            values="mean_cv_mse",
        )
        .sort_index(
            ascending=True
        )
        .sort_index(
            axis=1,
            ascending=True,
        )
    )

    plt.figure(
        figsize=(9, 7)
    )

    image = plt.imshow(
        heatmap_table.to_numpy(),
        origin="lower",
        aspect="auto",
    )

    plt.colorbar(
        image,
        label="Mean cross-validation MSE",
    )

    plt.xticks(
        ticks=np.arange(
            len(heatmap_table.columns)
        ),
        labels=[
            int(value)
            for value
            in heatmap_table.columns
        ],
        rotation=90,
    )

    plt.yticks(
        ticks=np.arange(
            len(heatmap_table.index)
        ),
        labels=[
            int(value)
            for value
            in heatmap_table.index
        ],
    )

    plt.xlabel(
        "Nodes in hidden layer 2"
    )

    plt.ylabel(
        "Nodes in hidden layer 1"
    )

    plt.title(
        "Two-Hidden-Layer Architecture Search"
    )

    plt.tight_layout()

    plt.savefig(
        output_path,
        dpi=300,
        bbox_inches="tight",
    )

    plt.close()


def plot_epoch_comparison(
    results,
    best_architecture_name,
    output_path,
):
    """
    Plot CV MSE against epochs for the selected architecture.
    """

    selected = results[
        results["architecture"]
        == best_architecture_name
    ].copy()

    selected = selected.sort_values(
        "epochs"
    )

    plt.figure(
        figsize=(8, 5)
    )

    plt.errorbar(
        selected["epochs"],
        selected["mean_cv_mse"],
        yerr=selected["std_cv_mse"],
        marker="o",
        capsize=4,
    )

    plt.xlabel(
        "Training epochs"
    )

    plt.ylabel(
        "Mean cross-validation MSE"
    )

    plt.title(
        "Epoch Selection for Chosen Architecture"
    )

    plt.grid(
        alpha=0.3
    )

    plt.tight_layout()

    plt.savefig(
        output_path,
        dpi=300,
        bbox_inches="tight",
    )

    plt.close()


def plot_parity_plots(
    y_actual,
    y_predicted,
    output_names,
    output_directory,
):
    """
    Save one parity plot for each output.
    """

    for output_index, output_name in enumerate(
        output_names
    ):
        actual = y_actual[
            :,
            output_index,
        ]

        predicted = y_predicted[
            :,
            output_index,
        ]

        lower = min(
            np.min(actual),
            np.min(predicted),
        )

        upper = max(
            np.max(actual),
            np.max(predicted),
        )

        plt.figure(
            figsize=(6, 6)
        )

        plt.scatter(
            actual,
            predicted,
            alpha=0.75,
        )

        plt.plot(
            [lower, upper],
            [lower, upper],
            linestyle="--",
        )

        plt.xlabel(
            "Actual"
        )

        plt.ylabel(
            "Predicted"
        )

        plt.title(
            f"Parity Plot: {output_name}"
        )

        plt.tight_layout()

        plt.savefig(
            output_directory
            / f"parity_{output_name}.png",
            dpi=300,
            bbox_inches="tight",
        )

        plt.close()


def plot_residuals(
    y_actual,
    y_predicted,
    output_names,
    output_directory,
):
    """
    Save one residual plot for each output.
    """

    residuals = (
        y_actual
        - y_predicted
    )

    for output_index, output_name in enumerate(
        output_names
    ):
        plt.figure(
            figsize=(7, 5)
        )

        plt.scatter(
            y_predicted[:, output_index],
            residuals[:, output_index],
            alpha=0.75,
        )

        plt.axhline(
            0.0,
            linestyle="--",
        )

        plt.xlabel(
            "Predicted"
        )

        plt.ylabel(
            "Actual - predicted"
        )

        plt.title(
            f"Residual Plot: {output_name}"
        )

        plt.tight_layout()

        plt.savefig(
            output_directory
            / f"residual_{output_name}.png",
            dpi=300,
            bbox_inches="tight",
        )

        plt.close()


def plot_training_history(
    history,
    output_path,
):
    """
    Plot diagnostic training and validation loss.
    """

    plt.figure(
        figsize=(8, 5)
    )

    plt.plot(
        history.history["loss"],
        label="Training MSE",
    )

    plt.plot(
        history.history["val_loss"],
        label="Validation MSE",
    )

    plt.xlabel(
        "Epoch"
    )

    plt.ylabel(
        "Standardised MSE"
    )

    plt.title(
        "Training and Validation Loss"
    )

    plt.legend()

    plt.grid(
        alpha=0.3
    )

    plt.tight_layout()

    plt.savefig(
        output_path,
        dpi=300,
        bbox_inches="tight",
    )

    plt.close()