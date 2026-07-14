import numpy as np

from .constants_sampling import BOUNDS_CONTINUOUS, BOUNDS_INTEGER


def clamp_feed_stage_tray(feed_stage, nstage):
    n = int(nstage)
    if n <= 2:
        return 2
    return max(2, min(int(feed_stage), n - 1))


def random_internal_feed_stage(nstage):
    n = int(nstage)
    if n <= 2:
        return 2
    return int(np.random.randint(2, n))


def sanitize_sample_feed_stages(sample):
    sample["meohcol_feed_stage"] = clamp_feed_stage_tray(
        sample["meohcol_feed_stage"], sample["meohcol_stages"]
    )
    sample["estcol_feed_stage"] = clamp_feed_stage_tray(
        sample["estcol_feed_stage"], sample["estcol_stages"]
    )
    sample["glycrcol_feed_stage"] = clamp_feed_stage_tray(
        sample["glycrcol_feed_stage"], sample["glycrcol_stages"]
    )
    return sample


def generate_sample():
    sample = {}

    for name, (lo, hi) in BOUNDS_CONTINUOUS.items():
        sample[name] = np.random.uniform(lo, hi)

    for name, (lo, hi) in BOUNDS_INTEGER.items():
        sample[name] = int(np.random.randint(lo, hi + 1))

    sample["hx1_temp"] = sample["reactor_temp"]
    sample["b2_temp"] = 298.15
    sample["meohcol_feed_stage"] = random_internal_feed_stage(sample["meohcol_stages"])
    sample["estcol_feed_stage"] = random_internal_feed_stage(sample["estcol_stages"])
    sample["glycrcol_feed_stage"] = random_internal_feed_stage(sample["glycrcol_stages"])

    return sanitize_sample_feed_stages(sample)


def build_input_row(sample):
    return {
        "in_reactor_temp_K": round(sample["reactor_temp"], 3),
        "in_reactor_restime_s": round(sample["reactor_restime"], 1),
        "in_meohcol_stages": sample["meohcol_stages"],
        "in_meohcol_rr": round(sample["meohcol_rr"], 4),
        "in_meohcol_dist_kgs": round(sample["meohcol_dist"], 6),
        "in_meohcol_feed_stage": sample["meohcol_feed_stage"],
        "in_washcol_stages": sample["washcol_stages"],
        "in_estcol_stages": sample["estcol_stages"],
        "in_estcol_rr": round(sample["estcol_rr"], 4),
        "in_estcol_bottom_kgs": round(sample["estcol_bottom"], 6),
        "in_estcol_feed_stage": sample["estcol_feed_stage"],
        "in_neutr_temp_K": round(sample["neutr_temp"], 3),
        "in_glycrcol_stages": sample["glycrcol_stages"],
        "in_glycrcol_rr": round(sample["glycrcol_rr"], 4),
        "in_glycrcol_bottom_kgs": round(sample["glycrcol_bottom"], 6),
        "in_glycrcol_feed_stage": sample["glycrcol_feed_stage"],
        "in_hx1_temp_K": round(sample["hx1_temp"], 3),
        "in_b2_temp_K": round(sample["b2_temp"], 3),
        "in_hx2_temp_K": round(sample["hx2_temp"], 3),
    }