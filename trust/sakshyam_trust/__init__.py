"""Sakshyam trust layer (Harishram B): extraction, privacy filter, dedup and Alert Passport."""
import tomllib
from pathlib import Path

CFG = tomllib.loads((Path(__file__).parent / "config.toml").read_text())
