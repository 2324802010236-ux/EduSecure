
import os
import base64
from types import SimpleNamespace

import pytest
import requests
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

import crypto_service as crypto


# Du lieu sinh vien gia lap
MSSV = "SV_TEST_001"
PHONE = "0901234567"
ADDRESS = "Dia chi sinh vien gia lap"


# Thay doi mot byte nhung giu nguyen do dai
def flip_byte(data):
    changed = bytearray(data)
    changed[0] ^= 1
    return bytes(changed)


# Mo phong Vault Transit bang AES-GCM thuc
@pytest.fixture(autouse=True)
def test_vault(monkeypatch):

    # Cho phep kiem thu voi Vault that
    if os.getenv("EDUSECURE_TEST_REAL_VAULT") == "1":
        return

    kek = AESGCM(AESGCM.generate_key(bit_length=256))

    def fake_request(method, endpoint, *, timeout, payload=None):

        if endpoint == f"transit/datakey/plaintext/{crypto.KEY_NAME}":

            dek = os.urandom(32)
            nonce = os.urandom(12)

            wrapped = nonce + kek.encrypt(nonce, dek, None)

            result = {
                "plaintext": base64.b64encode(dek).decode(),
                "ciphertext": "vault:v2:" +
                base64.b64encode(wrapped).decode()
            }

            return SimpleNamespace(
                json=lambda: {"data": result}
            )

        if endpoint == f"transit/decrypt/{crypto.KEY_NAME}":

            try:
                encoded = payload["ciphertext"].split(":", 2)[2]
                wrapped = base64.b64decode(
                    encoded, validate=True
                )

                nonce = wrapped[:12]
                ciphertext = wrapped[12:]

                dek = kek.decrypt(nonce, ciphertext, None)

            except (InvalidTag, ValueError, IndexError):
                response = requests.Response()
                response.status_code = 400
                response.raise_for_status()

            result = {
                "plaintext": base64.b64encode(dek).decode()
            }

            return SimpleNamespace(
                json=lambda: {"data": result}
            )

        raise AssertionError("Vault endpoint khong hop le")

    monkeypatch.setattr(
        crypto, "request_local_vault", fake_request
    )


# Tao ho so ma hoa truoc moi bai test
@pytest.fixture
def encrypted_student():

    record = crypto.encrypt_student(
        MSSV, PHONE, ADDRESS
    )

    # Xac nhan du lieu ban dau giai ma duoc
    result = crypto.decrypt_student(record)

    assert result["phone"] == PHONE
    assert result["address"] == ADDRESS

    return record


# Test 1: Ma hoa va giai ma binh thuong
def test_encrypt_decrypt_success(encrypted_student):

    record = encrypted_student

    assert record["phone_ciphertext"] != PHONE.encode()
    assert record["address_ciphertext"] != ADDRESS.encode()

    assert len(record["phone_nonce"]) == 12
    assert len(record["address_nonce"]) == 12

    result = crypto.decrypt_student(record)

    assert result["mssv"] == MSSV
    assert result["phone"] == PHONE
    assert result["address"] == ADDRESS


# Test 2 va 3: Ciphertext bi thay doi
@pytest.mark.parametrize(
    "field",
    ["phone_ciphertext", "address_ciphertext"]
)
def test_tampered_ciphertext(encrypted_student, field):

    record = encrypted_student.copy()
    record[field] = flip_byte(record[field])

    with pytest.raises(
        ValueError,
        match="Du lieu bi thay doi hoac xac thuc that bai"
    ):
        crypto.decrypt_student(record)


# Test 4 va 5: Nonce bi thay doi
@pytest.mark.parametrize(
    "field",
    ["phone_nonce", "address_nonce"]
)
def test_tampered_nonce(encrypted_student, field):

    record = encrypted_student.copy()
    record[field] = flip_byte(record[field])

    assert len(record[field]) == 12

    with pytest.raises(
        ValueError,
        match="Du lieu bi thay doi hoac xac thuc that bai"
    ):
        crypto.decrypt_student(record)


# Test 6: Wrapped DEK bi thay doi
def test_tampered_wrapped_dek(encrypted_student):

    record = encrypted_student.copy()

    prefix, version, encoded = record[
        "wrapped_dek"
    ].split(":", 2)

    wrapped = base64.b64decode(encoded)
    changed = flip_byte(wrapped)

    record["wrapped_dek"] = (
        f"{prefix}:{version}:"
        + base64.b64encode(changed).decode()
    )

    with pytest.raises(
        RuntimeError,
        match="Vault tra ve HTTP 400"
    ):
        crypto.decrypt_student(record)
