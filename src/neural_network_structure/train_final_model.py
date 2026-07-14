import os
import json
import tensorflow as tf

from sklearn.metrics import mean_squared_error
from tensorflow.keras.callbacks import EarlyStopping

from src.neural_network_structure.model_utils import build_model
from src.neural_network_structure.config import (
    SEED,
    BATCH_SIZE,
    LEARNING_RATE,
    PATIENCE
)

def train_and_test_best_model(X_train, Y_train, X_test, Y_test, architecture, max_epochs):
    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED)

    model = build_model(
        input_dim=X_train.shape[1],
        output_dim=Y_train.shape[1],
        architecture=architecture,
        learning_rate=LEARNING_RATE
    )

    early_stop = EarlyStopping(
        monitor="val_loss",
        patience=PATIENCE,
        restore_best_weights=True
    )

    history = model.fit(
        X_train.to_numpy(),
        Y_train.to_numpy(),
        validation_split=0.1,
        epochs=max_epochs,
        batch_size=BATCH_SIZE,
        verbose=1,
        callbacks=[early_stop]
    )

    Y_pred_test = model.predict(X_test.to_numpy(), verbose=0)
    test_mse = mean_squared_error(Y_test.to_numpy(), Y_pred_test)

    return model, history, Y_pred_test, float(test_mse)

def save_final_summary(best_result, test_mse, history, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    summary = {
        "best_architecture": str(best_result["architecture"]),
        "best_epoch_cap": best_result["max_epochs"],
        "best_cv_mean_mse": best_result["mean_mse"],
        "best_cv_std_mse": best_result["std_mse"],
        "best_cv_fold_mse": best_result["fold_mse"],
        "best_cv_fold_best_epochs": best_result["fold_best_epochs"],
        "best_cv_mean_best_epoch": best_result["mean_best_epoch"],
        "final_test_mse": test_mse,
        "final_training_epochs_used": len(history.history["loss"])
    }

    with open(os.path.join(output_dir, "final_model_summary.json"), "w") as f:
        json.dump(summary, f, indent=4)