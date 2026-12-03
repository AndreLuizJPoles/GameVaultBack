"""Bayesian average ranking helpers.

score = (v / (v + m)) * R + (m / (v + m)) * C

Where:
- v = number of ratings for the game
- R = mean rating for the game
- m = prior strength (minimum votes weight); we use m = 10
- C = global mean rating across all local ratings
"""

from decimal import Decimal

BAYESIAN_M = 10


def bayesian_score(
    *,
    rating_count: int,
    rating_average: Decimal,
    global_mean: Decimal,
    m: int = BAYESIAN_M,
) -> Decimal:
    if rating_count < 0:
        raise ValueError("rating_count must be >= 0")
    if m < 0:
        raise ValueError("m must be >= 0")
    v = Decimal(rating_count)
    m_dec = Decimal(m)
    if v + m_dec == 0:
        return global_mean.quantize(Decimal("0.0001"))
    score = (v / (v + m_dec)) * rating_average + (m_dec / (v + m_dec)) * global_mean
    return score.quantize(Decimal("0.0001"))
