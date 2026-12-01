
from io import BytesIO
from pathlib import Path
from hashlib import sha256
from time import time
import os
import re
import secrets

import psycopg
import pyotp
import requests

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from database import connect_db

from fastapi import (
    FastAPI, Request, Response, UploadFile, File,
    HTTPException, Depends
)
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from pydantic import BaseModel, Field, ValidationError, field_validator
from psycopg.errors import UniqueViolation
from starlette.middleware.sessions import SessionMiddleware

from crypto_service import KEY_NAME, decrypt_student, encrypt_student, request_local_vault


# =====================================================
# 1. CAU HINH EDUSECURE
# =====================================================

BASE_DIR = Path(__file__).resolve().parent

SESSION_SECRET = os.getenv("SESSION_SECRET", "")
if len(SESSION_SECRET) < 32:
    raise RuntimeError(
        "SESSION_SECRET trong .env chua hop le."
    )

app = FastAPI(
    title="EduSecure",
    description="He thong ma hoa va bao ve du lieu nguoi hoc",
    version="1.0.0"
)

cookie_secure = os.getenv("SESSION_COOKIE_SECURE", "false").strip().lower()
if cookie_secure not in {"true", "false"}:
    raise RuntimeError("SESSION_COOKIE_SECURE must be true or false.")

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="edusecure_session",
    same_site="strict",
    https_only=cookie_secure == "true",
    max_age=3600
)

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)

templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)

password_hasher = PasswordHasher()

DUMMY_PASSWORD_HASH = password_hasher.hash(
    secrets.token_urlsafe(32)
)

LOGIN_FAILURE_LIMIT = 5
MFA_TIMEOUT_SECONDS = 300
MFA_MAX_FAILURES = 5


# =====================================================
# 2. POSTGRESQL VA AUDIT LOG
# =====================================================

def write_audit(
    cursor, username, role, action, outcome,
    record_id=None, reason_code=None
):
    cursor.execute(
        """
        INSERT INTO audit_logs
        (
            username,
            user_role,
            action,
            outcome,
            record_id,
            reason_code
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            username, role, action, outcome,
            record_id, reason_code
        )
    )


def audit_event(
    username, role, action, outcome,
    record_id=None, reason_code=None
):
    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                write_audit(
                    cursor, username, role, action,
                    outcome, record_id, reason_code
                )
    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong ghi duoc nhat ky bao mat."
        ) from None


# =====================================================
# 3. XAC THUC VA PHAN QUYEN
# =====================================================

class LoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=256)


class OtpInput(BaseModel):
    code: str = Field(min_length=6, max_length=40)


def find_user(username):
    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        username,
                        password_hash,
                        role,
                        is_active,
                        totp_enabled
                    FROM app_users
                    WHERE username = %s
                    """,
                    (username,)
                )
                return cursor.fetchone()
    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong ket noi duoc he thong tai khoan."
        ) from None


def current_user(request: Request):
    username = request.session.get("username")

    if not username:
        audit_event(
            None, None, "ACCESS_DENIED", "DENIED",
            reason_code="LOGIN_REQUIRED"
        )
        raise HTTPException(
            status_code=401,
            detail="Ban can dang nhap."
        )

    record = find_user(username)

    if not record or not record[3]:
        request.session.clear()
        audit_event(
            username, None, "ACCESS_DENIED", "DENIED",
            reason_code="INVALID_SESSION"
        )
        raise HTTPException(
            status_code=401,
            detail="Phien dang nhap khong hop le."
        )

    if (
        record[4]
        and request.session.get("mfa_verified") is not True
    ):
        audit_event(
            username, record[2],
            "ACCESS_DENIED", "DENIED",
            reason_code="MFA_REQUIRED"
        )
        raise HTTPException(
            status_code=401,
            detail="Can xac minh OTP."
        )

    user = {
        "username": record[0],
        "role": record[2]
    }

    request.state.edusecure_user = user
    return user


def admin_only(
    request: Request,
    user=Depends(current_user)
):
    if user["role"] != "admin":
        audit_event(
            user["username"],
            user["role"],
            "ACCESS_DENIED",
            "DENIED",
            record_id=request.path_params.get("student_id"),
            reason_code="ADMIN_ONLY"
        )
        raise HTTPException(
            status_code=403,
            detail="Ban khong co quyen thuc hien chuc nang nay."
        )

    return user


def check_csrf(request: Request):
    expected = request.session.get("csrf")
    received = request.headers.get("X-CSRF-Token", "")

    if (
        not expected
        or not received
        or not secrets.compare_digest(expected, received)
    ):
        user = getattr(
            request.state, "edusecure_user", {}
        )

        audit_event(
            user.get("username"),
            user.get("role"),
            "ACCESS_DENIED",
            "DENIED",
            record_id=request.path_params.get("student_id"),
            reason_code="INVALID_CSRF"
        )

        raise HTTPException(
            status_code=403,
            detail="Yeu cau bao mat khong hop le."
        )


# =====================================================
# 4. DANG NHAP MAT KHAU
# =====================================================

@app.post("/api/auth/login")
def login(data: LoginInput, request: Request):
    username = data.username.strip()

    if not username:
        raise HTTPException(
            status_code=401,
            detail="Sai tai khoan hoac mat khau."
        )

    login_state = "FAILED"
    user_record = None

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(71742, hashtext(%s))",
                    (username,)
                )

                cursor.execute(
                    """
                    SELECT EXISTS (
                        SELECT 1 FROM audit_logs
                        WHERE username = %s
                          AND action = 'LOGIN_LOCK'
                          AND outcome = 'DENIED'
                          AND created_at >
                              NOW() - INTERVAL '15 minutes'
                    )
                    """,
                    (username,)
                )

                already_locked = cursor.fetchone()[0]

                if already_locked:
                    write_audit(
                        cursor, username, None,
                        "LOGIN", "DENIED",
                        reason_code="ACCOUNT_TEMP_LOCKED"
                    )
                    login_state = "LOCKED"

                else:
                    cursor.execute(
                        """
                        SELECT
                            username,
                            password_hash,
                            role,
                            is_active,
                            totp_enabled
                        FROM app_users
                        WHERE username = %s
                        """,
                        (username,)
                    )

                    user_record = cursor.fetchone()

                    password_hash = (
                        user_record[1]
                        if user_record and user_record[3]
                        else DUMMY_PASSWORD_HASH
                    )

                    try:
                        password_ok = password_hasher.verify(
                            password_hash,
                            data.password
                        )
                    except (
                        VerificationError,
                        InvalidHashError
                    ):
                        password_ok = False

                    if (
                        user_record
                        and user_record[3]
                        and password_ok
                    ):
                        if user_record[4]:
                            write_audit(
                                cursor,
                                username,
                                user_record[2],
                                "LOGIN_PASSWORD",
                                "SUCCESS",
                                reason_code="MFA_PENDING"
                            )
                            login_state = "MFA_PENDING"
                        else:
                            write_audit(
                                cursor,
                                username,
                                user_record[2],
                                "LOGIN",
                                "SUCCESS"
                            )
                            login_state = "SUCCESS"

                    else:
                        write_audit(
                            cursor, username, None,
                            "LOGIN", "FAILED",
                            reason_code="INVALID_CREDENTIALS"
                        )

                        cursor.execute(
                            """
                            SELECT COUNT(*)
                            FROM audit_logs
                            WHERE username = %s
                              AND action = 'LOGIN'
                              AND outcome = 'FAILED'
                              AND created_at > GREATEST(
                                  NOW() - INTERVAL '15 minutes',
                                  COALESCE(
                                      (
                                          SELECT MAX(created_at)
                                          FROM audit_logs
                                          WHERE username = %s
                                            AND action = 'LOGIN'
                                            AND outcome = 'SUCCESS'
                                      ),
                                      '-infinity'::timestamptz
                                  )
                              )
                            """,
                            (username, username)
                        )

                        failures = cursor.fetchone()[0]

                        if failures >= LOGIN_FAILURE_LIMIT:
                            write_audit(
                                cursor, username, None,
                                "LOGIN_LOCK", "DENIED",
                                reason_code="FIVE_FAILED_LOGINS"
                            )
                            login_state = "LOCKED"

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong kiem tra duoc trang thai dang nhap."
        ) from None

    if login_state == "LOCKED":
        raise HTTPException(
            status_code=429,
            detail="Dang nhap tam khoa 15 phut."
        )

    if login_state not in ("SUCCESS", "MFA_PENDING"):
        raise HTTPException(
            status_code=401,
            detail="Sai tai khoan hoac mat khau."
        )

    request.session.clear()

    if login_state == "MFA_PENDING":
        request.session["pending_2fa"] = user_record[0]
        request.session["pending_started"] = int(time())
        request.session["pending_csrf"] = secrets.token_urlsafe(32)

        return {
            "message": "Can xac minh OTP.",
            "requires_2fa": True,
            "username": user_record[0],
            "role": user_record[2]
        }

    request.session["username"] = user_record[0]
    request.session["csrf"] = secrets.token_urlsafe(32)
    request.session["mfa_verified"] = True

    return {
        "message": "Dang nhap thanh cong.",
        "requires_2fa": False,
        "username": user_record[0],
        "role": user_record[2]
    }


# =====================================================
# 5. GOOGLE AUTHENTICATOR TOTP
# =====================================================

def pending_username(request: Request):
    username = request.session.get("pending_2fa")
    started = request.session.get("pending_started")

    if not username or not isinstance(started, int):
        raise HTTPException(
            status_code=401,
            detail="Chua xac minh mat khau."
        )

    if (
        time() - started > MFA_TIMEOUT_SECONDS
        or time() < started - 30
    ):
        request.session.clear()
        raise HTTPException(
            status_code=401,
            detail="Phien OTP het han. Hay dang nhap lai."
        )

    return username


def derive_totp_key():
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"EduSecure/TOTP-secret-encryption/v1"
    ).derive(
        SESSION_SECRET.encode("utf-8")
    )


def verify_otp_secret(
    username, code, ciphertext, nonce, last_step
):
    try:
        aad = (
            f"EduSecure|TOTP|{username}"
        ).encode("utf-8")

        secret = AESGCM(
            derive_totp_key()
        ).decrypt(
            nonce,
            ciphertext,
            aad
        ).decode("ascii")

        totp = pyotp.TOTP(
            secret,
            digits=6,
            interval=30
        )

        now_step = int(time()) // 30

        for step in (
            now_step - 1,
            now_step,
            now_step + 1
        ):
            if (
                step >= 0
                and (
                    last_step is None
                    or step > last_step
                )
            ):
                if secrets.compare_digest(
                    totp.at(step * 30),
                    code
                ):
                    return step

    except (
        ValueError,
        TypeError,
        UnicodeDecodeError,
        InvalidTag
    ):
        raise HTTPException(
            status_code=503,
            detail="Khong kiem tra duoc khoa 2FA. "
                   "Kiem tra SESSION_SECRET."
        ) from None

    return None


def hash_recovery(username, code):
    normalized = (
        code.replace("-", "")
        .replace(" ", "")
        .upper()
    )

    if not re.fullmatch(
        r"[A-F0-9]{32}",
        normalized
    ):
        return None

    message = (
        f"EduSecure/MFA-RECOVERY/v1|"
        f"{username}|{normalized}"
    )

    return sha256(
        message.encode("utf-8")
    ).hexdigest()


# =====================================================
# 6. GIAO DIEN NHAP OTP
# =====================================================

MFA_HTML = """<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EduSecure - Xác thực hai lớp</title>
<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/static/css/style.css?v=54899a9e7e50">
</head>
<body class="mfa-page">
<main class="mfa-card">
    <div class="brand"><span class="brand-icon"><img src="/static/favicon.svg" width="34" height="34" alt=""></span><span><strong>Edu<span>Secure</span></strong><small>STUDENT DATA PROTECTION</small></span></div>
    <h1>Xác thực hai lớp</h1>
    <p>
        Mở <b>Google Authenticator</b> trên điện thoại
        và nhập mã OTP 6 chữ số của
        <b>tài khoản EduSecure của bạn</b>.
    </p>
    <form id="form">
        <label for="code">OTP hoặc mã khôi phục</label>
        <input
            id="code"
            type="text"
            autocomplete="one-time-code"
            maxlength="40"
            required
            autofocus
        >
        <button id="submit" type="submit" class="btn btn-primary">
            Xác minh và đăng nhập
        </button>
    </form>

    <p id="msg" role="alert"></p>

    <small>
        Mã OTP thường đổi sau 30 giây.
        Phiên xác thực hết hạn sau 5 phút.
    </small>

    <a href="/api/auth/cancel-2fa">
        Quay về đăng nhập
    </a>
</main>

<script>
const csrf = "__MFA_CSRF__";

document.getElementById("form").addEventListener(
    "submit",
    async function (event) {
        event.preventDefault();

        const input = document.getElementById("code");
        const button = document.getElementById("submit");
        const message = document.getElementById("msg");

        button.disabled = true;
        message.textContent = "";

        try {
            const response = await fetch(
                "/api/auth/verify-2fa",
                {
                    method: "POST",
                    credentials: "same-origin",
                    cache: "no-store",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRF-Token": csrf
                    },
                    body: JSON.stringify({
                        code: input.value.trim()
                    })
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Xác minh thất bại."
                );
            }

            input.value = "";
            window.location.replace("/");

        } catch (error) {
            message.textContent = error.message;
            input.value = "";
            input.focus();

        } finally {
            button.disabled = false;
        }
    }
);
</script>
</body>
</html>"""


@app.get("/2fa", response_class=HTMLResponse)
def two_factor_page(request: Request):
    try:
        pending_username(request)

    except HTTPException:
        return RedirectResponse(
            "/",
            status_code=303
        )

    csrf = request.session.get("pending_csrf", "")

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{20,100}",
        csrf
    ):
        request.session.clear()
        return RedirectResponse(
            "/",
            status_code=303
        )

    html = MFA_HTML.replace(
        "__MFA_CSRF__",
        csrf
    )

    response = HTMLResponse(html)

    response.headers["Cache-Control"] = (
        "no-store, private, max-age=0"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"

    return response


@app.get("/api/auth/cancel-2fa")
def cancel_two_factor(request: Request):
    request.session.clear()

    return RedirectResponse(
        "/",
        status_code=303
    )


# =====================================================
# 7. XAC MINH OTP VA MA KHOI PHUC
# =====================================================

@app.post("/api/auth/verify-2fa")
def verify_two_factor(
    data: OtpInput,
    request: Request
):
    username = pending_username(request)

    csrf = request.session.get("pending_csrf", "")
    received = request.headers.get("X-CSRF-Token", "")

    if (
        not csrf
        or not received
        or not secrets.compare_digest(csrf, received)
    ):
        raise HTTPException(
            status_code=403,
            detail="CSRF khong hop le."
        )

    code = data.code.strip().upper()
    state = "INVALID"
    role = None

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT pg_advisory_xact_lock(
                        71743,
                        hashtext(%s)
                    )
                    """,
                    (username,)
                )

                cursor.execute(
                    """
                    SELECT EXISTS (
                        SELECT 1
                        FROM audit_logs
                        WHERE username = %s
                          AND action = 'MFA_LOCK'
                          AND outcome = 'DENIED'
                          AND created_at >
                              NOW() - INTERVAL '15 minutes'
                    )
                    """,
                    (username,)
                )

                if cursor.fetchone()[0]:
                    write_audit(
                        cursor,
                        username,
                        None,
                        "MFA_VERIFY",
                        "DENIED",
                        reason_code="MFA_TEMP_LOCKED"
                    )
                    state = "LOCKED"

                else:
                    cursor.execute(
                        """
                        SELECT
                            role,
                            is_active,
                            totp_enabled,
                            totp_secret_ciphertext,
                            totp_nonce,
                            totp_last_step
                        FROM app_users
                        WHERE username = %s
                        FOR UPDATE
                        """,
                        (username,)
                    )

                    row = cursor.fetchone()

                    if not row or not row[1] or not row[2]:
                        write_audit(
                            cursor,
                            username,
                            None,
                            "MFA_VERIFY",
                            "DENIED",
                            reason_code="INVALID_MFA_ACCOUNT"
                        )
                        state = "INVALID_ACCOUNT"

                    else:
                        role = row[0]
                        step = None
                        recovered = False

                        if re.fullmatch(r"[0-9]{6}", code):
                            step = verify_otp_secret(
                                username,
                                code,
                                bytes(row[3]),
                                bytes(row[4]),
                                row[5]
                            )

                        else:
                            recovery_hash = hash_recovery(
                                username,
                                code
                            )

                            if recovery_hash is not None:
                                cursor.execute(
                                    """
                                    SELECT id
                                    FROM mfa_recovery_codes
                                    WHERE username = %s
                                      AND code_hash = %s
                                      AND used_at IS NULL
                                    FOR UPDATE
                                    """,
                                    (
                                        username,
                                        recovery_hash
                                    )
                                )

                                recovery = cursor.fetchone()

                                if recovery:
                                    cursor.execute(
                                        """
                                        UPDATE mfa_recovery_codes
                                        SET used_at = NOW()
                                        WHERE id = %s
                                        """,
                                        (recovery[0],)
                                    )
                                    recovered = True

                        if step is not None or recovered:
                            if step is not None:
                                cursor.execute(
                                    """
                                    UPDATE app_users
                                    SET totp_last_step = %s
                                    WHERE username = %s
                                    """,
                                    (step, username)
                                )

                            write_audit(
                                cursor,
                                username,
                                role,
                                "MFA_VERIFY",
                                "SUCCESS",
                                reason_code=(
                                    "RECOVERY"
                                    if recovered
                                    else "TOTP"
                                )
                            )

                            write_audit(
                                cursor,
                                username,
                                role,
                                "LOGIN",
                                "SUCCESS"
                            )

                            state = "SUCCESS"

                        else:
                            write_audit(
                                cursor,
                                username,
                                role,
                                "MFA_VERIFY",
                                "FAILED",
                                reason_code="INVALID_OTP_OR_RECOVERY"
                            )

                            cursor.execute(
                                """
                                SELECT COUNT(*)
                                FROM audit_logs
                                WHERE username = %s
                                  AND action = 'MFA_VERIFY'
                                  AND outcome = 'FAILED'
                                  AND created_at >
                                      NOW() - INTERVAL '15 minutes'
                                """,
                                (username,)
                            )

                            failures = cursor.fetchone()[0]

                            if failures >= MFA_MAX_FAILURES:
                                write_audit(
                                    cursor,
                                    username,
                                    role,
                                    "MFA_LOCK",
                                    "DENIED",
                                    reason_code="FIVE_FAILED_MFA"
                                )
                                state = "LOCKED"

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong kiem tra duoc ma OTP."
        ) from None

    if state == "LOCKED":
        request.session.clear()

        raise HTTPException(
            status_code=429,
            detail="Xac thuc OTP tam khoa 15 phut."
        )

    if state == "INVALID_ACCOUNT":
        request.session.clear()

        raise HTTPException(
            status_code=401,
            detail="Tai khoan khong hop le."
        )

    if state != "SUCCESS":
        raise HTTPException(
            status_code=401,
            detail="OTP hoac ma khoi phuc khong dung."
        )

    request.session.clear()
    request.session["username"] = username
    request.session["csrf"] = secrets.token_urlsafe(32)
    request.session["mfa_verified"] = True

    return {
        "message": "Xac minh 2FA thanh cong.",
        "username": username,
        "role": role
    }


# =====================================================
# 8. THONG TIN TAI KHOAN VA DANG XUAT
# =====================================================

@app.get("/api/auth/me")
def auth_me(
    request: Request,
    user=Depends(current_user)
):
    return {
        "username": user["username"],
        "role": user["role"],
        "csrf_token": request.session.get("csrf")
    }


@app.post("/api/auth/logout")
def logout(
    request: Request,
    user=Depends(current_user)
):
    check_csrf(request)

    audit_event(
        user["username"],
        user["role"],
        "LOGOUT",
        "SUCCESS"
    )

    request.session.clear()

    return {
        "message": "Dang xuat thanh cong."
    }


# =====================================================
# 9. DU LIEU SINH VIEN
# =====================================================

class StudentInput(BaseModel):
    id: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=10, max_length=10)
    address: str = Field(min_length=1, max_length=200)

    @field_validator(
        "id",
        "name",
        "phone",
        "address",
        mode="before"
    )
    @classmethod
    def clean_text(cls, value):
        return "" if value is None else str(value).strip()

    @field_validator("id")
    @classmethod
    def validate_id(cls, value):
        if not re.fullmatch(
            r"[A-Za-z0-9_-]+",
            value
        ):
            raise ValueError("MSSV khong hop le.")

        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value):
        if not re.fullmatch(
            r"0[0-9]{9}",
            value
        ):
            raise ValueError(
                "So dien thoai phai co 10 chu so, bat dau bang 0."
            )

        return value


INSERT_SQL = """
INSERT INTO students (
    mssv,
    full_name,
    phone_ciphertext,
    phone_nonce,
    address_ciphertext,
    address_nonce,
    wrapped_dek,
    kek_name
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""


def save_encrypted_student(cursor, student):
    encrypted = encrypt_student(
        student.id,
        student.phone,
        student.address
    )

    cursor.execute(
        INSERT_SQL,
        (
            student.id,
            student.name,
            encrypted["phone_ciphertext"],
            encrypted["phone_nonce"],
            encrypted["address_ciphertext"],
            encrypted["address_nonce"],
            encrypted["wrapped_dek"],
            encrypted["kek_name"]
        )
    )


# =====================================================
# 10. GIAO DIEN
# =====================================================

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if request.session.get("pending_2fa"):
        try:
            pending_username(request)
            return RedirectResponse(
                "/2fa",
                status_code=303
            )
        except HTTPException:
            pass

    username = request.session.get("username")
    record = find_user(username) if username else None

    if (
        record
        and record[3]
        and (
            not record[4]
            or request.session.get("mfa_verified") is True
        )
    ):
        page = "index.html"

    else:
        request.session.clear()
        page = "login.html"

    response = templates.TemplateResponse(
        request=request,
        name=page
    )

    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/keys", response_class=HTMLResponse)
def keys_page(
    request: Request,
    user=Depends(admin_only)
):
    response = templates.TemplateResponse(
        request=request,
        name="keys.html"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/security", response_class=HTMLResponse)
def security_page(
    request: Request,
    user=Depends(admin_only)
):
    response = templates.TemplateResponse(
        request=request,
        name="security.html"
    )
    response.headers["Cache-Control"] = (
        "no-store, private, max-age=0"
    )
    return response


@app.get("/api/health")
def health():
    return {
        "application": "EduSecure",
        "status": "running",
        "version": "1.0.0"
    }


# =====================================================
# 11. QUAN LY KHOA
# =====================================================

@app.get("/api/keys/status")
def key_status(user=Depends(admin_only)):
    key_name = KEY_NAME
    if key_name != "edusecure-kek":
        raise HTTPException(
            status_code=503,
            detail="Cau hinh Vault chua hop le."
        )

    try:
        vault_response = request_local_vault(
            "GET", f"transit/keys/{key_name}", timeout=8
        )
        info = vault_response.json()["data"]

        key_versions = [
            int(value)
            for value in info.get("keys", {}).keys()
        ]

        latest = int(
            info.get("latest_version")
            or max(key_versions)
        )

        minimum = int(
            info.get("min_decryption_version", 1)
        )

        key_type = str(
            info.get("type", "unknown")
        )

    except (
        requests.RequestException,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError
    ):
        raise HTTPException(
            status_code=503,
            detail="Khong doc duoc khoa Vault. "
                   "Kiem tra Unseal, token va ACL."
        ) from None

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        split_part(wrapped_dek, ':', 2),
                        COUNT(*)
                    FROM students
                    WHERE kek_name = %s
                    GROUP BY 1
                    """,
                    (key_name,)
                )

                results = cursor.fetchall()

                cursor.execute(
                    "SELECT COUNT(*) FROM students"
                )
                total_students = cursor.fetchone()[0]

                write_audit(
                    cursor,
                    user["username"],
                    user["role"],
                    "KEY_STATUS_READ",
                    "SUCCESS"
                )

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong doc duoc PostgreSQL."
        ) from None

    counts = {}

    for label, amount in results:
        if re.fullmatch(
            r"v[1-9][0-9]*",
            label or ""
        ):
            counts[int(label[1:])] = int(amount)

    versions = sorted(
        set(range(1, latest + 1)) | set(counts)
    )

    return {
        "vault_connected": True,
        "key_name": key_name,
        "key_type": key_type,
        "latest_version": latest,
        "minimum_decryption_version": minimum,
        "total_students": int(total_students),
        "wrapped_dek_versions": [
            {
                "version": version,
                "count": counts.get(version, 0)
            }
            for version in versions
        ]
    }


# =====================================================
# 12. NHAT KY BAO MAT
# =====================================================

@app.get("/api/audit-logs")
def list_audit_logs(
    response: Response,
    user=Depends(admin_only)
):
    response.headers["Cache-Control"] = (
        "no-store, private, max-age=0"
    )

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        id,
                        username,
                        user_role,
                        action,
                        outcome,
                        record_id,
                        reason_code,
                        created_at
                    FROM audit_logs
                    ORDER BY id DESC
                    LIMIT 100
                    """
                )

                rows = cursor.fetchall()

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong doc duoc nhat ky."
        ) from None

    return {
        "total_returned": len(rows),
        "logs": [
            {
                "id": row[0],
                "username": row[1],
                "role": row[2],
                "action": row[3],
                "outcome": row[4],
                "record_id": row[5],
                "reason_code": row[6],
                "created_at": row[7].isoformat()
            }
            for row in rows
        ]
    }


# =====================================================
# 13. DANH SACH SINH VIEN
# =====================================================

@app.get("/api/students")
def get_students(user=Depends(current_user)):
    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT mssv, full_name
                    FROM students
                    ORDER BY created_at DESC, mssv
                    """
                )

                return [
                    {
                        "id": row[0],
                        "name": row[1],
                        "phone": "Da ma hoa",
                        "address": "Da ma hoa",
                        "encrypted": True
                    }
                    for row in cursor.fetchall()
                ]

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong tai duoc danh sach."
        ) from None


# =====================================================
# 14. THEM SINH VIEN
# =====================================================

@app.post("/api/students", status_code=201)
def add_student(
    student: StudentInput,
    request: Request,
    user=Depends(admin_only)
):
    check_csrf(request)

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM students WHERE mssv = %s",
                    (student.id,)
                )

                if cursor.fetchone():
                    raise HTTPException(
                        status_code=409,
                        detail="Ma sinh vien da ton tai."
                    )

                save_encrypted_student(
                    cursor,
                    student
                )

                write_audit(
                    cursor,
                    user["username"],
                    user["role"],
                    "STUDENT_ADD",
                    "SUCCESS",
                    record_id=student.id
                )

        return {
            "message": "Da ma hoa va luu ho so.",
            "id": student.id,
            "encrypted": True
        }

    except UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="Ma sinh vien da ton tai."
        ) from None

    except (
        psycopg.Error,
        RuntimeError,
        ValueError,
        KeyError
    ):
        raise HTTPException(
            status_code=503,
            detail="Khong the ma hoa hoac luu ho so."
        ) from None


# =====================================================
# 15. GIAI MA SINH VIEN
# =====================================================

@app.post("/api/students/{student_id}/decrypt")
def decrypt_student_api(
    student_id: str,
    request: Request,
    response: Response,
    user=Depends(admin_only)
):
    check_csrf(request)

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        mssv,
                        phone_ciphertext,
                        phone_nonce,
                        address_ciphertext,
                        address_nonce,
                        wrapped_dek,
                        kek_name
                    FROM students
                    WHERE mssv = %s
                    """,
                    (student_id,)
                )

                row = cursor.fetchone()

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong doc duoc ban ma."
        ) from None

    if not row:
        audit_event(
            user["username"],
            user["role"],
            "STUDENT_DECRYPT",
            "FAILED",
            record_id=student_id,
            reason_code="NOT_FOUND"
        )

        raise HTTPException(
            status_code=404,
            detail="Khong tim thay ho so."
        )

    encrypted_record = {
        "mssv": row[0],
        "phone_ciphertext": row[1],
        "phone_nonce": row[2],
        "address_ciphertext": row[3],
        "address_nonce": row[4],
        "wrapped_dek": row[5],
        "kek_name": row[6]
    }

    try:
        decrypted = decrypt_student(
            encrypted_record
        )

    except Exception:
        audit_event(
            user["username"],
            user["role"],
            "STUDENT_DECRYPT",
            "FAILED",
            record_id=student_id,
            reason_code="DECRYPT_UNAVAILABLE"
        )

        raise HTTPException(
            status_code=503,
            detail="Khong giai ma duoc. "
                   "Kiem tra Vault va tinh toan ven du lieu."
        ) from None

    audit_event(
        user["username"],
        user["role"],
        "STUDENT_DECRYPT",
        "SUCCESS",
        record_id=student_id
    )

    response.headers["Cache-Control"] = (
        "no-store, private, max-age=0"
    )
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return {
        "id": decrypted["mssv"],
        "phone": decrypted["phone"],
        "address": decrypted["address"]
    }


# =====================================================
# 16. XOA SINH VIEN
# =====================================================

@app.delete("/api/students/{student_id}")
def delete_student(
    student_id: str,
    request: Request,
    user=Depends(admin_only)
):
    check_csrf(request)

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM students
                    WHERE mssv = %s
                    RETURNING mssv
                    """,
                    (student_id,)
                )

                if not cursor.fetchone():
                    raise HTTPException(
                        status_code=404,
                        detail="Khong tim thay ho so."
                    )

                write_audit(
                    cursor,
                    user["username"],
                    user["role"],
                    "STUDENT_DELETE",
                    "SUCCESS",
                    record_id=student_id
                )

        return {
            "message": "Da xoa ho so."
        }

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong the xoa ho so."
        ) from None


# =====================================================
# 17. TAI FILE EXCEL MAU
# =====================================================

@app.get("/api/excel-template")
def excel_template(user=Depends(admin_only)):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Danh sach sinh vien"

    sheet.append([
        "MSSV",
        "Họ và tên",
        "Số điện thoại",
        "Địa chỉ"
    ])

    for values in [
        ["SV001", "Nguyễn Văn A", "0901234567", "Bình Dương"],
        ["SV002", "Trần Thị B", "0912345678", "Đồng Nai"],
        ["SV003", "Lê Văn C", "0987654321", "TP. Hồ Chí Minh"]
    ]:
        sheet.append(values)

    for cell in sheet[1]:
        cell.font = Font(
            color="FFFFFF",
            bold=True
        )
        cell.fill = PatternFill(
            fill_type="solid",
            fgColor="17365D"
        )

    for col, width in [
        ("A", 18),
        ("B", 30),
        ("C", 20),
        ("D", 35)
    ]:
        sheet.column_dimensions[col].width = width

    for row in sheet.iter_rows(min_row=2):
        row[0].number_format = "@"
        row[2].number_format = "@"

    output = BytesIO()
    workbook.save(output)
    workbook.close()

    return Response(
        content=output.getvalue(),
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition":
                'attachment; filename="EduSecure_Excel_Mau.xlsx"'
        }
    )


# =====================================================
# 18. IMPORT EXCEL
# =====================================================

@app.post("/api/import-excel")
async def import_excel(
    request: Request,
    file: UploadFile = File(...),
    user=Depends(admin_only)
):
    check_csrf(request)

    if (
        not file.filename
        or not file.filename.lower().endswith(".xlsx")
    ):
        raise HTTPException(
            status_code=400,
            detail="Chi nhan Excel .xlsx."
        )

    limit = 5 * 1024 * 1024

    try:
        contents = await file.read(limit + 1)
    finally:
        await file.close()

    if len(contents) > limit:
        raise HTTPException(
            status_code=400,
            detail="Excel vuot qua 5 MB."
        )

    try:
        workbook = load_workbook(
            BytesIO(contents),
            read_only=True,
            data_only=True
        )

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Khong doc duoc Excel."
        ) from None

    added = 0
    duplicates = 0
    invalid = 0
    errors = []
    limited = False

    try:
        rows = workbook.active.iter_rows(
            values_only=True
        )

        header = next(rows, None)

        expected = [
            "mssv",
            "họ và tên",
            "số điện thoại",
            "địa chỉ"
        ]

        received = [
            str(value or "").strip().casefold()
            for value in (header or ())[:4]
        ]

        if received != expected:
            raise HTTPException(
                status_code=400,
                detail="Sai ten hoac thu tu bon cot Excel."
            )

        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT mssv FROM students"
                )

                existing = {
                    row[0]
                    for row in cursor.fetchall()
                }

                for number, row in enumerate(
                    rows,
                    start=2
                ):
                    if number > 1001:
                        limited = True
                        break

                    if all(
                        value is None
                        or str(value).strip() == ""
                        for value in row
                    ):
                        continue

                    values = list(row) + [None] * 4

                    try:
                        student = StudentInput(
                            id=values[0],
                            name=values[1],
                            phone=values[2],
                            address=values[3]
                        )

                    except ValidationError:
                        invalid += 1

                        if len(errors) < 5:
                            errors.append(
                                f"Dong {number}: du lieu khong hop le."
                            )

                        continue

                    if student.id in existing:
                        duplicates += 1
                        continue

                    save_encrypted_student(
                        cursor,
                        student
                    )

                    existing.add(student.id)
                    added += 1

                write_audit(
                    cursor,
                    user["username"],
                    user["role"],
                    "EXCEL_IMPORT",
                    "SUCCESS",
                    reason_code="IMPORT_FINISHED"
                )

                total = len(existing)

        return {
            "added": added,
            "duplicates": duplicates,
            "invalid": invalid,
            "errors": errors,
            "limited": limited,
            "total": total,
            "encrypted": True
        }

    except HTTPException:
        raise

    except UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="Co MSSV trung khi luu."
        ) from None

    except (
        psycopg.Error,
        RuntimeError,
        ValueError,
        KeyError
    ):
        raise HTTPException(
            status_code=503,
            detail="Import that bai. PostgreSQL da rollback."
        ) from None

    finally:
        workbook.close()


# ==========================================
# EDUSECURE - TRANG CANH BAO BAO MAT
# ==========================================

@app.get("/alerts", response_class=HTMLResponse)
def alerts_page(
    request: Request,
    user=Depends(admin_only)
):
    response = templates.TemplateResponse(
        request=request,
        name="alerts.html"
    )

    response.headers["Cache-Control"] = (
        "no-store, private, max-age=0"
    )

    return response

from viewer_accounts import router as viewer_router
app.include_router(viewer_router)
