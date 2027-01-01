import pytest

from screenshot_hash_ded import (
    SCHEMA, Frame, ahash, dhash, group_screenshots, hamming,
    hash_pgm, make_frame,
)


def grid(fn, w=16, h=16):
    return [[fn(x, y) for x in range(w)] for y in range(h)]


BLACK = grid(lambda x, y: 0)
WHITE = grid(lambda x, y: 255)
HALF = grid(lambda x, y: 255 if x < 8 else 0)  # bright left half
NOISY = grid(lambda x, y: (x * 37 + y * 91) % 256)


def test_ahash_identical_and_extremes():
    assert ahash(BLACK) == ahash(BLACK)
    # Uniform images all hash to 0 (none above mean); gradients differ.
    assert ahash(HALF) != ahash(BLACK) and ahash(HALF) != 0
    assert ahash(BLACK) == 0  # all equal -> none above mean

def test_dhash_distinguishes_orientation():
    flipped = grid(lambda x, y: 255 if x >= 8 else 0)
    assert dhash(HALF) != dhash(flipped)
    assert dhash(HALF) == dhash(HALF)


def test_hamming_bounds_and_symmetry():
    assert hamming(0, 0) == 0
    assert hamming(0, (1 << 64) - 1) == 64
    assert hamming(0b1010, 0b1100) == hamming(0b1100, 0b1010) == 2
    with pytest.raises(ValueError):
        hamming(1 << 64, 0)


def test_validation_rejects_ragged_and_bad_values():
    with pytest.raises(ValueError):
        ahash([[0, 1], [0]])
    with pytest.raises(ValueError):
        ahash([[256]])
    with pytest.raises(ValueError):
        ahash([])


def test_grouping_clusters_identical_and_separates_distinct():
    frames = [make_frame("a", HALF), make_frame("b", HALF),
              make_frame("c", NOISY), make_frame("d", BLACK)]
    report = group_screenshots(frames, threshold=6)
    assert report["schema"] == SCHEMA
    assert report["stats"] == {"frames": 4, "groups": 3, "duplicate_frames": 1,
                               "stagnant_runs": 1, "max_run_length": 2}
    assert report["groups"][0] == {"representative": "a",
                                   "members": ["a", "b"], "size": 2}
    assert report["stagnant_runs"][0]["indices"] == [0, 1]


def test_stagnant_run_breaks_on_change_and_threshold_zero():
    frames = [make_frame(n, HALF) for n in ("s1", "s2", "s3")]
    frames.append(make_frame("change", NOISY))
    frames.append(make_frame("s4", HALF))
    report = group_screenshots(frames, threshold=0)
    assert report["stagnant_runs"] == [
        {"start": "s1", "end": "s3", "length": 3, "indices": [0, 1, 2]}]
    assert report["stats"]["groups"] == 2  # all HALF transitive, NOISY alone


def test_dhash_method_and_bad_args():
    frames = [make_frame("h1", HALF, method="dhash"),
              make_frame("h2", HALF, method="dhash")]
    assert group_screenshots(frames, method="dhash")["stats"]["groups"] == 1
    with pytest.raises(ValueError):
        group_screenshots(frames, threshold=65)
    with pytest.raises(ValueError):
        group_screenshots(frames, method="phash")
    with pytest.raises(ValueError):
        make_frame("x", BLACK, method="phash")


def test_hash_pgm_roundtrip_and_errors():
    payload = bytes([0] * (2 * 2))
    a, d = hash_pgm(b"P5\n2 2\n255\n" + payload)
    assert (a, d) == (ahash([[0, 0], [0, 0]]), dhash([[0, 0], [0, 0]]))
    with pytest.raises(ValueError):
        hash_pgm(b"P2\n2 2\n255\n0 0 0 0")
    with pytest.raises(ValueError):
        hash_pgm(b"P5\n2 2\n255\n\x00")


def test_empty_input():
    report = group_screenshots([])
    assert report["groups"] == [] and report["stats"]["frames"] == 0
    assert report["stats"]["max_run_length"] == 0
