from pathlib import Path
import base64
import os

import requests
from dotenv import load_dotenv
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

# ==========================================
# EDUSECURE - ENVELOPE ENCRYPTION SERVICE
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

VAULT_ADDR = os.getenv(
    "VAULT_ADDR", "http://127.0.0.1:8200"
).rstrip("/")

VAULT_TOKEN = os.getenv("VAULT_TOKEN", "").strip()

KEY_NAME = os.getenv(
    "VAULT_KEY_NAME", "edusecure-kek"
)


def request_local_vault(method, endpoint, *, timeout, payload=None):
    if not VAULT_TOKEN:
        raise RuntimeError("Chua cau hinh VAULT_TOKEN.")

    # Chi cho phep HTTP trong moi truong local
    if VAULT_ADDR != "http://127.0.0.1:8200":
        raise RuntimeError(
            "Vault phai chay tren localhost trong lab."
        )

    # Never forward the application token to a proxy or redirect target.
    with requests.Session() as session:
        session.trust_env = False
        response = session.request(
            method, f"{VAULT_ADDR}/v1/{endpoint}",
            headers={"X-Vault-Token": VAULT_TOKEN},
            json=payload, timeout=timeout, allow_redirects=False,
        )
    if 300 <= response.status_code < 400:
        raise requests.HTTPError("Unexpected Vault redirect.", response=response)
    response.raise_for_status()
    return response


def vault_request(endpoint, payload):
    """Goi Vault Transit API."""
    try:
        response = request_local_vault("POST", endpoint, payload=payload, timeout=10)
        return response.json()["data"]

    except requests.exceptions.HTTPError as error:
        status = error.response.status_code
        raise RuntimeError(
            f"Vault tra ve HTTP {status}. "
            "Kiem tra token, policy hoac trang thai Vault."
        ) from None

    except requests.exceptions.RequestException:
        raise RuntimeError(
            "Khong ket noi duoc Vault Server."
        ) from None


def create_dek():
    """Tao DEK AES-256 va nhan ban da duoc boc."""

    result = vault_request(
        f"transit/datakey/plaintext/{KEY_NAME}",
        {"bits": 256}
    )

    dek = base64.b64decode(
        result["plaintext"],
        validate=True
    )

    if len(dek) != 32:
        raise ValueError("DEK phai co do dai 32 bytes.")

    wrapped_dek = result["ciphertext"]

    return dek, wrapped_dek


def unwrap_dek(wrapped_dek):
    """Khoi phuc DEK thong qua Vault."""

    result = vault_request(
        f"transit/decrypt/{KEY_NAME}",
        {"ciphertext": wrapped_dek}
    )

    dek = base64.b64decode(
        result["plaintext"],
        validate=True
    )

    if len(dek) != 32:
        raise ValueError("DEK khong hop le.")

    return dek


def encrypt_field(aes, mssv, field, value):
    """Ma hoa truong du lieu bang AES-GCM."""

    # Moi lan ma hoa su dung nonce ngau nhien moi
    nonce = os.urandom(12)

    # Rang buoc ban ma voi MSSV va ten truong
    aad = f"EduSecure|{mssv}|{field}".encode("utf-8")

    ciphertext = aes.encrypt(
        nonce,
        value.encode("utf-8"),
        aad
    )

    return ciphertext, nonce


def decrypt_field(aes, mssv, field, ciphertext, nonce):
    """Giai ma va xac thuc du lieu AES-GCM."""

    aad = f"EduSecure|{mssv}|{field}".encode("utf-8")

    plaintext = aes.decrypt(
        nonce,
        ciphertext,
        aad
    )

    return plaintext.decode("utf-8")


def encrypt_student(mssv, phone, address):
    """
    Ma hoa hai truong thong tin cua mot sinh vien.

    Moi ho so su dung mot DEK rieng.
    """

    dek, wrapped_dek = create_dek()
    aes = AESGCM(dek)

    phone_ciphertext, phone_nonce = encrypt_field(
        aes, mssv, "phone", phone
    )

    address_ciphertext, address_nonce = encrypt_field(
        aes, mssv, "address", address
    )

    return {
        "mssv": mssv,
        "phone_ciphertext": phone_ciphertext,
        "phone_nonce": phone_nonce,
        "address_ciphertext": address_ciphertext,
        "address_nonce": address_nonce,
        "wrapped_dek": wrapped_dek,
        "kek_name": KEY_NAME
    }


def decrypt_student(record):
    """Giai ma thong tin sinh vien tu ban ghi."""

    mssv = record["mssv"]

    if record["kek_name"] != KEY_NAME:
        raise ValueError("Ten khoa KEK khong khop.")

    dek = unwrap_dek(record["wrapped_dek"])
    aes = AESGCM(dek)

    try:
        phone = decrypt_field(
            aes,
            mssv,
            "phone",
            record["phone_ciphertext"],
            record["phone_nonce"]
        )

        address = decrypt_field(
            aes,
            mssv,
            "address",
            record["address_ciphertext"],
            record["address_nonce"]
        )

    except InvalidTag:
        raise ValueError(
            "Du lieu bi thay doi hoac xac thuc that bai."
        ) from None

    return {
        "mssv": mssv,
        "phone": phone,
        "address": address
    }


# ==========================================
# KIEM TRA MA HOA - GIAI MA
# ==========================================

if __name__ == "__main__":

    print("=" * 50)
    print(" EDUSECURE - KIEM TRA AES-256-GCM")
    print("=" * 50)

    # Chi su dung du lieu gia lap
    mssv = "SV_TEST_001"
    phone = "0901234567"
    address = "Dia chi sinh vien gia lap"

    try:
        encrypted = encrypt_student(
            mssv, phone, address
        )

        print("[OK] Tao DEK rieng cho ho so")
        print("[OK] Ma hoa so dien thoai")
        print("[OK] Ma hoa dia chi")
        print("[OK] DEK da duoc Vault bao ve")

        # Xac nhan ban ma khac van ban goc
        assert encrypted["phone_ciphertext"] != phone.encode()
        assert encrypted["address_ciphertext"] != address.encode()

        # Giai ma
        decrypted = decrypt_student(encrypted)

        assert decrypted["phone"] == phone
        assert decrypted["address"] == address

        print("[OK] Giai ma so dien thoai thanh cong")
        print("[OK] Giai ma dia chi thanh cong")
        print("[OK] Du lieu khoi phuc chinh xac")

        # Thu phat hien ban ma bi thay doi
        tampered = encrypted.copy()

        changed = bytearray(
            encrypted["phone_ciphertext"]
        )
        changed[0] ^= 1

        tampered["phone_ciphertext"] = bytes(changed)

        try:
            decrypt_student(tampered)
            raise AssertionError(
                "Khong phat hien du lieu bi thay doi."
            )
        except ValueError:
            print("[OK] Phat hien ban ma bi thay doi")

        print("=" * 50)
        print("KET QUA: MA HOA AES-256-GCM THANH CONG")
        print("Thuat toan: AES-256-GCM")
        print("Quan ly khoa: HashiCorp Vault")
        print("Khoa DEK khong duoc luu duoi dang ro")
        print("=" * 50)

    except Exception as error:
        print("KIEM TRA THAT BAI:", error)
        raise SystemExit(1)
