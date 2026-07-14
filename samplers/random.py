"""
Ordinary random-sampling implementation.

This sampler draws independent uniformly distributed unit-interval values and
converts them into the same biodiesel process-input structure used by LHS.
"""

import numpy as np

from config import (
    CONTINUOUS_BOUNDS,
    INTEGER_BOUNDS,
)

from samplers.common import (
    scale_continuous,
    scale_integer,
    add_dependent_variables,
    add_sample_metadata,
    assign_run_order,
)


class RandomSampler:
    """
    Independent random sampler for the biodiesel process model.
    """

    method_name = "random"

    def __init__(
        self,
        seed=42,
        shuffle=False,
    ):
        """
        Initialise the random sampler.

        Parameters
        ----------
        seed : int or None
            Seed used by NumPy's random-number generator.

        shuffle : bool
            Whether to shuffle the generated execution order.

            Ordinary random samples are already unordered, so this is False
            by default.
        """

        self.seed = seed
        self.shuffle = bool(shuffle)

    def generate(self, number_of_samples):
        """
        Generate complete random process samples.

        Parameters
        ----------
        number_of_samples : int
            Number of requested samples.

        Returns
        -------
        list[dict]
            Complete process-input dictionaries.
        """

        if number_of_samples <= 0:
            raise ValueError(
                "number_of_samples must be greater than zero."
            )

        rng = np.random.default_rng(
            self.seed
        )

        continuous_names = list(
            CONTINUOUS_BOUNDS.keys()
        )

        integer_names = list(
            INTEGER_BOUNDS.keys()
        )

        number_of_dimensions = (
            len(continuous_names)
            + len(integer_names)
            + 3
        )

        unit_matrix = rng.random(
            (
                number_of_samples,
                number_of_dimensions,
            )
        )

        samples = []

        for sample_index in range(
            number_of_samples
        ):
            sample = {}
            column_index = 0

            for variable_name in continuous_names:
                lower_bound, upper_bound = (
                    CONTINUOUS_BOUNDS[
                        variable_name
                    ]
                )

                sample[variable_name] = (
                    scale_continuous(
                        unit_matrix[
                            sample_index,
                            column_index,
                        ],
                        lower_bound,
                        upper_bound,
                    )
                )

                column_index += 1

            for variable_name in integer_names:
                lower_bound, upper_bound = (
                    INTEGER_BOUNDS[
                        variable_name
                    ]
                )

                sample[variable_name] = (
                    scale_integer(
                        unit_matrix[
                            sample_index,
                            column_index,
                        ],
                        lower_bound,
                        upper_bound,
                    )
                )

                column_index += 1

            meoh_feed_unit = unit_matrix[
                sample_index,
                column_index,
            ]
            column_index += 1

            est_feed_unit = unit_matrix[
                sample_index,
                column_index,
            ]
            column_index += 1

            gly_feed_unit = unit_matrix[
                sample_index,
                column_index,
            ]

            sample = add_dependent_variables(
                sample,
                meoh_feed_unit,
                est_feed_unit,
                gly_feed_unit,
            )

            sample = add_sample_metadata(
                sample,
                sampling_method=self.method_name,
                sample_id=sample_index + 1,
                sample_index=sample_index,
                sample_seed=self.seed,
            )

            samples.append(sample)

        if self.shuffle:
            rng.shuffle(samples)

        return assign_run_order(
            samples
        )