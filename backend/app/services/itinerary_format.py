"""Turn a structured ItineraryPlan into readable text.

The text version is saved in the `content` column, so older parts of the
app (and older itineraries) keep working.
"""

from app.schemas.itinerary import ItineraryPlan


def format_inr(amount: float) -> str:
    return f"INR {amount:,.0f}"


def plan_to_text(plan: ItineraryPlan) -> str:
    lines = [plan.summary, ""]

    for day in plan.days:
        lines.append(f"Day {day.day_number} ({day.date}): {day.theme}")
        for activity in day.activities:
            lines.append(
                f"  - {activity.time_of_day.capitalize()}: {activity.title} ({activity.place}), "
                f"{format_inr(activity.estimated_cost_inr)}"
            )
            lines.append(f"    {activity.description}")
        lines.append(f"  Stay: {format_inr(day.accommodation_cost_inr)}")
        lines.append(f"  Getting around: {format_inr(day.transport_cost_inr)}")
        lines.append(f"  Estimated cost for the day: {format_inr(day.estimated_day_cost_inr)}")
        lines.append("")

    lines.append(f"Estimated total: {format_inr(plan.estimated_total_cost_inr)}")
    lines.append(f"Estimated total: {format_inr(plan.estimated_total_cost_inr)}")
    if not plan.fits_budget:
        lines.append("WARNING: this plan costs more than your budget.")
    lines.append(plan.budget_notes)
    lines.append(plan.budget_notes)

    if plan.tips:
        lines.append("")
        lines.append("Tips:")
        lines.extend(f"  - {tip}" for tip in plan.tips)

    return "\n".join(lines)
