"""
Run neural-network model selection for random-sampling data.
"""

from neural_network import (
    run_nn_experiment,
)

from neural_network.config import (
    RANDOM_DATA_FILE,
)


def main():
    run_nn_experiment(
        sampling_method="random",
        excel_path=RANDOM_DATA_FILE,
    )


if __name__ == "__main__":
    main()