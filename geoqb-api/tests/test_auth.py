"""Tests for authentication endpoints."""

import pytest
from fastapi import status


def test_signup_success(client):
    """Test successful user signup."""
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "newuser@example.com",
            "password": "securepassword123",
            "full_name": "New User",
        },
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["email"] == "newuser@example.com"
    assert data["full_name"] == "New User"
    assert data["plan"] == "free"
    assert "id" in data


def test_signup_duplicate_email(client, test_user):
    """Test signup with existing email fails."""
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": test_user.email,
            "password": "password123",
            "full_name": "Duplicate User",
        },
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "already registered" in response.json()["detail"].lower()


def test_signup_invalid_email(client):
    """Test signup with invalid email format fails."""
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "not-an-email",
            "password": "password123",
            "full_name": "Test User",
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_signup_short_password(client):
    """Test signup with short password fails."""
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "test@example.com",
            "password": "shrt-pw",
            "full_name": "Test User",
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    # The answer names the field, but repeats neither the request nor the password
    errors = response.json()["detail"]
    assert [(error["loc"], error["type"]) for error in errors] == [
        (["body", "password"], "string_too_short")
    ]
    assert set(response.json()) == {"detail"}
    assert set(errors[0]) == {"type", "loc", "msg"}
    assert "shrt-pw" not in response.text


def test_login_success(client, test_user):
    """Test successful login."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "testpassword123"},
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password(client, test_user):
    """Test login with wrong password fails."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "wrongpassword"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_login_nonexistent_user(client):
    """Test login with nonexistent user fails."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "password123"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_get_current_user(client, auth_headers):
    """Test getting current user info."""
    response = client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["email"] == "test@example.com"
    assert data["full_name"] == "Test User"


def test_get_current_user_unauthorized(client):
    """Test getting current user without token fails."""
    response = client.get("/api/v1/auth/me")
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_get_current_user_invalid_token(client):
    """Test getting current user with invalid token fails."""
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer invalid_token"}
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_logout(client, auth_headers):
    """Test logout endpoint."""
    response = client.post("/api/v1/auth/logout", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    assert "message" in response.json()


def test_sql_errors_and_log_hide_parameter_values():
    """The SQL log of DEBUG and database errors must not show e-mails or hashes."""
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError

    from app.database import engine

    assert engine.hide_parameters
    with pytest.raises(OperationalError) as error:
        with engine.connect() as connection:
            connection.execute(
                text("SELECT * FROM missing_table WHERE email = :email"),
                {"email": "someone@example.com"},
            )
    assert "someone@example.com" not in str(error.value)
    assert "parameters hidden" in str(error.value)
