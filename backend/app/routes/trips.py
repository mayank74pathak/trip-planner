import logging

from fastapi import APIRouter, Depends, HTTPException, status
from openai import OpenAIError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.itinerary import Itinerary
from app.models.trip import Trip
from app.models.user import User
from app.schemas.trip import (  # CHANGED: import TripResponse and check_date_range
    TripCreate,
    TripResponse,
    TripUpdate,
    check_date_range,
    check_not_in_past,
)
from app.services.auth_service import get_current_user
from app.services.itinerary_format import plan_to_text  # NEW (Phase 1)
from app.services.itinerary_service import generate_itinerary

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/trips",
    tags=["Trips"]
)


# ============================================================
# CREATE TRIP
# ============================================================

# CHANGED: response_model + 201 Created
@router.post("/", response_model=TripResponse, status_code=status.HTTP_201_CREATED)
def create_trip(
    trip_data: TripCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = Trip(
        user_id=current_user.id,
        destination=trip_data.destination,
        start_date=trip_data.start_date,
        end_date=trip_data.end_date,
        travelers=trip_data.travelers,
        budget=trip_data.budget,
    )

    db.add(trip)
    db.commit()
    db.refresh(trip)

    return trip


# ============================================================
# GET ALL TRIPS OF CURRENT USER
# ============================================================

@router.get("/", response_model=list[TripResponse])  # CHANGED
def get_trips(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Trip).filter(
        Trip.user_id == current_user.id
    ).all()


# ============================================================
# GET ONE TRIP
# ============================================================

@router.get("/{trip_id}", response_model=TripResponse)  # CHANGED
def get_trip(
    trip_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found"
        )

    return trip


# ============================================================
# UPDATE TRIP
# ============================================================

@router.put("/{trip_id}", response_model=TripResponse)  # CHANGED
def update_trip(
    trip_id: int,
    trip_data: TripUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found"
        )

    # CHANGED: ignore fields sent as null, so NOT NULL columns can't be emptied
    update_data = trip_data.model_dump(exclude_unset=True, exclude_none=True)

    # CHANGED: check the dates the trip WILL have after this update
    try:
        # Only a CHANGED start date must not be in the past, so trips that     # NEW
        # already started can still be edited (the form always sends it)      # NEW
        new_start = update_data.get("start_date")                              # NEW
        if new_start is not None and new_start != trip.start_date:             # NEW
            check_not_in_past(new_start)
        check_date_range(
            update_data.get("start_date", trip.start_date),
            update_data.get("end_date", trip.end_date),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    for key, value in update_data.items():
        setattr(trip, key, value)

    db.commit()
    db.refresh(trip)

    return trip


# ============================================================
# DELETE TRIP
# ============================================================

@router.delete("/{trip_id}")
def delete_trip(
    trip_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found"
        )

    # Delete the associated itinerary first.
    db.query(Itinerary).filter(
        Itinerary.trip_id == trip.id
    ).delete(synchronize_session=False)

    db.delete(trip)
    db.commit()

    return {"message": "Trip deleted successfully"}


# ============================================================
# GENERATE AI ITINERARY USING MCP
# ============================================================

@router.post("/{trip_id}/generate-itinerary")
async def generate_trip_itinerary(
    trip_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Verify trip ownership.
    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found"
        )

    # 2. Generate itinerary using the MCP-enabled service.
    try:
        # CHANGED (Phase 1): returns an ItineraryPlan object, and takes real dates
        plan = await generate_itinerary(
            destination=trip.destination,
            start_date=trip.start_date,
            end_date=trip.end_date,
            travelers=trip.travelers,
            budget=float(trip.budget),
        )

        if not plan.days:  # CHANGED: "empty" now means a plan with no days
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The AI returned an empty itinerary."
            )

    except HTTPException:
        raise

    except OpenAIError:
        logger.exception("OpenAI itinerary generation failed")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI provider could not generate the itinerary."
        )

    except Exception:
        logger.exception("MCP itinerary generation failed")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Itinerary generation failed. Check that the MCP "
                "server is running and inspect the backend logs."
            )
        )

    # 3. Create or update the saved itinerary (structured JSON + readable text).
    plan_data = plan.model_dump(mode="json")  # NEW: the plan as plain JSON data
    itinerary_text = plan_to_text(plan)  # NEW: readable text version

    itinerary = db.query(Itinerary).filter(
        Itinerary.trip_id == trip.id
    ).first()

    if itinerary:
        itinerary.content = itinerary_text
        itinerary.plan = plan_data  # NEW
    else:
        itinerary = Itinerary(
            trip_id=trip.id,
            content=itinerary_text,
            plan=plan_data,  # NEW
        )
        db.add(itinerary)

    # 4. Persist the itinerary in PostgreSQL.
    try:
        db.commit()
        db.refresh(itinerary)

    except Exception:
        db.rollback()
        logger.exception("Failed to save itinerary to PostgreSQL")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The itinerary was generated but could not be saved."
        )

    return {
        "message": "Itinerary generated successfully",
        "trip_id": trip.id,
        "itinerary_id": itinerary.id,
        "itinerary": itinerary.content,
        "plan": itinerary.plan,  # NEW
    }


# ============================================================
# GET SAVED ITINERARY
# ============================================================

@router.get("/{trip_id}/itinerary")
def get_saved_itinerary(
    trip_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify ownership before returning itinerary data.
    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found"
        )

    itinerary = db.query(Itinerary).filter(
        Itinerary.trip_id == trip.id
    ).first()

    if itinerary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No itinerary generated for this trip yet"
        )

    return {
        "trip_id": trip.id,
        "itinerary_id": itinerary.id,
        "itinerary": itinerary.content,
        "plan": itinerary.plan,  # NEW
    }