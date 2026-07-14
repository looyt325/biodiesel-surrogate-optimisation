import os
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

import random as python_random
import numpy as np
import tensorflow as tf
from sklearn.model_selection import train_test_split

from src.neural_network_structure.config import (
    SEED,
    FILE_NAME,
    INPUTS,
    OUTPUTS,
    TEST_SIZE,
    ARCHITECTURES,
    EPOCH_GRID,
    TOP_N_PLOTS
)
from src.neural_network_structure.data_utils import load_data, scale_data, save_scaling_info
from src.neural_network_structure.cv_utils import run_grid_search, save_grid_results
from src.neural_network_structure.train_final_model import train_and_test_best_model, save_final_summary
from src.neural_network_structure.plot_utils import (
    plot_top_grid_results,
    plot_parity,
    plot_training_history,
    plot_epoch_distribution
)

python_random.seed(SEED)
np.random.seed(SEED)
tf.random.set_seed(SEED)

def main():
    print("Loading data...")
    df, X, Y = load_data(FILE_NAME, INPUTS, OUTPUTS)

    print("Scaling data...")
    X_scaled, Y_scaled, scaling_info = scale_data(X, Y)
    save_scaling_info(scaling_info, output_dir="nn_structure_results")

    print("Splitting into train and final test set...")
    X_train, X_test, Y_train, Y_test = train_test_split(
        X_scaled, Y_scaled, test_size=TEST_SIZE, random_state=SEED
    )

    print("Running grid search with cross-validation...")
    results = run_grid_search(X_train, Y_train, ARCHITECTURES, EPOCH_GRID)

    print("Saving grid-search results...")
    save_grid_results(results, output_dir="nn_structure_results")

    best_result = results[0]
    best_architecture = best_result["architecture"]
    best_epochs = best_result["max_epochs"]

    print("\nBest architecture:", best_architecture)
    print("Best epoch cap:", best_epochs)
    print("Best mean CV MSE:", best_result["mean_mse"])
    print("Best fold MSEs:", best_result["fold_mse"])
    print("Mean stopping epoch:", best_result["mean_best_epoch"])

    print("\nTraining final model on full training set...")
    model, history, Y_pred_test, test_mse = train_and_test_best_model(
        X_train, Y_train, X_test, Y_test, best_architecture, best_epochs
    )

    print(f"Final test MSE: {test_mse:.6f}")

    print("Saving final model summary...")
    save_final_summary(
        best_result=best_result,
        test_mse=test_mse,
        history=history,
        output_dir="nn_structure_results"
    )

    print("Generating plots...")
    plot_top_grid_results(results, top_n=TOP_N_PLOTS, output_dir="nn_structure_results")
    plot_epoch_distribution(results, top_n=TOP_N_PLOTS, output_dir="nn_structure_results")
    plot_parity(Y_test.to_numpy(), Y_pred_test, OUTPUTS, output_dir="nn_structure_results")
    plot_training_history(history, output_dir="nn_structure_results")

    model.save("nn_structure_results/best_neural_network_structure.keras")
    print("\nDone. All outputs saved in: nn_structure_results")

if __name__ == "__main__":
    main()