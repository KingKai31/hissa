"""Scores the classifier on eval/cases. Run from casework/: python eval/score.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hissa_case  # noqa: E402,F401
from hissa_case.scoring import load_cases, score  # noqa: E402

if __name__ == "__main__":
    r = score(load_cases())
    print(json.dumps(r, indent=2))
    if not r["human_labelled"]:
        print("human_codes empty: kappa not computed (fill human_codes in eval/cases/*.yaml)")
