"""Run the eval: ask the AI for an itinerary for every trip in the dataset,
grade each one, and print (and save) a report.

Needs the MCP server running and OPENAI_API_KEY set, exactly like the app.
It makes one real OpenAI request per trip, so start small:

    python -m evals.run_evals --limit 3          # first 3 trips
    python -m evals.run_evals --tag edge         # only the edge cases
    python -m evals.run_evals                    # all 30 trips
"""

import argparse
import asyncio
import json
import logging
import time
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from app import config
from app.services.itinerary_service import PROMPT_VERSION, generate_itinerary
from evals.dataset import EvalCase, load_cases
from evals.graders import CheckResult, grade

RESULTS_DIR = Path(__file__).parent / "results"


@dataclass
class CaseResult:
    case_id: str
    tags: list[str]
    seconds: float
    error: str | None = None  # set when the AI call failed
    checks: list[CheckResult] = field(default_factory=list)
    plan: dict | None = None  # the itinerary, saved so you can read it later

    @property
    def passed_all(self) -> bool:
        return self.error is None and all(check.passed for check in self.checks)


async def run_case(case: EvalCase, model: str) -> CaseResult:
    """Generate and grade one itinerary. Errors are recorded, not raised,
    so one failed trip doesn't stop the whole run."""
    started = time.perf_counter()
    try:
        plan = await generate_itinerary(
            destination=case.destination,
            start_date=case.start_date(),
            end_date=case.end_date(),
            travelers=case.travelers,
            budget=case.budget,
            model=model,
        )
    except Exception as exc:  # noqa: BLE001 - any failure counts as a failed case
        return CaseResult(
            case.id, case.tags, time.perf_counter() - started, error=f"{type(exc).__name__}: {exc}"
        )

    return CaseResult(
        case_id=case.id,
        tags=case.tags,
        seconds=time.perf_counter() - started,
        checks=grade(plan, case),
        plan=plan.model_dump(mode="json"),
    )


async def run_all(cases: list[EvalCase], model: str, concurrency: int) -> list[CaseResult]:
    """Run several trips at the same time (but not too many, to respect rate limits)."""
    semaphore = asyncio.Semaphore(concurrency)
    done = 0

    async def run_one(case: EvalCase) -> CaseResult:
        nonlocal done
        async with semaphore:
            result = await run_case(case, model)
        done += 1
        status = "error" if result.error else ("pass" if result.passed_all else "fail")
        print(f"  [{done}/{len(cases)}] {case.id}: {status} ({result.seconds:.0f}s)")
        return result

    return await asyncio.gather(*(run_one(case) for case in cases))


def pass_rates(results: list[CaseResult]) -> dict[str, tuple[int, int]]:
    """For each check: (number passed, number of itineraries graded)."""
    rates: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for result in results:
        for check in result.checks:
            rates[check.name][1] += 1
            rates[check.name][0] += int(check.passed)
    return {name: (passed, total) for name, (passed, total) in rates.items()}


def percent(passed: int, total: int) -> str:
    return f"{100 * passed / total:5.1f}%" if total else "   n/a"


def format_report(results: list[CaseResult], model: str) -> str:
    total = len(results)
    errors = [r for r in results if r.error]
    fully_passed = sum(r.passed_all for r in results)
    average_seconds = sum(r.seconds for r in results) / total if total else 0

    lines = [
        f"Eval report: {total} trips, model {model}, prompt {PROMPT_VERSION}",
        "",
        f"Itineraries passing every check: {fully_passed}/{total} ({percent(fully_passed, total).strip()})",
        f"Errors (no itinerary): {len(errors)}",
        f"Average time per trip: {average_seconds:.0f}s",
        "",
        f"{'check':<44}{'pass rate':>10}   passed",
        "-" * 66,
    ]
    for name, (passed, graded) in pass_rates(results).items():
        lines.append(f"{name:<44}{percent(passed, graded):>10}   {passed}/{graded}")

    lines += ["", "By tag (itineraries passing every check):"]
    by_tag: dict[str, list[CaseResult]] = defaultdict(list)
    for result in results:
        for tag in result.tags:
            by_tag[tag].append(result)
    for tag in sorted(by_tag):
        group = by_tag[tag]
        passed = sum(r.passed_all for r in group)
        lines.append(f"  {tag:<20}{percent(passed, len(group)):>8}   {passed}/{len(group)}")

    flagged = [r.case_id for r in results if r.plan and not r.plan["fits_budget"]]
    lines += ["", f"Plans honestly flagged as over budget: {len(flagged)}"]
    lines += [f"  {case_id}" for case_id in flagged]
    failures = [r for r in results if not r.passed_all]
    if failures:
        lines += ["", "Failures:"]
        for result in failures:
            if result.error:
                lines.append(f"  {result.case_id}: ERROR {result.error}")
                continue
            for check in result.checks:
                if not check.passed:
                    lines.append(f"  {result.case_id}: {check.name}: {check.detail}")

    return "\n".join(lines)


def save_results(results: list[CaseResult], model: str, report: str) -> Path:
    """Save the report and every itinerary, so runs can be compared later."""
    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    name = f"{stamp}_{model}"  # e.g. 2026-12-13_17-13_gpt-6.1-terra
    # Add the extension as text: with_suffix() would treat ".1-terra" as an extension
    txt_path = RESULTS_DIR / f"{name}.txt"
    json_path = RESULTS_DIR / f"{name}.json"
    txt_path.write_text(report + "\n", encoding="utf-8")
    data = {"model": model, "results": [asdict(result) for result in results]}
    json_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return txt_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the itinerary eval.")
    parser.add_argument("--limit", type=int, help="only run the first N trips")
    parser.add_argument("--tag", help="only run trips with this tag, e.g. edge")
    parser.add_argument("--model", default=config.OPENAI_MODEL, help="OpenAI model to test")
    parser.add_argument("--concurrency", type=int, default=3, help="trips to run at the same time")
    args = parser.parse_args()

    # Keep the app's detailed logs quiet, so the progress lines are readable
    logging.basicConfig(level=logging.WARNING)

    cases = load_cases(tag=args.tag)
    if args.limit:
        cases = cases[: args.limit]
    if not cases:
        raise SystemExit("No trips match those options.")

    print(f"Running {len(cases)} trips with {args.model} ({args.concurrency} at a time)...")
    results = asyncio.run(run_all(cases, args.model, args.concurrency))

    report = format_report(results, args.model)
    print()
    print(report)
    saved = save_results(results, args.model, report)
    print(f"\nSaved: {saved} and the .json next to it")


if __name__ == "__main__":
    main()