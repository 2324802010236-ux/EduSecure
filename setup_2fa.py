
from pathlib import Path
from getpass import getpass
from tempfile import gettempdir
import os
import re
import secrets

import psycopg
import pyotp
import qrcode
from database import connect_db
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes


USERNAME = "admin_demo"


def totp_encryption_key():
    session_secret = os.getenv("SESSION_SECRET", "")

    if len(session_secret) < 32:
        raise RuntimeError(
            "SESSION_SECRET trong .env chua hop le."
        )

    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"EduSecure/TOTP-secret-encryption/v1",
    ).derive(session_secret.encode("utf-8"))


def prepare_database():
    with connect_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                ALTER TABLE public.app_users
                  ADD COLUMN IF NOT EXISTS
                    totp_secret_ciphertext BYTEA,
                  ADD COLUMN IF NOT EXISTS
                    totp_nonce BYTEA,
                  ADD COLUMN IF NOT EXISTS
                    totp_enabled BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN IF NOT EXISTS
                    totp_last_step BIGINT;
            """)

            cursor.execute("""
                SELECT role, is_active, totp_enabled
                FROM public.app_users
                WHERE username = %s
            """, (USERNAME,))

            account = cursor.fetchone()

            if (
                not account
                or account[0] != "admin"
                or not account[1]
            ):
                raise RuntimeError(
                    "Khong tim thay admin_demo dang hoat dong."
                )

            if account[2]:
                raise RuntimeError(
                    "admin_demo da lien ket 2FA. "
                    "Khong ghi de khoa cu."
                )


def main():
    print("=" * 55)
    print(" EDUSECURE - LIEN KET GOOGLE AUTHENTICATOR")
    print("=" * 55)

    prepare_database()

    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret, digits=6, interval=30)

    uri = totp.provisioning_uri(
        name=USERNAME,
        issuer_name="EduSecure"
    )

    qr_path = (
        Path(gettempdir())
        / f"edusecure_2fa_{secrets.token_hex(8)}.png"
    )

    try:
        qrcode.make(uri).save(qr_path)

        print("1. Mo Google Authenticator tren dien thoai.")
        print("2. Chon them ma -> Quet ma QR.")
        print("3. Quet QR dang hien thi tren may tinh.")
        print("   File QR tam:", qr_path)

        if hasattr(os, "startfile"):
            try:
                os.startfile(str(qr_path))
            except OSError:
                print(
                    "Khong tu mo duoc anh. "
                    "Hay mo file QR bang File Explorer."
                )

        verified = False

        for attempt in range(1, 4):
            otp = getpass(
                f"Nhap OTP 6 so "
                f"(lan {attempt}/3): "
            ).strip()

            if (
                re.fullmatch(r"[0-9]{6}", otp)
                and totp.verify(otp, valid_window=1)
            ):
                verified = True
                break

            print(
                "[SAI] OTP khong hop le hoac het han."
            )

        if not verified:
            print(
                "[HUY] Chua luu 2FA. "
                "Co the chay lai script."
            )
            return

        key = totp_encryption_key()
        nonce = os.urandom(12)

        aad = (
            f"EduSecure|TOTP|{USERNAME}"
        ).encode("utf-8")

        encrypted_secret = AESGCM(key).encrypt(
            nonce,
            secret.encode("ascii"),
            aad
        )

        with connect_db() as connection:
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE public.app_users
                    SET
                        totp_secret_ciphertext = %s,
                        totp_nonce = %s,
                        totp_enabled = TRUE,
                        totp_last_step = NULL
                    WHERE username = %s
                      AND role = 'admin'
                      AND is_active = TRUE
                      AND totp_enabled = FALSE
                """, (
                    encrypted_secret,
                    nonce,
                    USERNAME
                ))

                if cursor.rowcount != 1:
                    raise RuntimeError(
                        "Khong the luu 2FA."
                    )

        print("[OK] Xac nhan OTP thanh cong.")
        print("[OK] Khoa TOTP da duoc ma hoa va luu.")
        print(
            "[OK] Admin da lien ket 2FA cho lan dang nhap tiep theo."
        )

    finally:
        try:
            qr_path.unlink(missing_ok=True)
            print("[OK] Da xoa file QR tam.")
        except OSError:
            print(
                "[CANH BAO] Hay dong anh "
                "va xoa file QR thu cong:"
            )
            print(qr_path)


if __name__ == "__main__":
    try:
        main()

    except (
        psycopg.Error,
        RuntimeError,
        OSError,
        ValueError
    ) as error:
        print("LOI:", error)
        raise SystemExit(1)
