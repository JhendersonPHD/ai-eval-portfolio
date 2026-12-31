"""W1584: all 8 launch packs — Part 3 A/B/C/D, X <=280, air-gap, Shorts spec."""
import re
from pathlib import Path

PACKS = Path(__file__).resolve().parents[1] / "site" / "content-packs"
EXPECTED = {
    "agent-zombie-trace-launch-pack.md", "cua-ruler-bench-launch-pack.md",
    "h3-video-eval-launch-pack.md", "jepa-occlusion-probe-launch-pack.md",
    "judge-drift-check-launch-pack.md", "kv-slo-bench-launch-pack.md",
    "mcp-firewall-scan-launch-pack.md", "rag-injection-fuzz-launch-pack.md",
}
RFC1918 = re.compile(r"\b(?:192\.168|10|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b")


def _x_posts(text: str) -> dict[int, str]:
    posts: dict[int, list[str]] = {}
    in_x, cur = False, None
    for line in text.splitlines():
        if line.startswith("### B. X"):
            in_x = True
            continue
        if in_x and line.startswith("### "):
            break
        if in_x:
            m = re.match(r"\*\*Post (\d+)", line)
            if m:
                cur = int(m.group(1))
                posts[cur] = []
            elif cur is not None and line.startswith("> "):
                posts[cur].append(line[2:])
    return {k: " ".join(v) for k, v in posts.items()}


def test_exactly_eight_launch_packs():
    assert {p.name for p in PACKS.glob("*-launch-pack.md")} == EXPECTED


def test_every_pack_has_all_four_channels_and_shorts_spec():
    for name in sorted(EXPECTED):
        text = (PACKS / name).read_text(encoding="utf-8")
        for heading in ("### A. LinkedIn", "### B. X", "### C. Hacker News", "### D. Reddit"):
            assert heading in text, f"{name}: missing {heading}"
        assert "Shorts/Reels" in text, f"{name}: no Shorts/Reels vertical-crop spec"
        assert "0 External Posts" in text, f"{name}: not staged offline"
        assert "MIT" in text and "stdlib" in text, f"{name}: missing MIT/stdlib grounding"


def test_x_threads_are_six_posts_each_within_280_chars():
    for name in sorted(EXPECTED):
        posts = _x_posts((PACKS / name).read_text(encoding="utf-8"))
        assert sorted(posts) == [1, 2, 3, 4, 5, 6], f"{name}: posts {sorted(posts)}"
        for n, body in posts.items():
            assert 0 < len(body) <= 280, f"{name} post {n}: {len(body)} chars"


def test_air_gap_no_l2_or_consulting_copy():
    for name in sorted(EXPECTED):
        text = (PACKS / name).read_text(encoding="utf-8")
        for banned in ("GlassThorn", "Glass Thorn", "consulting", "SOW"):
            assert banned not in text, f"{name}: {banned!r} leaks L2/consulting copy"
        assert not RFC1918.search(text), f"{name}: RFC1918 address present"
