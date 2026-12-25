from eval.metrics import bootstrap_ci, mrr, paired_bootstrap_diff, recall_at_k

# Ranks of the first chunk holding the evidence; None means not found in the top 10.
RANKS = [1, 2, None, 5, 1]


def test_recall_at_k_counts_ranks_within_k():
    assert recall_at_k(RANKS, 1) == 2 / 5
    assert recall_at_k(RANKS, 5) == 4 / 5


def test_mrr_scores_not_found_as_zero():
    assert mrr(RANKS) == (1 + 1 / 2 + 0 + 1 / 5 + 1) / 5


def test_bootstrap_ci_contains_the_estimate_and_is_reproducible():
    low, high = bootstrap_ci(RANKS, mrr, seed=0)
    assert low <= mrr(RANKS) <= high
    assert (low, high) == bootstrap_ci(RANKS, mrr, seed=0)


def test_bootstrap_ci_is_a_single_point_when_every_question_agrees():
    assert bootstrap_ci([1, 1, 1, 1], mrr) == (1.0, 1.0)


def test_paired_difference_of_identical_systems_is_exactly_zero():
    assert paired_bootstrap_diff(RANKS, RANKS, mrr) == (0.0, 0.0, 0.0)


def test_paired_difference_sign():
    better = [1, 1, 1, 1, 1]
    diff, low, high = paired_bootstrap_diff(better, RANKS, mrr)
    assert diff > 0 and low >= 0


def test_first_rank_needs_every_evidence_group_and_the_right_document():
    from eval.metrics import first_rank
    chunks = [{"doc_id": "other", "text": "900K steps"},
              {"doc_id": "doc", "text": "trained for 900K steps"},
              {"doc_id": "doc", "text": "on 12 GPUs"}]
    assert first_rank(chunks, [["900k steps"]], "doc") == 2            # rank 1 is the wrong document
    assert first_rank(chunks, [["900k steps"], ["12 gpus"]], "doc") == 3  # needs both facts
    assert first_rank(chunks, [["batch size"]], "doc") is None
