"""Tests for comparing the LLM judge with human scores."""

from evals.judge_agreement import agreement_report, compare

VERDICT = {
    "cost_realism": {"reason": "Meals look copied.", "score": 3},
    "feasibility": {"reason": "Each day is compact.", "score": 5},
    "budget_use": {"reason": "Too frugal.", "score": 3},
}
JUDGED = {("run.json", "hong-kong-4d-solo"): VERDICT}


def label(**scores):
    return {"case_id": "hong-kong-4d-solo", "results": "run.json", **scores}


def test_compare_pairs_each_human_score_with_the_judge():
    rows = compare([label(cost_realism=3, feasibility=4, budget_use=5)], JUDGED)

    assert [(r["criterion"], r["human"], r["judge"]) for r in rows] == [
        ("cost_realism", 3, 3),
        ("feasibility", 4, 5),
        ("budget_use", 5, 3),
    ]


def test_labels_for_a_different_run_are_skipped():
    other_run = {"case_id": "hong-kong-4d-solo", "results": "other.json",
                 "cost_realism": 3, "feasibility": 4, "budget_use": 5}
    assert compare([other_run], JUDGED) == []


def test_agreement_report():
    rows = compare([label(cost_realism=3, feasibility=4, budget_use=5)], JUDGED)

    report = agreement_report(rows)

    assert "Judge vs human: 1 itineraries, 3 scores" in report
    assert "Exact agreement:     1/3 (33%)" in report
    assert "Within 1 point:      2/3 (67%)" in report
    # judge minus human: (0 + 1 - 2) / 3 = -0.3, so the judge is stricter
    assert "Average difference:  -0.3 (the judge is stricter than you)" in report
    assert "hong-kong-4d-solo budget_use: you 5, judge 3. Judge said: Too frugal." in report


def test_report_with_no_labels():
    assert "Nothing to compare yet" in agreement_report([])