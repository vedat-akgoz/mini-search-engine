from app.search.scorer import compute_score


def test_compute_score_with_full_coverage_and_title_matches():
    result = compute_score(
        matched_query_terms=2,
        total_query_terms=2,
        title_matches=1,
        body_frequency_sum=4,
        depth=1,
    )

    assert result.title_bonus == 10
    assert result.body_score == 4
    assert result.coverage_bonus == 5
    assert result.depth_bonus == 2
    assert result.score == 21


def test_compute_score_without_full_coverage():
    result = compute_score(
        matched_query_terms=1,
        total_query_terms=3,
        title_matches=0,
        body_frequency_sum=2,
        depth=5,
    )

    assert result.title_bonus == 0
    assert result.body_score == 2
    assert result.coverage_bonus == 0
    assert result.depth_bonus == 0
    assert result.score == 2