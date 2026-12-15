from sqlalchemy import Column, ForeignKey, Integer, String, Index, text, CheckConstraint
from sqlalchemy.orm import relationship
from app.database import Base

class Venue(Base):
    __tablename__ = "venues"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    address = Column(String, nullable=False)

    events = relationship("Event", back_populates="venue")

class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    venue_id = Column(Integer, ForeignKey("venues.id"), nullable=False)

    venue = relationship("Venue", back_populates="events")
    seats = relationship("Seat", back_populates="event")
    reservations = relationship("Reservation", back_populates="event")

class Seat(Base):
    __tablename__ = "seats"

    id = Column(Integer, primary_key=True, index=True)
    section = Column (String, nullable=False)
    row = Column (String, nullable=False)
    number = Column (Integer, nullable=False)
    event_id = Column (Integer, ForeignKey("events.id"), nullable=False)

    event = relationship("Event", back_populates="seats")
    reservations = relationship("Reservation", back_populates="seat")

class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'admin')",
            name = "ck_users_role"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, nullable=False, unique=True)
    hashed_password = Column(String, nullable = False)
    role = Column(String, default="user", server_default="user", nullable = False)

    reservations = relationship("Reservation", back_populates="user")

class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        Index(
            "uq_active_reservation_event_seat",
            "event_id",
            "seat_id",
            unique=True,
            postgresql_where=text("status = 'active'")
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    seat_id = Column(Integer, ForeignKey("seats.id"), nullable=False)
    status = Column(String, nullable=False, default="active")

    user = relationship("User", back_populates="reservations")
    event = relationship("Event", back_populates="reservations")
    seat = relationship("Seat", back_populates="reservations")

