import pytest
from fastapi.testclient import TestClient
import uuid

from sqlalchemy.sql.functions import user
from sqlalchemy.testing.plugin.plugin_base import final_process_cleanup

from app.auth import verify_password
from app.main import app
from app.database import SessionLocal
from app import models
from sqlalchemy import select

from app.auth import hash_password


client = TestClient(app)

def test_register_user_successfully():
    test_email = f"test-user{uuid.uuid4()}@example.com"
    db = SessionLocal()
    try:
        response = client.post("/users",
                               json={ "name":"user name",
                                      "email": test_email,
                                      "password": "testpassword123"
                                      }
                               )
        assert response.status_code == 200
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        assert user is not None
        assert response.json() == {"id": user.id, "name": "user name", "email": test_email, "role": "user"}

    finally:
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        if user is not None:
            db.delete(user)
            db.commit()
        db.close()

def test_register_duplicate_email_returns_409():
    test_email = f"test-user{uuid.uuid4()}@example.com"
    db = SessionLocal()
    try:
        response = client.post("/users",
                               json={ "name":"user name",
                                      "email":test_email,
                                      "password": "testpassword123"
                                      }
                               )
        assert response.status_code == 200
        response2 = client.post("/users",
                               json={ "name":"user name 2",
                                      "email":test_email,
                                      "password": "testpassword1234"
                                      }
                               )
        assert response2.status_code == 409
        assert response2.json() == {"detail": "Email is already registered"}
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        assert user is not None
        assert (user.name == "user name" and user.email == test_email)
        assert verify_password("testpassword123", user.hashed_password)
        assert user.id == response.json()["id"]

    finally:
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        if user is not None:
            db.delete(user)
            db.commit()
        db.close()

def test_password_is_stored_as_hash():
    test_email = f"test-user{uuid.uuid4()}@example.com"
    db = SessionLocal()
    try:
        response = client.post("/users",
                               json={"name": "user name",
                                     "email": test_email,
                                     "password": "testpassword123"
                                     }
                               )
        assert response.status_code == 200
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        assert user is not None
        assert "testpassword123" != user.hashed_password
        assert verify_password("testpassword123", user.hashed_password)

    finally:
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        if user is not None:
            db.delete(user)
            db.commit()
        db.close()

def test_password_not_in_registration_response():
    test_email = f"test-user{uuid.uuid4()}@example.com"
    db = SessionLocal()
    try:
        response = client.post("/users",
                                json={"name": "user name",
                                        "email": test_email,
                                        "password": "testpassword123"
                                        }
                                )
        assert response.status_code == 200
        assert "password" not in response.json()
        assert  "hashed_password" not in response.json()

    finally:
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        if user is not None:
            db.delete(user)
            db.commit()
        db.close()

def test_login_successfully():
    test_email = f"test-user{uuid.uuid4()}@example.com"
    db = SessionLocal()
    try:
        response = client.post("/users",
                               json={"name": "user name",
                                     "email": test_email,
                                     "password": "testpassword123"
                                     }
                               )
        assert response.status_code == 200
        login_response = client.post("/login",
                                     json={"email": test_email,
                                           "password": "testpassword123"
                                           }
                                     )
        assert login_response.status_code == 200
        assert "access_token" in login_response.json()
        assert login_response.json()["access_token"]
        assert login_response.json()["token_type"] == "bearer"
        token = login_response.json()["access_token"]
        authorization_header = {"Authorization": f"Bearer {token}"}
        login = client.get("/users/me",
                           headers=authorization_header)
        assert login.status_code == 200
        assert login.json() == response.json()
    finally:
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        if user is not None:
            db.delete(user)
            db.commit()
        db.close()
def test_login_with_incorrect_password_returns_401():
    test_email = f"test-user{uuid.uuid4()}@example.com"
    db = SessionLocal()
    try:
        response = client.post("/users",
                               json={"name": "user name",
                                     "email": test_email,
                                     "password": "testpassword123"
                                     }
                               )
        assert response.status_code == 200
        login_response = client.post("/login",
                                    json={"email": test_email,
                                          "password": "incorrectpassword"})

        assert login_response.status_code == 401
        assert login_response.json() == {"detail": "Invalid email or password"}
        assert "access_token" not in login_response.json()

    finally:
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        if user is not None:
            db.delete(user)
            db.commit()
        db.close()

def test_login_with_nonexistent_email_returns_401():
    test_email = f"test-user{uuid.uuid4()}@example.com"

    response = client.post("/login",
                            json={"email": test_email,
                                    "password": "testpassword123"
                                    }
                            )
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}
    assert "access_token" not in response.json()

def test_user_cannot_register_as_admin():
    test_email = f"test-user{uuid.uuid4()}@example.com"
    db = SessionLocal()
    try:
        response = client.post("/users",
                               json={"name": "user name",
                                     "email": test_email,
                                     "password": "testpassword123",
                                     "role": "admin"
                                     }
                               )
        assert response.status_code == 200
        assert response.json()["role"] == "user"
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        assert user is not None
        assert user.role == "user"

        login_response = client.post("/login",
                                     json={"email": test_email,
                                           "password": "testpassword123"})

        assert login_response.status_code == 200
        token = login_response.json()["access_token"]
        authorization_header = {"Authorization": f"Bearer {token}"}
        check_user_response = client.get("/users",
                                         headers=authorization_header)

        assert check_user_response.status_code == 403
        assert check_user_response.json() == {"detail": "Admin access required"}

    finally:
        user = db.scalar(select(models.User).where(models.User.email == test_email))
        if user is not None:
            db.delete(user)
            db.commit()
        db.close()









