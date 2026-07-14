"""
Run the biodiesel Aspen study using ordinary random sampling.
"""

from config import RANDOM_SEED

from samplers import RandomSampler
from workflow import run_sampling_study


def main():
    sampler = RandomSampler(
        seed=RANDOM_SEED,
        shuffle=False,
    )

    run_sampling_study(
        sampler=sampler,
        method_name="random",
    )


if __name__ == "__main__":
    main()