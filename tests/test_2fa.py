
import importlib
import os

import pytest
import pyotp
from fastapi import HTTPException
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


USERNAME = "admin_test"
TEST_SECRET = "test-secret-" * 4
FIXED_TIME = 1800000000


@pytest.fixture
def mfa(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", TEST_SECRET)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")

    app = importlib.import_module("main")

    monkeypatch.setattr(app, "SESSION_SECRET", TEST_SECRET)
    monkeypatch.setattr(app, "time", lambda: FIXED_TIME)

    return app


@pytest.fixture
def otp_data(mfa):
    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret, digits=6, interval=30)

    nonce = os.urandom(12)
    aad = f"EduSecure|TOTP|{USERNAME}".encode()

    ciphertext = AESGCM(
        mfa.derive_totp_key()
    ).encrypt(nonce, secret.encode("ascii"), aad)

    return totp, ciphertext, nonce


# Test 1: OTP hop le
def test_valid_otp(mfa, otp_data):
    totp, ciphertext, nonce = otp_data

    result = mfa.verify_otp_secret(
        USERNAME,
        totp.at(FIXED_TIME),
        ciphertext,
        nonce,
        None
    )

    assert result == FIXED_TIME // 30


# Test 2: OTP khong hop le
def test_invalid_otp(mfa, otp_data):
    totp, ciphertext, nonce = otp_data

    valid_codes = {
        totp.at(FIXED_TIME + offset)
        for offset in (-30, 0, 30)
    }

    wrong_code = next(
        f"{i:06d}" for i in range(1000000)
        if f"{i:06d}" not in valid_codes
    )

    result = mfa.verify_otp_secret(
        USERNAME,
        wrong_code,
        ciphertext,
        nonce,
        None
    )

    assert result is None


# Test 3: Tu choi OTP da su dung
def test_replayed_otp(mfa, otp_data):
    totp, ciphertext, nonce = otp_data

    result = mfa.verify_otp_secret(
        USERNAME,
        totp.at(FIXED_TIME),
        ciphertext,
        nonce,
        FIXED_TIME // 30 + 1
    )

    assert result is None


# Test 4: Khoa TOTP bi thay doi
def test_tampered_totp_secret(mfa, otp_data):
    totp, ciphertext, nonce = otp_data

    changed = bytearray(ciphertext)
    changed[0] ^= 1

    with pytest.raises(HTTPException) as error:
        mfa.verify_otp_secret(
            USERNAME,
            totp.at(FIXED_TIME),
            bytes(changed),
            nonce,
            None
        )

    assert error.value.status_code == 503


# Test 5: Nonce TOTP bi thay doi
def test_tampered_totp_nonce(mfa, otp_data):
    totp, ciphertext, nonce = otp_data

    changed = bytearray(nonce)
    changed[0] ^= 1

    with pytest.raises(HTTPException) as error:
        mfa.verify_otp_secret(
            USERNAME,
            totp.at(FIXED_TIME),
            ciphertext,
            bytes(changed),
            None
        )

    assert error.value.status_code == 503


# Test 6: Khoa TOTP cua tai khoan khac
def test_wrong_totp_username(mfa, otp_data):
    totp, ciphertext, nonce = otp_data

    with pytest.raises(HTTPException) as error:
        mfa.verify_otp_secret(
            "another_user",
            totp.at(FIXED_TIME),
            ciphertext,
            nonce,
            None
        )

    assert error.value.status_code == 503
