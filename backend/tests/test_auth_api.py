
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials
from http.cookies import SimpleCookie
from starlette.requests import Request

from app.api.auth import login, logout, setup_first_admin
from app.api.deps import get_company_context, get_current_user
from app.core.config import settings
from app.core.security import hash_password
from app.models import CompanyStatus, User, UserRole
from app.schemas import LoginRequest, UserCreate


def test_first_admin_setup_and_jwt_login(db_session, monkeypatch):
    original_execute = db_session.execute

    def execute_without_postgres_lock(statement, *args, **kwargs):
        if "pg_advisory_xact_lock" in str(statement):
            return None
        return original_execute(statement, *args, **kwargs)

    monkeypatch.setattr(db_session, "execute", execute_without_postgres_lock)
    setup_response = Response()
    registered = setup_first_admin(
        UserCreate(email="Owner@Example.com", password="a-long-test-password"),
        setup_response,
        db_session,
    )
    assert registered.user.email == "owner@example.com"
    assert registered.user.role is UserRole.ADMIN
    assert not hasattr(registered, "access_token")
    assert "httponly" in setup_response.headers["set-cookie"].lower()
    assert "samesite=strict" in setup_response.headers["set-cookie"].lower()

    setup_cookie = SimpleCookie()
    setup_cookie.load(setup_response.headers["set-cookie"])
    access_token = setup_cookie[settings.access_token_cookie_name].value

    assert jwt.decode(
        access_token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )["sub"] == str(registered.user.id)

    signed_in = login(
        LoginRequest(email="OWNER@example.com", password="a-long-test-password"),
        Response(),
        db_session,
    )
    assert signed_in.user.id == registered.user.id

    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/auth/me",
        "headers": [
            (b"cookie", setup_response.headers["set-cookie"].split(";")[0].encode())
        ],
        "query_string": b"",
    })

    assert get_current_user(
        request=request,
        credentials=None,
        db=db_session,
    ).id == registered.user.id

    with pytest.raises(HTTPException) as error:
        setup_first_admin(
            UserCreate(
                email="second@example.com",
                password="another-long-password",
            ),
            Response(),
            db_session,
        )

    assert error.value.status_code == 409

    logout_response = Response()
    logout(logout_response)
    assert "max-age=0" in logout_response.headers["set-cookie"].lower()


def test_current_user_rejects_invalid_token(db_session):
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="not-a-token",
    )
    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/auth/me",
        "headers": [],
        "query_string": b"",
    })

    with pytest.raises(HTTPException) as error:
        get_current_user(
            request=request,
            credentials=credentials,
            db=db_session,
        )

    assert error.value.status_code == 401


def test_current_user_rejects_missing_expired_and_wrong_signature_tokens(
    db_session,
    admin,
):
    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/auth/me",
        "headers": [],
        "query_string": b"",
    })

    with pytest.raises(HTTPException) as missing:
        get_current_user(
            request=request,
            credentials=None,
            db=db_session,
        )

    assert missing.value.status_code == 401

    expired = jwt.encode(
        {
            "sub": str(admin.id),
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    wrong_signature = jwt.encode(
        {
            "sub": str(admin.id),
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        "a-different-test-signing-secret-that-is-long-enough",
        algorithm=settings.jwt_algorithm,
    )

    for token in (expired, wrong_signature):
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=token,
        )

        with pytest.raises(HTTPException) as error:
            get_current_user(
                request=request,
                credentials=credentials,
                db=db_session,
            )

        assert error.value.status_code == 401


def test_login_rejects_bad_password_and_inactive_account(db_session):
    user = User(
        email="inactive@example.com",
        password_hash=hash_password("a-valid-test-password"),
        role=UserRole.STAFF,
        is_active=False,
    )
    db_session.add(user)
    db_session.commit()

    for email, password in (
        (user.email, "incorrect-password"),
        (user.email, "a-valid-test-password"),
        ("unknown@example.com", "a-valid-test-password"),
    ):
        with pytest.raises(HTTPException) as error:
            login(
                LoginRequest(email=email, password=password),
                Response(),
                db_session,
            )

        assert error.value.status_code == 401


def test_setup_requires_a_strong_password():
    with pytest.raises(ValueError):
        UserCreate(
            email="owner@example.com",
            password="short",
        )


def test_suspended_company_rejects_company_context(
    db_session,
    company,
    admin,
):
    company.status = CompanyStatus.SUSPENDED
    db_session.commit()

    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/auth/me",
        "headers": [],
        "query_string": b"",
    })

    with pytest.raises(HTTPException) as error:
        get_company_context(
            request=request,
            db=db_session,
            user=admin,
        )

    assert error.value.status_code == 403
    assert error.value.detail == "This company is suspended"
