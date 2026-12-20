"""Check the LLM judge against a human (you).

The judge is another AI, so its scores mean something only if they agree with
a careful human. Workflow:

    1. Read an itinerary WITHOUT seeing the judge's scores:
           python -m evals.judge_agreement show hong-kong-4d-solo
    2. Score it yourself (1-5 per criterion, same rubric as the judge) and add a
       line to evals/human_labels.jsonl
    3. Compare your scores with the judge's:
           python -m evals.judge_agreement compare
"""

import argparse
import json
from pathlib import Path

from app.schemas.itinerary import ItineraryPlan
from app.services.itinerary_format import plan_to_text
from evals.judge import CRITERIA

EVALS_DIR = Path(__file__).parent
RESULTS_DIR = EVALS_DIR / "results"
LABELS_PATH = EVALS_DIR / "human_labels.jsonl"


def latest_results_file() -> Path:
    files = sorted(RESULTS_DIR.glob("*.json"))
    if not files:
        raise SystemExit("No eval results yet. Run: python -m evals.run_evals --judge")
    return files[-1]


def load_results(path: Path) -> dict[str, dict]:
    """Every result in one eval run, by trip id."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {result["case_id"]: result for result in data["results"]}


def load_labels(path: Path = LABELS_PATH) -> list[dict]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def compare(labels: list[dict], judged: dict[tuple[str, str], dict]) -> list[dict]:
    """Pair each human score with the judge's score for the same itinerary.

    `judged` maps (results file name, case id) to that trip's judge verdict.
    Returns one row per criterion: case, criterion, human, judge, judge's reason.
    """
    rows = []
    for label in labels:
        verdict = judged.get((label["results"], label["case_id"]))
        if verdict is None:
            continue  # this itinerary was not judged, so there is nothing to compare
        for name in CRITERIA:
            rows.append({
                "case_id": label["case_id"],
                "criterion": name,
                "human": label[name],
                "judge": verdict[name]["score"],
                "reason": verdict[name]["reason"],
            })
    return rows


def agreement_report(rows: list[dict]) -> str:
    if not rows:
        return "Nothing to compare yet: add your scores to evals/human_labels.jsonl"

    total = len(rows)
    exact = sum(row["human"] == row["judge"] for row in rows)
    within_one = sum(abs(row["human"] - row["judge"]) <= 1 for row in rows)
    difference = sum(row["judge"] - row["human"] for row in rows) / total
    trips = len({row["case_id"] for row in rows})

    lines = [
        f"Judge vs human: {trips} itineraries, {total} scores",
        "",
        f"  {'criterion':<16}{'you':>6}{'judge':>7}",
    ]
    for name in CRITERIA:
        group = [row for row in rows if row["criterion"] == name]
        if group:
            human = sum(row["human"] for row in group) / len(group)
            judge = sum(row["judge"] for row in group) / len(group)
            lines.append(f"  {name:<16}{human:>6.1f}{judge:>7.1f}")

    if difference > 0:
        leaning = "the judge is kinder than you"
    elif difference < 0:
        leaning = "the judge is stricter than you"
    else:
        leaning = "no overall lean"
    lines += [
        "",
        f"Exact agreement:     {exact}/{total} ({100 * exact / total:.0f}%)",
        f"Within 1 point:      {within_one}/{total} ({100 * within_one / total:.0f}%)",
        f"Average difference:  {difference:+.1f} ({leaning})",
    ]

    disagreements = sorted(
        (row for row in rows if abs(row["human"] - row["judge"]) >= 2),
        key=lambda row: -abs(row["human"] - row["judge"]),
    )
    if disagreements:
        lines += ["", "Disagreements of 2 points or more:"]
        for row in disagreements:
            lines.append(
                f"  {row['case_id']} {row['criterion']}: you {row['human']}, judge {row['judge']}. "
                f"Judge said: {row['reason']}"
            )
    return "\n".join(lines)


def show(case_id: str, path: Path) -> None:
    result = load_results(path).get(case_id)
    if result is None or result["plan"] is None:
        raise SystemExit(f"No itinerary for {case_id} in {path.name}")
    print(f"Trip: {case_id}   (results file: {path.name})\n")
    print(plan_to_text(ItineraryPlan.model_validate(result["plan"])))
    print(f'\nYour label line: {{"case_id": "{case_id}", "results": "{path.name}", '
          '"cost_realism": ?, "feasibility": ?, "budget_use": ?}')


def run_compare() -> None:
    labels = load_labels()
    judged = {}
    for file_name in {label["results"] for label in labels}:
        path = RESULTS_DIR / file_name
        if not path.exists():
            print(f"Skipping {file_name}: file not found")
            continue
        for case_id, result in load_results(path).items():
            if result.get("judge"):
                judged[(file_name, case_id)] = result["judge"]
    print(agreement_report(compare(labels, judged)))


def main() -> None:
    parser = argparse.ArgumentParser(description="Check the LLM judge against your own scores.")
    commands = parser.add_subparsers(dest="command", required=True)
    show_parser = commands.add_parser("show", help="print an itinerary without the judge's scores")
    show_parser.add_argument("case_id")
    show_parser.add_argument("--results", help="results .json file (default: the newest)")
    commands.add_parser("compare", help="compare your scores with the judge's")
    args = parser.parse_args()

    if args.command == "show":
        path = RESULTS_DIR / args.results if args.results else latest_results_file()
        show(args.case_id, path)
    else:
        run_compare()


if __name__ == "__main__":
    main()