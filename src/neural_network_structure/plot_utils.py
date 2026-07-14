import os
import matplotlib.pyplot as plt
import pandas as pd

def plot_top_grid_results(results, top_n, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    top = pd.DataFrame(results[:top_n]).copy()
    labels = top.apply(lambda row: f"{row['architecture']} | {row['max_epochs']}", axis=1)

    plt.figure(figsize=(12, 6))
    plt.errorbar(labels, top["mean_mse"], yerr=top["std_mse"], fmt='o', capsize=4)
    plt.xticks(rotation=60, ha='right')
    plt.xlabel("Architecture | Epoch Cap")
    plt.ylabel("Mean CV MSE")
    plt.title(f"Top {top_n} ANN Structures by Cross-Validated MSE")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "top_grid_results.png"), dpi=300)
    plt.close()

def plot_epoch_distribution(results, top_n, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    top = pd.DataFrame(results[:top_n]).copy()
    labels = top.apply(lambda row: f"{row['architecture']} | {row['max_epochs']}", axis=1)

    plt.figure(figsize=(12, 6))
    plt.bar(labels, top["mean_best_epoch"])
    plt.xticks(rotation=60, ha='right')
    plt.xlabel("Architecture | Epoch Cap")
    plt.ylabel("Mean Stopping Epoch Across CV Folds")
    plt.title(f"Top {top_n} Structures: Effective Epoch Usage")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "epoch_distribution.png"), dpi=300)
    plt.close()

def plot_parity(Y_true, Y_pred, output_names, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    for i, name in enumerate(output_names):
        plt.figure(figsize=(5, 5))
        plt.scatter(Y_true[:, i], Y_pred[:, i], alpha=0.7)
        low = min(Y_true[:, i].min(), Y_pred[:, i].min())
        high = max(Y_true[:, i].max(), Y_pred[:, i].max())
        plt.plot([low, high], [low, high], 'r--')
        plt.xlabel("Actual (scaled)")
        plt.ylabel("Predicted (scaled)")
        plt.title(f"Parity Plot - {name}")
        plt.tight_layout()
        safe_name = name.replace("/", "_").replace(" ", "_")
        plt.savefig(os.path.join(output_dir, f"parity_{safe_name}.png"), dpi=300)
        plt.close()

def plot_training_history(history, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    plt.figure(figsize=(8, 5))
    plt.plot(history.history["loss"], label="Training Loss")
    plt.plot(history.history["val_loss"], label="Validation Loss")
    plt.xlabel("Epoch")
    plt.ylabel("MSE Loss")
    plt.title("Final Model Training History")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "final_training_history.png"), dpi=300)
    plt.close()