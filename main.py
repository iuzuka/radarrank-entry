#!/usr/bin/env python3
"""Rank growing games from a snapshot of daily visit history.

Usage: python3 main.py <case-id>
Reads /input/<case>.in and writes /output/<case>.out.
Python 3.13 standard library only.
"""

import json
import sys
from pathlib import Path
from statistics import median


def load_case(case_id: str) -> dict:
    with open(f"/input/{case_id}.in", "r", encoding="utf-8") as fh:
        return json.load(fh)


def trailing_sum(values: list, start: int, end: int) -> int:
    """Sum of values[start:end], treating missing history as zero."""
    return sum(values[start:end])


def compute_drift(games: list) -> float:
    ratios = []
    for game in games:
        dv = game.get("daily_visits") or []
        if len(dv) < 14:
            continue
        recent = sum(dv[-7:])
        prior = sum(dv[-14:-7])
        if prior >= 300 and recent >= 300:
            ratios.append(recent / prior)
    if not ratios:
        return 1.0
    return median(ratios)


def candidate_metrics(game: dict) -> tuple | None:
    dv = game.get("daily_visits") or []
    if len(dv) < 14:
        return None
    recent = sum(dv[-7:])
    prior = sum(dv[-14:-7])
    mid_recent = sum(dv[-5:])
    mid_prior = sum(dv[-10:-5])
    g7 = recent / max(prior, 1)
    g5 = mid_recent / max(mid_prior, 1)
    rate = recent / 7
    return g7, g5, rate


def is_candidate(game: dict, metrics: tuple | None) -> bool:
    if game.get("visits", 0) >= 25000:
        return False

    if metrics is not None:
        g7, g5, rate = metrics
        if 1.5 <= g5 <= 6.5 and 1.6 <= g7 <= 5.0 and rate >= 100:
            return True
        if 1.15 <= g7 <= 1.6 and g5 >= 1.1 and rate >= 60:
            return True

    dv = game.get("daily_visits") or []
    if dv and game.get("days_since_release", 10**9) <= 5 and 190 <= dv[-1] <= 1500:
        return True

    return False


def strength(game: dict, metrics: tuple) -> float:
    _g7, g5, rate = metrics
    g7 = _g7
    visits = game.get("visits", 0)
    fav = game.get("favorites", 0) / max(visits, 1)
    stick = (
        1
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
    if all(len(game.get("daily_visits") or []) < 14 for game in games):
        return []

    drift = compute_drift(games)
    if drift < 0.92:
        return []

    scored = []
    for game in games:
        metrics = candidate_metrics(game)
        if not is_candidate(game, metrics):
            continue
        scored.append((strength(game, metrics), str(game.get("id", ""))))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _score, game_id in scored[: pick_count(drift)]]


def resolve_case_id() -> str | None:
    """Use the argv case id, else the single /input/*.in file's basename."""
    if len(sys.argv) >= 2:
        return sys.argv[1]
    inputs = sorted(Path("/input").glob("*.in"))
    if len(inputs) != 1:
        return None
    return inputs[0].stem


def main() -> int:
    case_id = resolve_case_id()
    if case_id is None:
        print("usage: main.py <case-id> (or exactly one /input/*.in)", file=sys.stderr)
        return 2

    data = load_case(case_id)
    ranked = rank(data.get("games") or [])

    with open(f"/output/{case_id}.out", "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}, separators=(",", ":")) + "\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
