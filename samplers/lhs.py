"""
Latin Hypercube Sampling implementation.

This sampler generates stratified unit-interval values and converts them into
the shared biodiesel process-input structure.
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


class LHSSampler:
    """
    Latin Hypercube sampler for the biodiesel process model.
    """

    method_name = "lhs"

    def __init__(
        self,
        seed=42,
        shuffle=True,
    ):
        """
        Initialise the sampler.

        Parameters
        ----------
        seed : int or None
            Seed used by NumPy's random-number generator.

        shuffle : bool
            Whether to shuffle the sample execution order after generation.
        """

        self.seed = seed
        self.shuffle = bool(shuffle)

    @staticmethod
    def generate_unit_hypercube(
        number_of_samples,
        number_of_dimensions,
        rng,
    ):
        """
        Generate a Latin hypercube in the unit interval.

        Parameters
        ----------
        number_of_samples : int
            Number of required samples.

        number_of_dimensions : int
            Number of independent sampling dimensions.

        rng : numpy.random.Generator
            NumPy random-number generator.

        Returns
        -------
        numpy.ndarray
            Matrix with shape:
            (number_of_samples, number_of_dimensions)
        """

        unit_matrix = np.zeros(
            (
                number_of_samples,
                number_of_dimensions,
            ),
            dtype=float,
        )

        for dimension_index in range(
            number_of_dimensions
        ):
            permutation = rng.permutation(
                number_of_samples
            )

            random_offsets = rng.random(
                number_of_samples
            )

            unit_matrix[:, dimension_index] = (
                permutation + random_offsets
            ) / number_of_samples

        return unit_matrix

    def generate(self, number_of_samples):
        """
        Generate complete LHS process samples.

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

        feed_stage_names = [
            "meohcol_feed_stage_unit",
            "estcol_feed_stage_unit",
            "glycrcol_feed_stage_unit",
        ]

        dimension_names = (
            continuous_names
            + integer_names
            + feed_stage_names
        )

        unit_matrix = (
            self.generate_unit_hypercube(
                number_of_samples,
                len(dimension_names),
                rng,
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