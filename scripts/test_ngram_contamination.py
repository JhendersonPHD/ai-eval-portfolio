import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ngram_contamination as cli  # noqa: E402

TRAIN = ["alpha beta gamma delta"]
EVAL = ["alpha beta gamma delta", "alpha beta epsilon zeta", "totally fresh words here"]


def test_bigram_fractions_and_aggregate():
    r = cli.analyze(TRAIN, EVAL, n=2, threshold=0.5)
    # doc0: 3/3 bigrams matched -> 1.0; doc1: 1/3 (alpha beta) -> 1/3; doc2: 0/3
    assert [d["fraction"] for d in r["docs"]] == [1.0, 1 / 3, 0.0]
    assert [d["flagged"] for d in r["docs"]] == [True, False, False]
    assert r["contamination"] == 4 / 9 and r["n_flagged"] == 1 and r["n_any_match"] == 2
    assert r["n_train_ngrams"] == 3 and r["total_eval_ngrams"] == 9


def test_unigram_and_short_doc():
    r = cli.analyze(["alpha beta"], ["alpha gamma", "alpha"], n=1, threshold=0.5)
    assert r["docs"][0]["fraction"] == 0.5 and r["docs"][0]["flagged"] is True
    assert r["docs"][1]["ngrams"] == 1 and r["docs"][1]["fraction"] == 1.0
    short = cli.analyze(["alpha beta gamma"], ["alpha"], n=8)
    assert short["docs"][0]["ngrams"] == 0 and short["docs"][0]["fraction"] == 0.0


def test_validation():
    for kwargs in ({"n": 0}, {"n": 2, "threshold": 1.5}):
        try:
            cli.analyze(TRAIN, EVAL, **kwargs)
        except ValueError:
            pass
        else:
            raise AssertionError(kwargs)
    try:
        cli.analyze([], EVAL)
    except ValueError:
        pass
    else:
        raise AssertionError("empty train must raise")


def _write(tmp_path, name, lines):
    f = tmp_path / name
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f


def test_cli_json_plain_and_exit_codes(tmp_path):
    train, ev = _write(tmp_path, "train.txt", TRAIN), _write(tmp_path, "eval.txt", EVAL)
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--train", str(train),
                        "--eval", str(ev), "--ngram", "2", "--json"], capture_output=True, text=True)
    assert j.returncode == 2, j.stderr
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/ngram-contamination/v1"
    assert payload["n_flagged"] == 1
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--train", str(train),
                            "--eval", str(ev), "--ngram", "2"], capture_output=True, text=True)
    assert plain.returncode == 2 and "FLAGGED eval[0]" in plain.stdout
    clean = subprocess.run([sys.executable, str(Path(cli.__file__)), "--train", str(train),
                            "--eval", str(_write(tmp_path, "clean.txt", ["zzz yyy xxx"])),
                            "--ngram", "2"], capture_output=True, text=True)
    assert clean.returncode == 0


def test_cli_errors(tmp_path):
    train = _write(tmp_path, "train.txt", TRAIN)
    assert subprocess.run([sys.executable, str(Path(cli.__file__)), "--train", str(train),
                           "--eval", str(tmp_path / "nope.txt")], capture_output=True, text=True).returncode == 1
    assert subprocess.run([sys.executable, str(Path(cli.__file__)), "--train", str(train),
                           "--eval", str(_write(tmp_path, "e.txt", EVAL)),
                           "--ngram", "0"], capture_output=True, text=True).returncode == 1
