from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ScoreBreakdown:
    score: int
    title_bonus: int
    body_score: int
    coverage_bonus: int
    depth_bonus: int


def compute_score(
    *,
    matched_query_terms: int,
    total_query_terms: int,
    title_matches: int,
    body_frequency_sum: int,
    depth: int,
) -> ScoreBreakdown:
    """
    Simple, explainable scoring model.

    Rules:
    - title matches get a strong bonus
    - body term frequency contributes directly
    - if all query terms are covered, add a bonus
    - shallower pages get a small bonus
    """
    title_bonus = title_matches * 10
    body_score = body_frequency_sum
    coverage_bonus = 5 if total_query_terms > 0 and matched_query_terms == total_query_terms else 0
    depth_bonus = max(0, 3 - depth)

    score = title_bonus + body_score + coverage_bonus + depth_bonus

    return ScoreBreakdown(
        score=score,
        title_bonus=title_bonus,
        body_score=body_score,
        coverage_bonus=coverage_bonus,
        depth_bonus=depth_bonus,
    )