"""Near-duplicate screenshot grouping via compact perceptual hashes.

Pure Python, stdlib only. No CLI wrapper, no image libraries: callers
pass grayscale pixel grids (sequences of rows of ints 0-255, e.g. from
PIL/PNG decoding upstream) or raw PGM (P5) bytes.

Two 64-bit hashes:
- ``ahash``: 8x8 downsample vs mean luminance.
- ``dhash``: 9x8 downsample, horizontal-gradient bits.

``group_screenshots`` clusters frames whose Hamming distance is within
``threshold`` (transitive, via union-find) and flags *stagnant runs*:
maximal consecutive frames all within threshold of the run's first
frame (UI did not visibly change). Report schema
``l3-portfolio/screenshot-hash-ded/v1``.
"""
from dataclasses import dataclass

SCHEMA = "l3-portfolio/screenshot-hash-ded/v1"
HASH_BITS = 64


def _validate(pixels):
    if not pixels or not pixels[0]:
        raise ValueError("pixels must be a non-empty 2D grid")
    width = len(pixels[0])
    for row in pixels:
        if len(row) != width:
            raise ValueError("pixels rows must all have equal length")
        for v in row:
            if not isinstance(v, int) or not 0 <= v <= 255:
                raise ValueError("pixel values must be ints in 0..255")
    return len(pixels), width


def _downsample(pixels, out_w, out_h):
    """Area-average downsample to out_w x out_h (deterministic)."""
    height, width = _validate(pixels)
    out = []
    for oy in range(out_h):
        y0, y1 = oy * height // out_h, max(oy * height // out_h + 1, (oy + 1) * height // out_h)
        row = []
        for ox in range(out_w):
            x0, x1 = ox * width // out_w, max(ox * width // out_w + 1, (ox + 1) * width // out_w)
            total = count = 0
            for y in range(y0, min(y1, height)):
                for x in range(x0, min(x1, width)):
                    total += pixels[y][x]; count += 1
            row.append(total // count if count else 0)
        out.append(row)
    return out


def ahash(pixels):
    """64-bit average hash (8x8 vs mean). Returns int."""
    small = _downsample(pixels, 8, 8)
    mean = sum(sum(r) for r in small) / 64.0
    bits = 0
    for row in small:
        for v in row:
            bits = (bits << 1) | (1 if v > mean else 0)
    return bits


def dhash(pixels):
    """64-bit difference hash (9x8 horizontal gradients). Returns int."""
    small = _downsample(pixels, 9, 8)
    bits = 0
    for row in small:
        for x in range(8):
            bits = (bits << 1) | (1 if row[x] > row[x + 1] else 0)
    return bits


def hamming(a, b):
    """Bit distance between two hashes; validates 64-bit range."""
    for h in (a, b):
        if not isinstance(h, int) or not 0 <= h < (1 << HASH_BITS):
            raise ValueError("hashes must be ints in 0..2**64-1")
    return bin(a ^ b).count("1")


def hash_pgm(data):
    """Parse binary PGM (P5) bytes -> (ahash, dhash)."""
    if not isinstance(data, (bytes, bytearray)) or data[:2] != b"P5":
        raise ValueError("expected binary PGM (P5) bytes")
    tokens, idx = [], 2
    while len(tokens) < 3:
        while idx < len(data) and chr(data[idx]).isspace():
            idx += 1
        if idx < len(data) and data[idx:idx + 1] == b"#":
            while idx < len(data) and data[idx] not in (10, 13):
                idx += 1
            continue
        start = idx
        while idx < len(data) and not chr(data[idx]).isspace():
            idx += 1
        tokens.append(data[start:idx].decode("ascii"))
    width, height, maxval = int(tokens[0]), int(tokens[1]), int(tokens[2])
    idx += 1  # single whitespace after maxval
    raw = bytes(data[idx:idx + width * height])
    if len(raw) != width * height:
        raise ValueError("PGM payload shorter than width*height")
    if maxval != 255:
        raw = bytes(round(v * 255 / maxval) for v in raw)
    pixels = [list(raw[y * width:(y + 1) * width]) for y in range(height)]
    return ahash(pixels), dhash(pixels)


@dataclass(frozen=True)
class Frame:
    name: str
    ahash: int
    dhash: int


def make_frame(name, pixels, *, method="ahash"):
    if method == "ahash":
        return Frame(name, ahash(pixels), 0)
    if method == "dhash":
        return Frame(name, 0, dhash(pixels))
    raise ValueError("method must be 'ahash' or 'dhash'")


def _hash_of(frame, method):
    return frame.ahash if method == "ahash" else frame.dhash


def group_screenshots(frames, *, threshold=6, method="ahash"):
    """Cluster frames by hash distance <= threshold (transitive).

    Returns ``{schema, method, threshold, groups, stagnant_runs,
    stats}``. Groups are ordered by first appearance; each group lists
    member names in input order and its representative (first member).
    Stagnant runs are maximal consecutive runs where every frame is
    within threshold of the run's first frame.
    """
    if not isinstance(threshold, int) or not 0 <= threshold <= HASH_BITS:
        raise ValueError("threshold must be int in 0..64")
    if method not in ("ahash", "dhash"):
        raise ValueError("method must be 'ahash' or 'dhash'")
    frames = list(frames)
    hashes = [_hash_of(f, method) for f in frames]
    parent = list(range(len(frames)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x

    for i in range(len(frames)):
        for j in range(i + 1, len(frames)):
            if hamming(hashes[i], hashes[j]) <= threshold:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)

    by_root = {}
    for i, f in enumerate(frames):
        by_root.setdefault(find(i), []).append(i)
    groups = []
    for members in sorted(by_root.values(), key=lambda m: m[0]):
        groups.append({
            "representative": frames[members[0]].name,
            "members": [frames[i].name for i in members],
            "size": len(members),
        })

    runs = []
    i = 0
    while i < len(frames):
        j = i + 1
        while j < len(frames) and hamming(hashes[i], hashes[j]) <= threshold:
            j += 1
        if j - i >= 2:
            runs.append({"start": frames[i].name, "end": frames[j - 1].name,
                         "length": j - i, "indices": list(range(i, j))})
        i = j
    return {
        "schema": SCHEMA, "method": method, "threshold": threshold,
        "groups": groups, "stagnant_runs": runs,
        "stats": {"frames": len(frames), "groups": len(groups),
                  "duplicate_frames": len(frames) - len(groups),
                  "stagnant_runs": len(runs),
                  "max_run_length": max((r["length"] for r in runs), default=0)},
    }
