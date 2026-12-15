from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select

from app.database import Base, engine, get_db
from app import models, schemas
from app.auth import (hash_password, verify_password, create_access_token)

from app.auth import get_current_user, require_admin

Base.metadata.create_all(bind = engine)

app = FastAPI()

@app.get("/")
def root():
    return {"message": "EventForge API"}

@app.get("/users/me", response_model = schemas.UserResponse)
def get_me(
        current_user: models.User = Depends(get_current_user)
):
    return current_user

@app.get("/events", response_model=list[schemas.EventResponse])
def get_events(db: Session = Depends(get_db)):
    events = db.query(models.Event).all()

    return events

@app.post("/events")
def create_event(event: schemas.EventCreate,
                 db: Session = Depends(get_db),
                 user: models.User = Depends(require_admin)):
    venue = db.query(models.Venue).filter(models.Venue.id == event.venue_id).first()

    if venue is None:
        raise HTTPException(
            status_code = 404,
            detail = "Venue not found"
        )

    db_event =models.Event(
        name = event.name,
        venue_id = event.venue_id
    )
    db.add(db_event)
    db.commit()
    db.refresh(db_event)

    return db_event

@app.get("/venues")
def get_venues(
        db: Session = Depends(get_db)
):
    venues = db.query(models.Venue).all()
    return venues

@app.post("/venues", response_model=schemas.VenueResponse)
def create_venue(
        venue: schemas.VenueCreate,
        db: Session = Depends(get_db),
        user:models.User = Depends(require_admin)
):
    db_venue = models.Venue(
        name = venue.name,
        address = venue.address
    )
    db.add(db_venue)
    db.commit()
    db.refresh(db_venue)



    return db_venue

@app.get("/events/{event_id}/seats", response_model=list[schemas.SeatResponse])
def get_seats(
    event_id: int,
    db: Session = Depends(get_db)
):
    event = db.query(models.Event).filter(models.Event.id == event_id).first()

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    seats = db.query(models.Seat).filter(
        models.Seat.event_id == event_id
    ).all()

    return seats
@app.post("/events/{event_id}/seats", response_model=schemas.SeatResponse)
def create_seat(
        event_id: int,
        seat: schemas.SeatCreate,
        db: Session = Depends(get_db),
        user: models.User = Depends(require_admin)
):
    event = db.query(models.Event).filter(models.Event.id == event_id).first()

    if event is None:
        raise HTTPException(
            status_code=404,
            detail = "Event not found"
        )

    db_seat = models.Seat(
        section = seat.section,
        row = seat.row,
        number = seat.number,
        event_id= event_id
    )

    db.add(db_seat)
    db.commit()
    db.refresh(db_seat)

    return db_seat


@app.get("/users", response_model=list[schemas.UserResponse])
def get_users(db: Session = Depends(get_db),
              user: models.User = Depends(require_admin)):
    users = db.query(models.User).all()
    return users

@app.get("/users/{user_id}", response_model=schemas.UserResponse)
def get_user(
        user_id: int,
        db: Session = Depends(get_db),
        logged_in: models.User = Depends(get_current_user)
):
    if logged_in.role != "admin" and logged_in.id != user_id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to view this user"
        )

    user = (db.scalar(select(models.User).where(models.User.id == user_id)))

    if user is None:
        raise HTTPException(
            status_code = 404,
            detail= "User not found"
        )

    return user

@app.post("/users", response_model=schemas.UserResponse)
def create_user(
        user: schemas.UserCreate,
        db: Session = Depends(get_db)
):
    user_check = db.scalar(
        select(models.User)
        .where(models.User.email == user.email)
    )
    if user_check is not None:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    db_user = models.User(
        name = user.name,
        email = user.email,
        hashed_password = hash_password(user.password)
    )

    db.add(db_user)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if e.orig.pgcode == "23505" and e.orig.diag.constraint_name == "users_email_key":
            raise HTTPException(
                status_code=409,
                detail="Email is already registered"
            )
        raise
    db.refresh(db_user)

    return db_user

@app.post("/reservations", response_model=schemas.ReservationResponse)
def create_reservation(
        reservation: schemas.ReservationCreate,
        current_user: models.User = Depends(get_current_user),
        db: Session = Depends(get_db)
):

    event =(
        db.query(models.Event)
        .filter(models.Event.id == reservation.event_id)
        .first()
    )

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    seat = (
        db.query(models.Seat)
        .filter(models.Seat.id == reservation.seat_id)
        .first()
    )

    if seat is None:
        raise HTTPException(
            status_code=404,
            detail="Seat not found"
        )

    if seat.event_id != reservation.event_id:
        raise HTTPException(
            status_code=400,
            detail="Seat does not belong to this event"
        )

    existing_reservation = (
        db.query(models.Reservation)
        .filter(models.Reservation.seat_id == reservation.seat_id,
                models.Reservation.event_id == reservation.event_id,
                models.Reservation.status == "active")
        .first()
    )

    if existing_reservation is not None:
        raise HTTPException(
            status_code=400,
            detail="Seat is already reserved"
        )
    db_reservation = models.Reservation(
        user_id = current_user.id,
        event_id= reservation.event_id,
        seat_id = reservation.seat_id
    )

    db.add(db_reservation)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Seat is already reserved"
        )

    db.refresh(db_reservation)

    return db_reservation

@app.get("/reservations/{reservation_id}",
         response_model=schemas.ReservationResponse
         )
def get_reservation(
        reservation_id: int,
        current_user: models.User = Depends(get_current_user),
        db: Session = Depends(get_db)
):

    reservation = (
        db.query(models.Reservation)
        .filter(models.Reservation.id == reservation_id)
        .first()
    )

    if reservation is None:
        raise HTTPException(
            status_code=404,
            detail="Reservation not found"
        )

    if reservation.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to view this reservation"
        )

    return reservation

@app.get("/users/{user_id}/reservations",
         response_model=list[schemas.ReservationResponse]
)
def get_user_reservations(
        user_id: int,
        current_user: models.User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    if current_user.id != user_id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to view these reservations"
        )

    user = (
        db.query(models.User)
        .filter(models.User.id == user_id)
        .first()
    )

    if user is None:
        raise HTTPException(
        status_code=404,
        detail="User not found"
        )

    reservations = (
        db.query(models.Reservation)
        .filter(models.Reservation.user_id == user_id)
        .all()
    )

    return reservations

@app.patch(
    "/reservations/{reservation_id}/cancel",
    response_model = schemas.ReservationResponse
)
def cancel_reservation(
        reservation_id: int,
        current_user: models.User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    reservation = db.scalar(
        select(models.Reservation)
        .where(models.Reservation.id == reservation_id)
    )
    if reservation is None:
        raise HTTPException(
            status_code=404,
            detail = "Reservation not found"
        )

    if reservation.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to cancel this reservation"
        )

    if reservation.status == "cancelled":
        raise HTTPException(
            status_code=400,
            detail = "Reservation is already cancelled"
        )

    reservation.status = "cancelled"

    db.commit()
    db.refresh(reservation)

    return reservation

@app.post("/login")
def login(
        credentials: schemas.UserLogin,
        db: Session = Depends(get_db)
):
    user = db.scalar(
        select(models.User)
        .where(models.User.email == credentials.email)
    )
    if user is None:
        raise HTTPException(
            status_code = 401,
            detail = "Invalid email or password"
        )

    if not verify_password(
        credentials.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code = 401,
            detail = "Invalid email or password"
        )

    access_token = create_access_token(user.id)

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }

