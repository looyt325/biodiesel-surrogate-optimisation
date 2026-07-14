import os
import ast
import pandas as pd
import numpy as np
import tensorflow as tf

from sklearn.model_selection import KFold
from sklearn.metrics import mean_squared_error
from tensorflow.keras.callbacks import EarlyStopping

from src.neural_network_structure.model_utils import build_model
from src.neural_network_structure.config import (
    SEED,
    N_SPLITS,
    BATCH_SIZE,
    LEARNING_RATE,
    PATIENCE
)

def evaluate_one_combination(X_train, Y_train, architecture, max_epochs):
    kf = KFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)

    X_np = X_train.to_numpy()
    Y_np = Y_train.to_numpy()

    fold_mse = []
    fold_best_epochs = []

    for fold_number, (train_idx, val_idx) in enumerate(kf.split(X_np), start=1):
        X_fold_train, X_fold_val = X_np[train_idx], X_np[val_idx]
        Y_fold_train, Y_fold_val = Y_np[train_idx], Y_np[val_idx]

        tf.keras.backend.clear_session()
        tf.keras.utils.set_random_seed(SEED)

        model = build_model(
            input_dim=X_fold_train.shape[1],
            output_dim=Y_fold_train.shape[1],
            architecture=architecture,
            learning_rate=LEARNING_RATE
        )

        early_stop = EarlyStopping(
            monitor="val_loss",
            patience=PATIENCE,
            restore_best_weights=True
        )

        history = model.fit(
            X_fold_train,
            Y_fold_train,
            validation_data=(X_fold_val, Y_fold_val),
            epochs=max_epochs,
            batch_size=BATCH_SIZE,
            verbose=0,
            callbacks=[early_stop]
        )

        Y_pred_val = model.predict(X_fold_val, verbose=0)
        mse = mean_squared_error(Y_fold_val, Y_pred_val)

        fold_mse.append(float(mse))
        fold_best_epochs.append(len(history.history["loss"]))

        print(
            f"    Fold {fold_number}/{N_SPLITS} | "
            f"arch={architecture} | epoch_cap={max_epochs} | "
            f"MSE={mse:.6f} | stopped_epoch={len(history.history['loss'])}"
        )

    return {
        "architecture": architecture,
        "max_epochs": max_epochs,
        "fold_mse": fold_mse,
        "mean_mse": float(np.mean(fold_mse)),
        "std_mse": float(np.std(fold_mse)),
        "fold_best_epochs": fold_best_epochs,
        "mean_best_epoch": float(np.mean(fold_best_epochs))
    }

def run_grid_search(X_train, Y_train, architectures, epoch_grid):
    results = []

    total_runs = len(architectures) * len(epoch_grid)
    run_counter = 0

    for architecture in architectures:
        for max_epochs in epoch_grid:
            run_counter += 1
            print(f"\nRun {run_counter}/{total_runs}: architecture={architecture}, epoch_cap={max_epochs}")

            result = evaluate_one_combination(X_train, Y_train, architecture, max_epochs)
            results.append(result)

            print(
                f"Completed | arch={architecture}, epochs={max_epochs}, "
                f"mean_mse={result['mean_mse']:.6f}, "
                f"std_mse={result['std_mse']:.6f}, "
                f"mean_best_epoch={result['mean_best_epoch']:.2f}"
            )

    results = sorted(results, key=lambda x: x["mean_mse"])
    return results

def save_grid_results(results, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    records = []
    for result in results:
        records.append({
            "architecture": str(result["architecture"]),
            "max_epochs": result["max_epochs"],
            "mean_mse": result["mean_mse"],
            "std_mse": result["std_mse"],
            "mean_best_epoch": result["mean_best_epoch"],
            "fold_mse": str(result["fold_mse"]),
            "fold_best_epochs": str(result["fold_best_epochs"])
        })

    df = pd.DataFrame(records)
    df.to_csv(os.path.join(output_dir, "grid_search_results.csv"), index=False)

def load_grid_results(csv_path):
    df = pd.read_csv(csv_path)
    df["architecture"] = df["architecture"].apply(ast.literal_eval)
    df["fold_mse"] = df["fold_mse"].apply(ast.literal_eval)
    df["fold_best_epochs"] = df["fold_best_epochs"].apply(ast.literal_eval)
    return df