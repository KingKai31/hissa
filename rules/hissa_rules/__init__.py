"""Deterministic Hindu succession rules engine (pure; no I/O beyond reading rule tables)."""
from .engine import compute
from .models import FamilyCase, SuccessionResult

__all__ = ["compute", "FamilyCase", "SuccessionResult"]
