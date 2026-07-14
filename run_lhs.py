"""
Run the biodiesel Aspen study using Latin Hypercube Sampling.
"""

from config import RANDOM_SEED
from samplers import LHSSampler
from workflow import run_sampling_study


def main():
    sampler = LHSSampler(
        seed=RANDOM_SEED,
        shuffle=True,
    )

    run_sampling_study(
        sampler=sampler,
        method_name="lhs",
    )


if __name__ == "__main__":
    main()