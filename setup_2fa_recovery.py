"""EduSecure - Create one-time 2FA recovery codes for admin_demo.

Run once after enrolling the admin account with setup_2fa.py.
The plaintext recovery codes are shown once; only SHA-256 hashes are stored.
"""

from getpass import getpass
from hashlib import sha256
import secrets

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from database import connect_db

USERNAME = "admin_demo"
RECOVERY_CODE_COUNT = 8


def code_hash(code: str) -> str:
    normalized = code.replace("-", "").replace(" ", "").upper()
    message = f"EduSecure/MFA-RECOVERY/v1|{USERNAME}|{normalized}"
    return sha256(message.encode("utf-8")).hexdigest()


def create_codes():
    print("=" * 60)
    print(" EDUSECURE - TAO MA KHOI PHUC GOOGLE AUTHENTICATOR")
    print("=" * 60)
    print("Tai khoan:", USERNAME)
    print("Moi ma chi duoc su dung 1 lan.")
    print("Khong chia se ma, khong chup anh gui len mang.")
    print("-" * 60)

    password = getpass("Nhap mat khau EduSecure cua admin_demo: ")

    with connect_db() as connection:
        with connection.cursor() as cursor:
            # Recheck the password on the account being enrolled.
            cursor.execute(
                """
                SELECT password_hash, role, is_active, totp_enabled
                FROM public.app_users
                WHERE username = %s
                """,
                (USERNAME,),
            )
            account = cursor.fetchone()
            if not account or account[1] != "admin" or not account[2] or not account[3]:
                raise RuntimeError("admin_demo chua lien ket 2FA hoac khong hoat dong.")

            try:
                verified = PasswordHasher().verify(account[0], password)
            except (VerificationError, InvalidHashError):
                verified = False
            finally:
                del password

            if not verified:
                raise RuntimeError("Mat khau Admin khong dung. Khong tao ma khoi phuc.")

            # A stable record of codes, generated exactly once. No overwrite.
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS public.mfa_recovery_codes (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    username VARCHAR(50) NOT NULL
                        REFERENCES public.app_users(username) ON DELETE CASCADE,
                    code_hash CHAR(64) NOT NULL UNIQUE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    used_at TIMESTAMPTZ
                )
                """
            )
            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_mfa_recovery_unused
                ON public.mfa_recovery_codes (username)
                WHERE used_at IS NULL
                """
            )
            cursor.execute(
                "SELECT COUNT(*) FROM public.mfa_recovery_codes WHERE username = %s",
                (USERNAME,),
            )
            if cursor.fetchone()[0] > 0:
                raise RuntimeError(
                    "Da co ma khoi phuc. Khong tao lai de tranh vo hieu hoa ma cu."
                )

            recovery_codes = []
            for _ in range(RECOVERY_CODE_COUNT):
                raw = secrets.token_hex(16).upper()  # 128 random bits
                readable = "-".join(raw[i:i + 8] for i in range(0, 32, 8))
                cursor.execute(
                    """
                    INSERT INTO public.mfa_recovery_codes (username, code_hash)
                    VALUES (%s, %s)
                    """,
                    (USERNAME, code_hash(readable)),
                )
                recovery_codes.append(readable)

            cursor.execute(
                """
                INSERT INTO public.audit_logs
                    (username, user_role, action, outcome, reason_code)
                VALUES (%s, 'admin', 'MFA_RECOVERY_SETUP', 'SUCCESS', 'EIGHT_CODES_CREATED')
                """,
                (USERNAME,),
            )
    # Prints only after the database transaction committed successfully.
    print("\n[OK] Da luu 8 ma khoi phuc duoi dang SHA-256 trong PostgreSQL.")
    print("================ 8 MA KHOI PHUC (CHI HIEN 1 LAN) ================")
    for index, recovery_code in enumerate(recovery_codes, start=1):
        print(f"  {index}. {recovery_code}")
    print("================================================================")
    print("Hay chep 8 ma ra giay hoac luu trong trinh quan ly mat khau an toan.")
    print("KHONG gui cac ma nay cho ChatGPT va KHONG luu vao thu muc ma nguon.")
    print("[OK] Co the dung ma khoi phuc tai buoc xac minh 2FA.")


if __name__ == "__main__":
    try:
        create_codes()
    except (psycopg.Error, RuntimeError, ValueError) as error:
        print("[LOI]", error)
        raise SystemExit(1)
