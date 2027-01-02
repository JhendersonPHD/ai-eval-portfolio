import pytest

from wt4_key_chord_can import (canonicalize_chord, canonicalize_chords,
                               chord_modifiers, chords_equal, parse_chord)


def test_aliases_and_modifier_order():
    assert canonicalize_chord("Shift+Control+K") == "ctrl+shift+k"
    assert canonicalize_chord(["meta", "alt", "cmd", "x"]) == "alt+meta+x"
    assert canonicalize_chord("option+command+enter") == "alt+meta+enter"
    assert canonicalize_chord("ctrl+ctrl+shift+a") == "ctrl+shift+a"
    assert canonicalize_chord("  Ctrl + Shift + K  ") == "ctrl+shift+k"
    assert parse_chord("shift+ctrl+k") == (("ctrl", "shift"), "k")
    assert chord_modifiers("shift+alt+k") == ("alt", "shift")


def test_equality_and_set_canonicalization():
    assert chords_equal("Control+Shift+K", "ctrl+shift+k")
    assert not chords_equal("ctrl+k", "ctrl+shift+k")
    assert canonicalize_chords(["Shift+Control+K", "ctrl+shift+k", "alt+K"]) == [
        "alt+k", "ctrl+shift+k"]


def test_bare_key_and_errors():
    assert canonicalize_chord("k") == "k"
    assert canonicalize_chord("Escape") == "escape"
    for bad in ("", "ctrl+shift", "ctrl+k+j", 42, []):
        with pytest.raises(ValueError):
            canonicalize_chord(bad)
