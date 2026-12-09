"""The shape of an AI-generated itinerary.

The LLM must return JSON that matches these models exactly (OpenAI
"structured outputs"). That makes the plan easy to show in the UI and
easy to check automatically, which is what the eval pipeline needs.

Keep these models simple: every field is required and has no default,
because OpenAI's strict JSON mode requires that.
"""

from typing import Literal

from pydantic import BaseModel, Field


class Activity(BaseModel):
    time_of_day: Literal["morning", "afternoon", "evening"]
    title: str = Field(description="Short name of the activity, e.g. 'Sunset at Baga Beach'")
    place: str = Field(description="Name of the real place where it happens")
    description: str = Field(description="One or two sentences on what to do there")
    estimated_cost_inr: float = Field(
        description="Estimated cost for the whole group in INR (0 if free)"
    )


class DayPlan(BaseModel):
    day_number: int = Field(description="1 for the first day of the trip, 2 for the second, ...")
    date: str = Field(description="The date of this day, in YYYY-MM-DD format")
    theme: str = Field(description="A few words describing the day, e.g. 'Old Goa heritage'")
    activities: list[Activity]
    estimated_day_cost_inr: float = Field(
        description="Total estimated cost of this day for the whole group in INR"
    )


class ItineraryPlan(BaseModel):
    summary: str = Field(description="Two or three sentences describing the whole trip")
    days: list[DayPlan] = Field(description="Exactly one entry for every date of the trip, in order")
    estimated_total_cost_inr: float = Field(
        description="Estimated total cost of the trip for the whole group in INR"
    )
    budget_notes: str = Field(description="How the plan fits the budget, and what costs are assumed")
    tips: list[str] = Field(description="Practical travel tips for this trip")