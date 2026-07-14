import numpy as np

BOUNDS_CONTINUOUS = {
    "reactor_temp": (323.0, 363.0),
    "reactor_restime": (1800.0, 10800.0),
    "meohcol_rr": (1.5, 5.0),
    "meohcol_dist": (0.0222, 0.0556),
    "estcol_rr": (1.5, 4.0),
    "estcol_bottom": (0.0069, 0.0694),
    "neutr_temp": (298.0, 353.0),
    "glycrcol_rr": (1.5, 5.0),
    "glycrcol_bottom": (0.0139, 0.0417),
    "hx2_temp": (298.0, 363.0),
}

BOUNDS_INTEGER = {
    "meohcol_stages": (4, 10),
    "washcol_stages": (4, 10),
    "estcol_stages": (4, 10),
    "glycrcol_stages": (4, 10),
}

BASELINE = {
    "reactor_temp": 333.15,
    "reactor_restime": 3600.0,
    "meohcol_stages": 7,
    "meohcol_rr": 2.0,
    "meohcol_dist": 0.03083,
    "meohcol_feed_stage": 4,
    "washcol_stages": 6,
    "estcol_stages": 6,
    "estcol_rr": 1.0,
    "estcol_bottom": 0.02778,
    "estcol_feed_stage": 3,
    "neutr_temp": 333.15,
    "glycrcol_stages": 6,
    "glycrcol_rr": 2.0,
    "glycrcol_bottom": 0.02861,
    "glycrcol_feed_stage": 3,
    "hx1_temp": 333.15,
    "b2_temp": 298.15,
    "hx2_temp": 333.15,
}


def clamp_feed_stage(feed_stage, nstage):
    n = int(nstage)
    if n <= 2:
        return 2
    return max(2, min(int(feed_stage), n - 1))


def random_internal_feed_stage(nstage):
    n = int(nstage)
    if n <= 2:
        return 2
    return int(np.random.randint(2, n))


def sanitize_sample(sample):
    s = dict(sample)
    s["meohcol_feed_stage"] = clamp_feed_stage(s["meohcol_feed_stage"], s["meohcol_stages"])
    s["estcol_feed_stage"] = clamp_feed_stage(s["estcol_feed_stage"], s["estcol_stages"])
    s["glycrcol_feed_stage"] = clamp_feed_stage(s["glycrcol_feed_stage"], s["glycrcol_stages"])
    return s


def generate_sample():
    s = {}

    for name, (lo, hi) in BOUNDS_CONTINUOUS.items():
        s[name] = np.random.uniform(lo, hi)

    for name, (lo, hi) in BOUNDS_INTEGER.items():
        s[name] = int(np.random.randint(lo, hi + 1))

    s["hx1_temp"] = s["reactor_temp"]
    s["b2_temp"] = 298.15

    s["meohcol_feed_stage"] = random_internal_feed_stage(s["meohcol_stages"])
    s["estcol_feed_stage"] = random_internal_feed_stage(s["estcol_stages"])
    s["glycrcol_feed_stage"] = random_internal_feed_stage(s["glycrcol_stages"])

    return sanitize_sample(s)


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