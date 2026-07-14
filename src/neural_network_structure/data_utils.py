import os
import json
import pandas as pd

def load_data(file_name, inputs, outputs):
    df = pd.read_excel(file_name, usecols=inputs + outputs)
    X = df[inputs].copy()
    Y = df[outputs].copy()
    return df, X, Y

def scale_data(X, Y):
    X_mean = X.mean()
    X_std = X.std()
    Y_mean = Y.mean()
    Y_std = Y.std()

    X_scaled = (X - X_mean) / X_std
    Y_scaled = (Y - Y_mean) / Y_std

    scaling_info = {
        "X_mean": X_mean.to_dict(),
        "X_std": X_std.to_dict(),
        "Y_mean": Y_mean.to_dict(),
        "Y_std": Y_std.to_dict()
    }
    return X_scaled, Y_scaled, scaling_info

def save_scaling_info(scaling_info, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    with open(os.path.join(output_dir, "scaling_info.json"), "w") as f:
        json.dump(scaling_info, f, indent=4)