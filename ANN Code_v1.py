import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"  # suppress CUDA warnings from tensorflow

# import the necessary packages
import pandas as pd
import pyomo.environ as pyo
import random as python_random
import keras as keras
import tensorflow as tf
from keras.models import Sequential
from keras.layers import Dense, Dropout
from keras.optimizers import Adam
from keras.regularizers import l2
import numpy as np
import matplotlib.pyplot as plt

from sklearn.model_selection import train_test_split
from omlt import OffsetScaling, OmltBlock
from omlt.io.keras import load_keras_sequential
from omlt.neuralnet import ReluBigMFormulation


seed = 42
python_random.seed(seed)
np.random.seed(seed)
tf.random.set_seed(seed)


# read in our csv data
columns = [
    "in_reactor_temp_K",
    "in_reactor_restime_s",
    "in_meohcol_stages",
    "in_meohcol_rr",
    "in_meohcol_dist_kgs",
    "in_meohcol_feed_stage",
    "in_washcol_stages",
    "in_estcol_stages",
    "in_estcol_rr",
    "in_estcol_bottom_kgs",
    "in_estcol_feed_stage",
    "in_neutr_temp_K",
    "in_glycrcol_stages",
    "in_glycrcol_rr",
    "in_glycrcol_bottom_kgs",
    "in_glycrcol_feed_stage",
    "in_hx1_temp_K",
    "in_hx2_temp_K",
    
    "tac_prod_TAC_GBP_per_kg",
    "tac_fame_purity",
    "glycerol_purity",

]
df = pd.read_excel("biodiesel_sampling_results_FINAL_RANDOM_SAMPLING.xlsx", usecols=columns)
print(df)


# separate the data into inputs and outputs
inputs = ["in_reactor_temp_K",
    "in_reactor_restime_s",
    "in_meohcol_stages",
    "in_meohcol_rr",
    "in_meohcol_dist_kgs",
    "in_meohcol_feed_stage",
    "in_washcol_stages",
    "in_estcol_stages",
    "in_estcol_rr",
    "in_estcol_bottom_kgs",
    "in_estcol_feed_stage",
    "in_neutr_temp_K",
    "in_glycrcol_stages",
    "in_glycrcol_rr",
    "in_glycrcol_bottom_kgs",
    "in_glycrcol_feed_stage",
    "in_hx1_temp_K",
    "in_hx2_temp_K",]


outputs = [
    "tac_prod_TAC_GBP_per_kg",
    "tac_fame_purity",
    "glycerol_purity",
]

dfin = df[inputs]
dfout = df[outputs]

# We scale the data for improved training, however, we want to formulate
# our optimizaton problem on the original variables. Therefore, we keep
# the scaling parameters to use later in our optimization formulation

x_offset, x_factor = dfin.mean().to_dict(), dfin.std().to_dict()
y_offset, y_factor = dfout.mean().to_dict(), dfout.std().to_dict()

dfin = (dfin - dfin.mean()).divide(dfin.std())
dfout = (dfout - dfout.mean()).divide(dfout.std())

# capture the minimum and maximum values of the scaled inputs
# so we don't use the model outside the valid range
scaled_lb = dfin.min()[inputs].to_numpy()
scaled_ub = dfin.max()[inputs].to_numpy()

# create our Keras Sequential model
nn = Sequential(name="biodiesel_relu_4_20")
nn.add(Dense(units=10, input_dim=len(inputs), activation="relu"))
nn.add(Dense(units=10, activation="relu"))
nn.add(Dense(units=len(outputs)))
nn.compile(optimizer=Adam(), loss="mse")

# train our model
x = dfin.to_numpy()
y = dfout.to_numpy()

#split the data into training and testing sets

x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.2, random_state=42)



history = nn.fit(x_train, y_train, epochs=500, validation_data=(x_test, y_test), verbose=1)


# save the model to disk
# While not technically necessary, this shows how we can load a previously saved model into
# our optimization formulation)
nn.save("biodiesel_nn_relu.keras")

# parity plot for output 1
plt.figure()
plt.scatter(y_test[:, 0], nn.predict(x_test)[:, 0])
plt.xlabel("Actual")
plt.ylabel("Predicted")
plt.title("Parity Plot - Output 1")
plt.show()


# plot the training and validation loss
plt.figure()
plt.plot(history.history['loss'], label='Training Loss')
plt.plot(history.history['val_loss'], label='Validation Loss')
plt.title('Model Loss')
plt.xlabel('Epoch')
plt.ylabel('Loss')
plt.legend()
plt.show()