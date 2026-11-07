"""CER/WER and read-back success. Pure functions, synthetic data only."""
from __future__ import annotations

import sys
import unicodedata


def _norm(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).split())


def _lev(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def cer(ref: str, hyp: str) -> float:
    r, h = _norm(ref), _norm(hyp)
    return _lev(r, h) / len(r) if r else float(bool(h))


def wer(ref: str, hyp: str) -> float:
    r, h = _norm(ref).split(), _norm(hyp).split()
    return _lev(r, h) / len(r) if r else float(bool(h))


def corpus(refs: list[str], hyps: list[str], fn) -> float:
    """Length-weighted corpus error rate."""
    assert len(refs) == len(hyps)
    unit = (lambda s: len(_norm(s))) if fn is cer else (lambda s: len(_norm(s).split()))
    tot = sum(unit(r) for r in refs)
    err = sum(fn(r, h) * unit(r) for r, h in zip(refs, hyps))
    return err / tot if tot else 0.0


def readback_success(expected: list[str], heard: list[str], max_cer: float = 0.1) -> float:
    """Share of owner names whose TTS read-back, re-transcribed, matches within max_cer."""
    assert len(expected) == len(heard)
    if not expected:
        return 0.0
    return sum(cer(e, h) <= max_cer for e, h in zip(expected, heard)) / len(expected)


def _lines(p):
    return open(p, encoding="utf-8").read().splitlines()


if __name__ == "__main__":
    ref, hyp = _lines(sys.argv[1]), _lines(sys.argv[2])
    print(f"CER={corpus(ref, hyp, cer):.4f} WER={corpus(ref, hyp, wer):.4f}")
    if len(sys.argv) == 3:
        print(f"READBACK={readback_success(ref, hyp):.4f}")
