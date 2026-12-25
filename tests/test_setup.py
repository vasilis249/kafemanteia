import subprocess

import pytest

from kafemanteia import ROOT, load_config


def test_config_matches_the_project_rules():
    c = load_config()
    assert (c["detection"]["runs"], c["detection"]["min_runs"]) == (3, 2)
    assert (c["reading"]["min_symbols"], c["reading"]["max_symbols"]) == (3, 5)
    assert (c["reading"]["min_words"], c["reading"]["max_words"]) == (200, 300)
    assert set(c["weights"]["zone"]) == {"rim", "walls", "bottom", "handle", "saucer"}
    weights = [*c["weights"]["zone"].values(), *c["weights"]["size"].values()]
    assert all(w > 0 for w in weights)


@pytest.mark.parametrize(
    "path", ["photos/cup1/above.jpg", "eval/photos/c01/saucer.HEIC", "cup.png", "x/IMG_1.JPG", ".env"]
)
def test_photos_and_secrets_cannot_be_committed(path):
    result = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT)
    assert result.returncode == 0, f"{path} is not ignored by git"
