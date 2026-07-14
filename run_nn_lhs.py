"""
Run neural-network model selection for Latin Hypercube data.
"""

from neural_network import (
    run_nn_experiment,
)

from neural_network.config import (
    LHS_DATA_FILE,
)


def main():
    run_nn_experiment(
        sampling_method="lhs",
        excel_path=LHS_DATA_FILE,
    )


if __name__ == "__main__":
    main()