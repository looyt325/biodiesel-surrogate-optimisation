from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Dense
from tensorflow.keras.optimizers import Adam

def build_model(input_dim, output_dim, architecture, learning_rate):
    model = Sequential()
    model.add(Dense(architecture[0], activation="relu", input_shape=(input_dim,)))

    if len(architecture) == 2:
        model.add(Dense(architecture[1], activation="relu"))

    model.add(Dense(output_dim))
    model.compile(
        optimizer=Adam(learning_rate=learning_rate),
        loss="mse"
    )
    return model