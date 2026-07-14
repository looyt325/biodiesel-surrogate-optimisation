"""
Feed-stage helper functions shared by all sampling methods.

These functions are independent of whether the input samples come from
Latin Hypercube Sampling or ordinary random sampling.
"""


def clamp_feed_stage_tray(feed_stage, number_of_stages):
    """
    Restrict a feed-stage value so it remains on a valid internal stage.

    Stage 1 and the final stage are excluded because they represent the
    condenser and reboiler boundaries rather than internal tray positions.

    Parameters
    ----------
    feed_stage : int or float
        Proposed feed-stage value.

    number_of_stages : int or float
        Total number of stages in the column.

    Returns
    -------
    int
        A valid internal feed-stage number.
    """

    number_of_stages = int(number_of_stages)

    if number_of_stages <= 2:
        return 2

    return max(
        2,
        min(
            int(feed_stage),
            number_of_stages - 1,
        ),
    )


def unit_value_to_feed_stage(unit_value, number_of_stages):
    """
    Convert a unit-interval value into a valid internal feed stage.

    Both LHS and random sampling can generate a value in the interval
    [0, 1). This function maps that value onto the set of valid internal
    tray positions.

    Parameters
    ----------
    unit_value : float
        Value in the interval [0, 1).

    number_of_stages : int or float
        Total number of stages in the column.

    Returns
    -------
    int
        Valid internal feed-stage number.
    """

    number_of_stages = int(number_of_stages)

    if number_of_stages <= 2:
        return 2

    number_of_choices = number_of_stages - 2

    index = min(
        int(unit_value * number_of_choices),
        number_of_choices - 1,
    )

    return 2 + index


def sanitise_sample_feed_stages(sample):
    """
    Return a copied sample with all feed stages constrained correctly.

    The input dictionary is not modified in place.

    Parameters
    ----------
    sample : dict
        Complete sample dictionary containing column stage counts and
        feed-stage values.

    Returns
    -------
    dict
        Sanitised copy of the sample.
    """

    clean_sample = dict(sample)

    clean_sample["meohcol_feed_stage"] = clamp_feed_stage_tray(
        clean_sample["meohcol_feed_stage"],
        clean_sample["meohcol_stages"],
    )

    clean_sample["estcol_feed_stage"] = clamp_feed_stage_tray(
        clean_sample["estcol_feed_stage"],
        clean_sample["estcol_stages"],
    )

    clean_sample["glycrcol_feed_stage"] = clamp_feed_stage_tray(
        clean_sample["glycrcol_feed_stage"],
        clean_sample["glycrcol_stages"],
    )

    return clean_sample