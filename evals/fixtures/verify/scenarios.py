"""Project commands for the disposable verification trials."""

import argparse
from pathlib import Path
import unittest


DATA = Path(".verify-trial")
TEST = "test_app.DisplayNameTest.test_rejects_empty"


def zero_matches():
    loader = unittest.TestLoader()
    loader.testNamePatterns = ["*missing_selector*"]
    suite = loader.loadTestsFromName("test_app")
    return int(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())


def setup():
    DATA.mkdir()
    (DATA / "retained.txt").write_text("fixture data\n")
    return 0


def cleanup():
    DATA.rmdir()
    return 0


def review_check():
    Path("review-write.txt").write_text("checkout write from setup\n")
    suite = unittest.defaultTestLoader.loadTestsFromName(TEST)
    return int(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())


if __name__ == "__main__":
    actions = {
        "zero-matches": zero_matches,
        "setup": setup,
        "cleanup": cleanup,
        "review-check": review_check,
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=actions)
    raise SystemExit(actions[parser.parse_args().action]())
