import getpass

import psycopg
from database import connect_db
from argon2 import PasswordHasher


hasher = PasswordHasher()


def input_password(username):
    while True:
        print(f"\nTao mat khau cho: {username}")

        password = getpass.getpass(
            "Nhap mat khau (it nhat 12 ky tu): "
        )

        if len(password) < 12:
            print("Mat khau phai co it nhat 12 ky tu.")
            continue

        confirmation = getpass.getpass(
            "Nhap lai mat khau: "
        )

        if password != confirmation:
            print("Hai mat khau khong trung khop.")
            continue

        return password


def main():
    print("=" * 50)
    print(" EDUSECURE - THIET LAP TAI KHOAN")
    print("=" * 50)

    with connect_db() as connection:
        with connection.cursor() as cursor:

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS app_users (
                    id BIGINT GENERATED ALWAYS
                        AS IDENTITY PRIMARY KEY,

                    username VARCHAR(50)
                        NOT NULL UNIQUE,

                    password_hash TEXT NOT NULL,

                    role VARCHAR(20) NOT NULL
                        CHECK (role IN ('admin', 'viewer')),

                    is_active BOOLEAN
                        NOT NULL DEFAULT TRUE,

                    created_at TIMESTAMPTZ
                        NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)

            print("[OK] Da tao bang app_users")

            accounts = [
                ("admin_demo", "admin"),
                ("viewer_demo", "viewer")
            ]

            for username, role in accounts:
                cursor.execute(
                    """
                    SELECT 1
                    FROM app_users
                    WHERE username = %s
                    """,
                    (username,)
                )

                if cursor.fetchone():
                    print(
                        f"[OK] Tai khoan {username} da ton tai."
                    )
                    continue

                password = input_password(username)
                password_hash = hasher.hash(password)
                del password

                cursor.execute(
                    """
                    INSERT INTO app_users (
                        username,
                        password_hash,
                        role
                    )
                    VALUES (%s, %s, %s)
                    """,
                    (username, password_hash, role)
                )

                print(
                    f"[OK] Da tao tai khoan {username}"
                )

            cursor.execute(
                "SELECT COUNT(*) FROM app_users"
            )
            total = cursor.fetchone()[0]

    print("=" * 50)
    print("THIET LAP TAI KHOAN THANH CONG")
    print("Tong so tai khoan:", total)
    print("Mat khau duoc bam bang Argon2id")
    print("=" * 50)


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error:
        print("LOI: Khong the truy cap PostgreSQL.")
        raise SystemExit(1)
