"""
Shared sampling helpers.

These functions are used by both Latin Hypercube Sampling and ordinary
random sampling. They convert unit-interval values into physical process
variables and add common metadata and dependent variables.
"""

from simulation.feed_stages import (
    unit_value_to_feed_stage,
    sanitise_sample_feed_stages,
)


def scale_continuous(unit_value, lower_bound, upper_bound):
    """
    Scale a value from [0, 1) into a continuous physical range.

    Parameters
    ----------
    unit_value : float
        Value in the interval [0, 1).

    lower_bound : float
        Lower physical bound.

    upper_bound : float
        Upper physical bound.

    Returns
    -------
    float
        Scaled continuous value.
    """

    return lower_bound + unit_value * (
        upper_bound - lower_bound
    )


def scale_integer(unit_value, lower_bound, upper_bound):
    """
    Scale a value from [0, 1) into an inclusive integer range.

    Parameters
    ----------
    unit_value : float
        Value in the interval [0, 1).

    lower_bound : int
        Lowest permitted integer.

    upper_bound : int
        Highest permitted integer.

    Returns
    -------
    int
        Scaled integer value.
    """

    number_of_levels = (
        upper_bound
        - lower_bound
        + 1
    )

    index = min(
        int(unit_value * number_of_levels),
        number_of_levels - 1,
    )

    return int(
        lower_bound + index
    )


def add_dependent_variables(
    sample,
    meoh_feed_unit,
    est_feed_unit,
    gly_feed_unit,
):
    """
    Add variables that depend on other sampled values.

    HX1 temperature follows the reactor temperature. B2 temperature remains
    fixed. Feed stages are selected only after the corresponding stage counts
    are known.

    Parameters
    ----------
    sample : dict
        Partially constructed sample.

    meoh_feed_unit : float
        Unit value used for the methanol-column feed stage.

    est_feed_unit : float
        Unit value used for the ester-column feed stage.

    gly_feed_unit : float
        Unit value used for the glycerol-column feed stage.

    Returns
    -------
    dict
        Sample containing all dependent variables.
    """

    completed_sample = dict(sample)

    completed_sample["hx1_temp"] = (
        completed_sample["reactor_temp"]
    )

    completed_sample["b2_temp"] = 298.15

    completed_sample["meohcol_feed_stage"] = (
        unit_value_to_feed_stage(
            meoh_feed_unit,
            completed_sample["meohcol_stages"],
        )
    )

    completed_sample["estcol_feed_stage"] = (
        unit_value_to_feed_stage(
            est_feed_unit,
            completed_sample["estcol_stages"],
        )
    )

    completed_sample["glycrcol_feed_stage"] = (
        unit_value_to_feed_stage(
            gly_feed_unit,
            completed_sample["glycrcol_stages"],
        )
    )

    return sanitise_sample_feed_stages(
        completed_sample
    )


def add_sample_metadata(
    sample,
    *,
    sampling_method,
    sample_id,
    sample_index,
    sample_seed,
):
    """
    Add generic metadata shared by every sampling method.

    Parameters
    ----------
    sample : dict
        Completed physical sample.

    sampling_method : str
        Sampling method name such as 'lhs' or 'random'.

    sample_id : int
        Human-readable sample number beginning at 1.

    sample_index : int
        Zero-based sample index.

    sample_seed : int or None
        Random seed used to generate the sample set.

    Returns
    -------
    dict
        Sample containing generic metadata.
    """

    sample_with_metadata = dict(sample)

    sample_with_metadata["sampling_method"] = (
        str(sampling_method).lower()
    )

    sample_with_metadata["sample_id"] = int(
        sample_id
    )

    sample_with_metadata["sample_index"] = int(
        sample_index
    )

    sample_with_metadata["sample_seed"] = (
        sample_seed
    )

    return sample_with_metadata


def assign_run_order(samples):
    """
    Add execution-order metadata after optional shuffling.

    Parameters
    ----------
    samples : list[dict]
        Samples in their final execution order.

    Returns
    -------
    list[dict]
        Samples containing sample_order values beginning at 1.
    """

    ordered_samples = []

    for run_order, sample in enumerate(
        samples,
        start=1,
    ):
        updated_sample = dict(sample)

        updated_sample["sample_order"] = (
            run_order
        )

        ordered_samples.append(
            updated_sample
        )

    return ordered_samples