from wsgiref import headers

import pytest
import uuid
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app import models
from sqlalchemy import select

from app.auth import hash_password


client = TestClient(app)

@pytest.fixture
def test_user():
    db = SessionLocal()

    user = models.User(
        name="Test User",
        email = f"testuser-{uuid.uuid4()}@example.com",
        hashed_password = hash_password("testpassword123")
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    user_id = user.id

    yield user

    db.query(models.Reservation).filter(
        models.Reservation.user_id == user_id
    ).delete()

    db.query(models.User).filter(
        models.User.id == user_id
    ).delete()

    db.commit()
    db.close()

@pytest.fixture
def second_user():
    db = SessionLocal()

    user = models.User(
        name="Second Test User",
        email = f"seconduser-{uuid.uuid4()}@example.com",
        hashed_password = hash_password("testpassword123")
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    user_id = user.id
    yield user

    db.query(models.Reservation).filter(
        models.Reservation.user_id == user_id
    ).delete()

    db.query(models.User).filter(
        models.User.id == user_id
    ).delete()

    db.commit()
    db.close()

@pytest.fixture
def auth_headers(test_user):
    response = client.post(
        "/login",
        json = {
            "email": test_user.email,
            "password": "testpassword123"
        }
    )

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def second_auth_headers(second_user):
    response = client.post(
        "/login",
        json = {
            "email": second_user.email,
            "password": "testpassword123"
        }
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_venue():
    db = SessionLocal()

    venue = models.Venue(
        name = "Test Venue",
        address = "123 Test Street"
    )

    db.add(venue)
    db.commit()
    db.refresh(venue)

    venue_id = venue.id

    yield venue

    db.query(models.Venue).filter(
        models.Venue.id == venue_id
    ).delete()

    db.commit()
    db.close()

@pytest.fixture
def test_event(test_venue):
    db = SessionLocal()

    event =models.Event(
        name = "Test Event",
        venue_id = test_venue.id
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    event_id = event.id

    yield event

    db.query(models.Event).filter(
        models.Event.id == event_id
    ).delete()

    db.commit()
    db.close()

@pytest.fixture
def test_seat(test_event):
    db = SessionLocal()

    seat = models.Seat(
        section = "101",
        row = "A",
        number = 1,
        event_id = test_event.id
    )

    db.add(seat)
    db.commit()
    db.refresh(seat)

    seat_id = seat.id

    yield seat

    db.query(models.Reservation).filter(
        models.Reservation.seat_id == seat_id
    ).delete()

    db.query(models.Seat).filter(
        models.Seat.id == seat_id
    ).delete()

    db.commit()
    db.close()

@pytest.fixture
def second_event(test_venue):
    db = SessionLocal()

    event = models.Event(
        name="Second Test Event",
        venue_id = test_venue.id
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    event_id = event.id

    yield event

    db.query(models.Event).filter(
        models.Event.id == event_id
    ).delete()

    db.commit()
    db.close()

@pytest.fixture
def second_event_seat(second_event):
    db = SessionLocal()

    seat = models.Seat(
        section = "202",
        row = "B",
        number = 2,
        event_id = second_event.id
    )

    db.add(seat)
    db.commit()
    db.refresh(seat)

    seat_id = seat.id

    yield seat

    db.query(models.Reservation).filter(
        models.Reservation.seat_id == seat_id
    ).delete()

    db.query(models.Seat).filter(
        models.Seat.id == seat_id
    ).delete()

    db.commit()
    db.close()

def test_duplicate_reservation_is_rejected(
        test_user,
        test_event,
        test_seat,
        auth_headers
):
    first_response = client.post(
        "/reservations",
        json={
            "event_id": test_event.id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    second_response = client.post(
        "/reservations",
        json={
            "event_id": test_event.id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 400
    assert second_response.json() == {
        "detail": "Seat is already reserved"
    }

def test_create_reservation_without_auth_returns_401(
        test_event,
        test_seat
):
    response = client.post(
        "/reservations",
        json = {
            "event_id": test_event.id,
            "seat_id": test_seat.id
        }
    )
    assert response.status_code == 401

def test_reservation_with_nonexistent_event_is_rejected(
        test_user,
        test_seat,
        auth_headers
):
    db = SessionLocal()

    max_id = db.scalar(
        select(models.Event.id)
        .order_by(models.Event.id.desc())
        .limit(1)
    )

    db.close()

    nonexistent_event_id = 1 if max_id is None else max_id + 1

    response = client.post(
        "/reservations",
        json ={
            "event_id": nonexistent_event_id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Event not found"

def test_reservation_with_non_existent_seat_is_rejected(
        test_user,
        test_event,
        auth_headers
):
    db = SessionLocal()

    max_id = db.scalar(
        select(models.Seat.id)
        .order_by(models.Seat.id.desc())
        .limit(1)
    )

    db.close()

    nonexistent_seat_id = 1 if max_id is None else max_id + 1

    response = client.post(
        "/reservations",
        json = {
            "event_id": test_event.id,
            "seat_id": nonexistent_seat_id
        },
        headers = auth_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Seat not found"


def test_reservation_with_seat_from_wrong_event_is_rejected(
        test_user,
        test_event,
        second_event_seat,
        auth_headers
):
    response = client.post(
        "/reservations",
        json={
            "event_id": test_event.id,
            "seat_id": second_event_seat.id
        },
        headers = auth_headers
    )

    assert response.status_code ==400
    assert response.json() == {
        "detail": "Seat does not belong to this event"
    }

def test_get_user_returns_user(test_user):
    response = client.get(f"/users/{test_user.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": test_user.id,
        "name": test_user.name,
        "email": test_user.email
    }

def test_get_nonexistent_user_returns_404():
    db = SessionLocal()

    max_id = db.scalar(
        select(models.User.id)
        .order_by(models.User.id.desc())
        .limit(1)
    )

    db.close()

    non_existent_id = 1 if max_id is None else max_id + 1

    response = client.get(f"/users/{non_existent_id}")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }

def test_get_reservation_returns_reservation(
        test_user,
        test_event,
        test_seat,
        auth_headers
):
    create_response = client.post(
        "/reservations",
        json = {
            "event_id": test_event.id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    assert create_response.status_code == 200

    reservation_id = create_response.json()["id"]

    get_response = client.get(
        f"/reservations/{reservation_id}",
        headers = auth_headers
    )

    assert get_response.status_code == 200
    assert get_response.json() == {
        "id": reservation_id,
        "user_id": test_user.id,
        "event_id": test_event.id,
        "seat_id": test_seat.id,
        "status": "active"
    }

def test_get_nonexistent_reservation_returns_404(
        auth_headers
):
    db = SessionLocal()

    max_id = db.scalar(
        select(models.Reservation.id)
        .order_by(models.Reservation.id.desc())
        .limit(1)
    )

    db.close()

    non_existent_id = 1 if max_id is None else max_id + 1

    response = client.get(f"/reservations/{non_existent_id}",
                          headers = auth_headers)

    assert response.status_code == 404
    assert response.json() =={
        "detail": "Reservation not found"
    }

def test_get_user_reservations_returns_reservations(
        test_user,
        test_event,
        test_seat,
        auth_headers
):
    create_response = client.post(
        "/reservations",
        json = {
            "user_id": test_user.id,
            "event_id": test_event.id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    assert create_response.status_code == 200

    response = client.get(
        f"/users/{test_user.id}/reservations",
        headers = auth_headers
    )

    assert response.status_code == 200

    reservations = response.json()

    assert len(reservations) == 1
    assert reservations[0] == {
        "id": create_response.json()["id"],
        "user_id": test_user.id,
        "event_id": test_event.id,
        "seat_id": test_seat.id,
        "status": "active"

    }

def test_user_cannot_view_another_users_reservations(
        test_user,
        second_user,
        auth_headers
):
    response = client.get(
        f"/users/{second_user.id}/reservations",
        headers = auth_headers
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Not authorized to view these reservations"


def test_cancel_reservation_changes_status(
        test_user,
        test_event,
        test_seat,
        auth_headers
):
    create_response = client.post(
        "/reservations",
        json = {
            "event_id": test_event.id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    assert create_response.status_code == 200

    reservation_id = create_response.json()["id"]

    response = client.patch(
        f"/reservations/{reservation_id}/cancel",
        headers = auth_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

def test_cancel_nonexistent_reservation_returns_404(
        auth_headers
):
    db = SessionLocal()

    max_id = db.scalar(
        select(models.Reservation.id)
        .order_by(models.Reservation.id.desc())
        .limit(1)
    )

    db.close()

    nonexistent_id = 1 if max_id is None else max_id + 1


    response = client.patch(
        f"/reservations/{nonexistent_id}/cancel",
        headers = auth_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Reservation not found"

def test_cancel_already_cancelled_reservation_returns_400(
        test_user,
        test_event,
        test_seat,
        auth_headers
):
    create_response = client.post(
        "/reservations",
        json = {
            "event_id": test_event.id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    assert create_response.status_code == 200

    reservation_id = create_response.json()["id"]

    first_cancel_response = client.patch(
        f"/reservations/{reservation_id}/cancel",
        headers = auth_headers
    )

    assert first_cancel_response.status_code == 200
    assert first_cancel_response.json()["status"] == "cancelled"

    second_cancel_response = client.patch(
        f"/reservations/{reservation_id}/cancel",
        headers = auth_headers
    )

    assert second_cancel_response.status_code == 400
    assert second_cancel_response.json()["detail"] == "Reservation is already cancelled"

def test_user_cannot_cancel_another_users_reservation(
        test_user,
        test_event,
        test_seat,
        second_user,
        auth_headers,
        second_auth_headers
):
    create_response = client.post(
        "/reservations",
        json = {
            "event_id": test_event.id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    assert create_response.status_code == 200

    reservation_id = create_response.json()["id"]

    response = client.patch(
        f"/reservations/{reservation_id}/cancel",
        headers = second_auth_headers
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Not authorized to cancel this reservation"

def test_user_cannot_view_another_users_reservation(
        test_user,
        test_event,
        test_seat,
        auth_headers,
        second_auth_headers
):
    create_response = client.post(
        "/reservations",
        json = {
            "event_id": test_event.id,
            "seat_id": test_seat.id
        },
        headers = auth_headers
    )

    assert create_response.status_code == 200

    reservation_id = create_response.json()["id"]

    response = client.get(f"/reservations/{reservation_id}",
                          headers = second_auth_headers)

    assert response.status_code == 403
    assert response.json()["detail"] == "Not authorized to view this reservation"

def test_invalid_token_returns_401(
        test_event,
        test_seat
):
    invalid_headers = {
        "Authorization": "Bearer this-is-not-a-valid-token"
    }

    response = client.post("/reservations",
                           json = {
                               "event_id": test_event.id,
                               "seat_id": test_seat.id
                           },
                           headers = invalid_headers
                    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials"