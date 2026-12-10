
import importlib
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from fastapi import HTTPException


@pytest.fixture
def auth(monkeypatch):
    # Cau hinh gia lap, khong su dung bi mat that
    monkeypatch.setenv("SESSION_SECRET", "test-secret-" * 4)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")

    module = importlib.import_module("main")

    # Khong ket noi co so du lieu that
    monkeypatch.setattr(
        module,
        "connect_db",
        Mock(side_effect=AssertionError("Unexpected database access"))
    )

    monkeypatch.setattr(module, "audit_event", Mock())
    monkeypatch.setattr(module, "write_audit", Mock())

    return module


def make_request(session=None, headers=None):
    return SimpleNamespace(
        session=session if session is not None else {},
        headers=headers or {},
        state=SimpleNamespace(),
        path_params={}
    )


def mock_database(auth, monkeypatch, results):
    connection = MagicMock()
    cursor = connection.__enter__.return_value.cursor.return_value
    cursor = cursor.__enter__.return_value
    cursor.fetchone.side_effect = results

    monkeypatch.setattr(
        auth, "connect_db", lambda: connection
    )


# Test 1: Dang nhap dung mat khau
def test_login_success(auth, monkeypatch):
    password = "test-only-password-123"

    user = (
        "viewer_test",
        auth.password_hasher.hash(password),
        "viewer",
        True,
        False
    )

    mock_database(auth, monkeypatch, [(False,), user])

    request = make_request()

    result = auth.login(
        auth.LoginInput(
            username="viewer_test",
            password=password
        ),
        request
    )

    assert result["requires_2fa"] is False
    assert request.session["username"] == "viewer_test"
    assert request.session["csrf"]


# Test 2: Tu choi mat khau sai
def test_login_wrong_password(auth, monkeypatch):
    user = (
        "viewer_test",
        auth.password_hasher.hash("correct-test-password"),
        "viewer",
        True,
        False
    )

    mock_database(auth, monkeypatch, [(False,), user, (1,)])

    request = make_request()

    with pytest.raises(HTTPException) as error:
        auth.login(
            auth.LoginInput(
                username="viewer_test",
                password="wrong-password"
            ),
            request
        )

    assert error.value.status_code == 401
    assert "username" not in request.session


# Test 3: Tu choi truy cap khi chua dang nhap
def test_login_required(auth):
    with pytest.raises(HTTPException) as error:
        auth.current_user(make_request())

    assert error.value.status_code == 401


# Test 4: Tu choi tai khoan bi vo hieu hoa
def test_inactive_user(auth, monkeypatch):
    monkeypatch.setattr(
        auth,
        "find_user",
        lambda username: (
            username, "unused", "viewer", False, False
        )
    )

    request = make_request({"username": "viewer_test"})

    with pytest.raises(HTTPException) as error:
        auth.current_user(request)

    assert error.value.status_code == 401
    assert request.session == {}


# Test 5: Tu choi phien chua xac minh MFA
def test_mfa_required(auth, monkeypatch):
    monkeypatch.setattr(
        auth,
        "find_user",
        lambda username: (
            username, "unused", "admin", True, True
        )
    )

    request = make_request({"username": "admin_test"})

    with pytest.raises(HTTPException) as error:
        auth.current_user(request)

    assert error.value.status_code == 401


# Test 6: Admin duoc phep truy cap
def test_admin_allowed(auth):
    user = {
        "username": "admin_test",
        "role": "admin"
    }

    result = auth.admin_only(make_request(), user)

    assert result == user


# Test 7: Viewer khong co quyen Admin
def test_viewer_denied(auth):
    user = {
        "username": "viewer_test",
        "role": "viewer"
    }

    with pytest.raises(HTTPException) as error:
        auth.admin_only(make_request(), user)

    assert error.value.status_code == 403


# Test 8: CSRF token hop le
def test_valid_csrf(auth):
    request = make_request(
        {"csrf": "test-token"},
        {"X-CSRF-Token": "test-token"}
    )

    auth.check_csrf(request)


# Test 9: CSRF token sai
def test_invalid_csrf(auth):
    request = make_request(
        {"csrf": "test-token"},
        {"X-CSRF-Token": "wrong-token"}
    )

    with pytest.raises(HTTPException) as error:
        auth.check_csrf(request)

    assert error.value.status_code == 403
