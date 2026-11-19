"""The nested configuration choice of C4: the lowest inner log-loss, ties within 1% go to the simpler configuration."""

import pytest
from training.experiments.classifier import _select

pytestmark = pytest.mark.unit


def test_the_lowest_score_wins_when_nothing_ties() -> None:
    scores = {(7, 1000, 150): 0.50, (15, 200, 400): 0.40, (7, 200, 150): 0.60}
    assert _select(scores) == (15, 200, 400)


def test_configurations_within_one_percent_tie_and_the_simpler_wins() -> None:
    scores = {(15, 200, 400): 0.4000, (7, 1000, 150): 0.4030, (15, 1000, 150): 0.4020}
    # all three are within 1% of 0.4000: fewest leaves, then fewest trees
    assert _select(scores) == (7, 1000, 150)


def test_a_further_tie_goes_to_the_more_regularised_leaf_size() -> None:
    scores = {(7, 200, 150): 0.4000, (7, 1000, 150): 0.4001}
    assert _select(scores) == (7, 1000, 150)
