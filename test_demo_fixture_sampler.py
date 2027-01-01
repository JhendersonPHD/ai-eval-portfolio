import json

import pytest

from demo_fixture_sampler import (SampleError, build_demo_fixture,
                                  redact_text, redact_value, sample_fixture,
                                  to_json)

DATA = [{"id": i, "note": f"case {i}", "api_key": f"sk-{i:08d}x"}
        for i in range(10)]


def test_redact_text_and_value():
    assert redact_text("key sk-abcdefgh1234 on 192.168.1.20 via op://a/b") \
        == "key REDACTED on REDACTED via REDACTED"
    assert redact_value({"api_key": "x", "n": 3, "nested": [{"token": "t"}]}) \
        == {"api_key": "REDACTED", "n": 3, "nested": [{"token": "REDACTED"}]}
    assert redact_value(42) == 42 and redact_value(None) is None


def test_sample_first_and_input_untouched():
    sample = sample_fixture(DATA, limit=2)
    assert [item["id"] for item in sample] == [0, 1]
    assert sample[0]["api_key"] == "REDACTED"
    assert DATA[0]["api_key"] == "sk-00000000x"  # input not mutated


def test_sample_strided_and_random_deterministic():
    strided = sample_fixture(DATA, limit=3, strategy="strided")
    assert [item["id"] for item in strided] == [0, 4, 9]  # round(0, 4.5->4, 9)
    assert sample_fixture(DATA, limit=3, strategy="random", seed=7) \
        == sample_fixture(DATA, limit=3, strategy="random", seed=7)
    assert len({item["id"] for item in
                sample_fixture(DATA, limit=4, strategy="random", seed=1)}) == 4


def test_sample_validation():
    for kwargs in ({"limit": 0}, {"limit": 11}, {"limit": 2, "strategy": "all"},
                   {"limit": 2, "seed": "x"}):
        with pytest.raises(SampleError):
            sample_fixture(DATA, **kwargs)
    with pytest.raises(SampleError):
        sample_fixture([], limit=1)


def test_build_demo_fixture_envelope():
    fixture = build_demo_fixture(DATA, name="cs13-demo", limit=2)
    assert fixture["schema"] == "l3-portfolio/demo-fixture/v1"
    assert fixture["total"] == 10 and fixture["sampled"] == 2
    assert fixture["strategy"] == "first" and fixture["seed"] == 0
    assert json.loads(to_json(fixture))["name"] == "cs13-demo"
    with pytest.raises(SampleError):
        build_demo_fixture(DATA, name="L2 GlassThorn demo", limit=1)
