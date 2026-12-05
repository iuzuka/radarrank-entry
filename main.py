#!/usr/bin/env python3
"""Rank fast-growing games from a 14-day visit snapshot.

Reads the single /input/*.in JSON object and writes /output/<case>.out as
compact one-line JSON: {"ranked":["g123",...]} plus a newline.
Python 3.13, standard library only. Takes no command-line arguments.
"""

import json
import sys
from pathlib import Path
from statistics import median

INPUT_DIR = Path("/input")
OUTPUT_DIR = Path("/output")

ELIGIBLE_VISITS = 25000


def find_case() -> Path:
    """Return the single /input/*.in file, failing loudly if there is not exactly one."""
    cases = sorted(INPUT_DIR.glob("*.in"))
    if len(cases) != 1:
        raise SystemExit(f"expected exactly one {INPUT_DIR}/*.in file, found {len(cases)}")
    return cases[0]


def load_snapshot(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def daily_visits(game: dict) -> list:
    return game.get("daily_visits") or []


def compute_drift(games: list) -> float:
    """Median growth ratio between the two trailing 7-day windows, default 1.0."""
    ratios = []
    for game in games:
        dv = daily_visits(game)
        if len(dv) < 14:
            continue
        recent = sum(dv[-7:])
        prior = sum(dv[-14:-7])
        if prior >= 300 and recent >= 300:
            ratios.append(recent / prior)
    if not ratios:
        return 1.0
    return median(ratios)


def growth_metrics(dv: list) -> tuple:
    """Return (g7, g5, rate); history shorter than the window counts missing days as zero."""
    recent = sum(dv[-7:])
    prior = sum(dv[-14:-7])
    mid_recent = sum(dv[-5:])
    mid_prior = sum(dv[-10:-5])
    g7 = recent / max(prior, 1)
    g5 = mid_recent / max(mid_prior, 1)
    rate = recent / 7
    return g7, g5, rate


def is_candidate(game: dict, g7: float, g5: float, rate: float) -> bool:
    if game.get("visits", 0) >= ELIGIBLE_VISITS:
        return False

    if 1.5 <= g5 <= 6.5 and 1.6 <= g7 <= 5.0 and rate >= 100:
        return True

    dv = daily_visits(game)
    if game.get("days_since_release", 10**9) <= 5 and dv and 190 <= dv[-1] <= 1500:
        return True

    if 1.15 <= g7 <= 1.6 and g5 >= 1.1 and rate >= 60:
        return True

    return False


def strength(game: dict, g7: float, g5: float, rate: float) -> float:
    visits = game.get("visits", 0)
    fav = game.get("favorites", 0) / max(visits, 1)
    stick = (
        1.0
        + 2.0 * min(fav, 0.06) / 0.06
        + 0.2 * max(game.get("avg_session_min", 0.0) - 12, 0) / 12
    )
    return min(rate, 1500) * min(g5 * g7, 5.0) * stick / max(100000 - visits, 1)


def pick_count(drift: float) -> int:
    if drift >= 1.15:
        return 10
    if drift >= 1.00:
        return 8
    return 3


def rank(games: list) -> list:
    # No usable history at all: nothing to forecast.
    if all(len(daily_visits(game)) < 14 for game in games):
        return []

    drift = compute_drift(games)
    if drift < 0.92:
        return []

    scored = []
    for game in games:
        g7, g5, rate = growth_metrics(daily_visits(game))
        if not is_candidate(game, g7, g5, rate):
            continue
        scored.append((strength(game, g7, g5, rate), str(game.get("id", ""))))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _score, game_id in scored[: pick_count(drift)]]


def main() -> int:
    case_path = find_case()
    snapshot = load_snapshot(case_path)
    ranked = rank(snapshot.get("games") or [])

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / f"{case_path.stem}.out"
    payload = json.dumps({"ranked": ranked}, separators=(",", ":")) + "\n"
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(payload)

    return 0


if __name__ == "__main__":
    sys.exit(main())
