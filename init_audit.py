
import psycopg
from database import connect_db

# ==========================================
# EDUSECURE - SECURITY AUDIT LOG DATABASE
# ==========================================


def main():
    print("=" * 55)
    print(" EDUSECURE - KHOI TAO NHAT KY BAO MAT")
    print("=" * 55)

    with connect_db() as connection:
        with connection.cursor() as cursor:

            # Tao bang ghi nhat ky bao mat
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id BIGINT GENERATED ALWAYS
                        AS IDENTITY PRIMARY KEY,

                    username VARCHAR(50),

                    user_role VARCHAR(20),

                    action VARCHAR(50) NOT NULL,

                    outcome VARCHAR(20) NOT NULL
                        CHECK (
                            outcome IN (
                                'SUCCESS',
                                'FAILED',
                                'DENIED'
                            )
                        ),

                    record_id VARCHAR(30),

                    reason_code VARCHAR(60),

                    created_at TIMESTAMPTZ
                        NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Tang toc tim nhat ky theo thoi gian
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_audit_created_at
                ON audit_logs (created_at DESC);
            """)

            # Phuc vu kiem tra so lan dang nhap that bai
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_audit_login_attempts
                ON audit_logs (
                    username,
                    action,
                    outcome,
                    created_at DESC
                );
            """)

            cursor.execute("""
                SELECT COUNT(*)
                FROM audit_logs;
            """)

            total = cursor.fetchone()[0]

            print("[OK] Ket noi PostgreSQL thanh cong")
            print("[OK] Tao bang audit_logs thanh cong")
            print("[OK] Tao index nhat ky thanh cong")
            print("Database:", connection.info.dbname)
            print("Bang: audit_logs")
            print("So nhat ky hien tai:", total)

    print("=" * 55)
    print("KHOI TAO AUDIT LOG THANH CONG")
    print("=" * 55)


if __name__ == "__main__":
    try:
        main()

    except psycopg.Error:
        print(
            "LOI: Khong the khoi tao bang audit_logs. "
            "Kiem tra PostgreSQL va quyen tai khoan."
        )
        raise SystemExit(1)
