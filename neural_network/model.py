"""
Keras neural-network model construction.
"""

import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

import keras

from keras import layers
from keras import optimizers

from .config import (
    ACTIVATION,
    LEARNING_RATE,
    RANDOM_SEED,
)


def reset_keras(
    seed=RANDOM_SEED,
):
    """
    Clear the active Keras state and reset random seeds.
    """

    keras.backend.clear_session()

    keras.utils.set_random_seed(
        seed
    )


def build_model(
    input_dimension,
    output_dimension,
    hidden_layers,
    seed=RANDOM_SEED,
):
    """
    Build a fully connected multi-output regression network.

    Parameters
    ----------
    input_dimension : int
        Number of neural-network inputs.

    output_dimension : int
        Number of neural-network outputs.

    hidden_layers : tuple[int, ...]
        Hidden-layer node counts.

        Examples
        --------
        (10,)
            One hidden layer containing 10 nodes.

        (20, 10)
            Two hidden layers containing 20 and 10 nodes.

    seed : int
        Random seed used for network initialisation.

    Returns
    -------
    keras.Model
        Compiled Keras regression model.
    """

    if len(hidden_layers) not in (
        1,
        2,
    ):
        raise ValueError(
            "The model must contain either one "
            "or two hidden layers."
        )

    if any(
        nodes < 1 or nodes > 30
        for nodes in hidden_layers
    ):
        raise ValueError(
            "Every hidden layer must contain "
            "between 1 and 30 nodes."
        )

    reset_keras(
        seed=seed
    )

    model = keras.Sequential(
        name=(
            "biodiesel_"
            + "_".join(
                str(nodes)
                for nodes in hidden_layers
            )
        )
    )

    model.add(
        keras.Input(
            shape=(
                input_dimension,
            ),
            name="inputs",
        )
    )

    for layer_index, node_count in enumerate(
        hidden_layers,
        start=1,
    ):
        model.add(
            layers.Dense(
                units=node_count,
                activation=ACTIVATION,
                name=(
                    f"hidden_{layer_index}"
                ),
            )
        )

    model.add(
        layers.Dense(
            units=output_dimension,
            activation="linear",
            name="outputs",
        )
    )

    model.compile(
        optimizer=optimizers.Adam(
            learning_rate=LEARNING_RATE
        ),
        loss="mse",
    )

    return model