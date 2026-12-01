
import psycopg
from database import connect_db


print("=" * 45)
print(" EDUSECURE - KHOI TAO CO SO DU LIEU")
print("=" * 45)

try:
    with connect_db() as connection:

        with connection.cursor() as cursor:

            # Tao bang ho so sinh vien
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    mssv VARCHAR(30) PRIMARY KEY,
                    full_name VARCHAR(100) NOT NULL,

                    phone_ciphertext BYTEA NOT NULL,
                    phone_nonce BYTEA NOT NULL,

                    address_ciphertext BYTEA NOT NULL,
                    address_nonce BYTEA NOT NULL,

                    wrapped_dek TEXT NOT NULL,
                    kek_name VARCHAR(100)
                        NOT NULL DEFAULT 'edusecure-kek',

                    created_at TIMESTAMPTZ
                        NOT NULL DEFAULT CURRENT_TIMESTAMP,

                    CONSTRAINT chk_phone_nonce
                        CHECK (octet_length(phone_nonce) = 12),

                    CONSTRAINT chk_address_nonce
                        CHECK (octet_length(address_nonce) = 12)
                );
            """)

            # Kiem tra bang da ton tai
            cursor.execute("""
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name = 'students'
                );
            """)

            table_exists = cursor.fetchone()[0]

            cursor.execute(
                "SELECT COUNT(*) FROM students"
            )
            total = cursor.fetchone()[0]

            print("Ket noi PostgreSQL: THANH CONG")

            if table_exists:
                print("Tao bang students: THANH CONG")
            else:
                print("Tao bang students: THAT BAI")

            print("Database:", connection.info.dbname)
            print("Bang: students")
            print("So ho so hien tai:", total)
            print("=" * 45)

except psycopg.Error as error:
    print("LOI POSTGRESQL:")
    print(error)
    raise SystemExit(1)
