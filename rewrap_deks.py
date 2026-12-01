from collections import Counter
import re

import psycopg
from database import connect_db


from crypto_service import vault_request, KEY_NAME


# ==========================================
# EDUSECURE - REWRAP DEK
# KEK VERSION 1 -> VERSION 2
# ==========================================

TARGET_VERSION = 2


def get_key_version(wrapped_dek):
    """Doc phien ban KEK tu prefix vault:vN."""

    if not isinstance(wrapped_dek, str):
        raise ValueError("Wrapped DEK khong hop le.")

    match = re.match(
        r"^vault:v([1-9][0-9]*):",
        wrapped_dek
    )

    if not match:
        raise ValueError(
            "Khong xac dinh duoc phien ban KEK."
        )

    return int(match.group(1))


def main():
    print("=" * 55)
    print(" EDUSECURE - REWRAP DATA ENCRYPTION KEYS")
    print("=" * 55)

    print("Vault key:", KEY_NAME)
    print("Target KEK version:", TARGET_VERSION)

    if KEY_NAME != "edusecure-kek":
        raise RuntimeError(
            "Ten khoa KEK khong khop du an."
        )

    updated = 0
    skipped = 0

    # Toan bo thay doi nam trong mot transaction
    with connect_db() as connection:
        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT
                    mssv,
                    wrapped_dek,
                    kek_name,
                    phone_ciphertext,
                    phone_nonce,
                    address_ciphertext,
                    address_nonce
                FROM public.students
                ORDER BY mssv
                FOR UPDATE
            """)

            rows = cursor.fetchall()
            total = len(rows)

            # Luu cac truong ban ma de kiem tra
            # chung khong bi thay doi sau Rewrap
            original_data = {
                row[0]: (
                    row[3],
                    row[4],
                    row[5],
                    row[6]
                )
                for row in rows
            }

            versions = Counter()

            for row in rows:
                mssv, wrapped_dek, kek_name = row[:3]

                if kek_name != KEY_NAME:
                    raise RuntimeError(
                        f"Ho so {mssv} su dung KEK khac."
                    )

                version = get_key_version(wrapped_dek)
                versions[version] += 1

                if version > TARGET_VERSION:
                    raise RuntimeError(
                        "Da co DEK dung phien ban moi hon "
                        "Version 2. Dung chuong trinh de kiem tra."
                    )

            print("Tong so ho so:", total)

            for version in sorted(versions):
                print(
                    f"DEK duoc boc bang Version {version}: "
                    f"{versions[version]}"
                )

            if total == 0:
                print("Khong co ho so can xu ly.")
                return

            need_update = sum(
                count
                for version, count in versions.items()
                if version < TARGET_VERSION
            )

            print("So ho so can Rewrap:", need_update)

            if need_update == 0:
                print(
                    "[OK] Tat ca DEK da dung Version 2."
                )
                return

            print("-" * 55)
            print(
                "Chuong trinh chi cap nhat wrapped_dek."
            )
            print(
                "Ban ma dien thoai va dia chi giu nguyen."
            )

            confirmation = input(
                "Nhap REWRAP de xac nhan: "
            )

            if confirmation != "REWRAP":
                print("Da huy thao tac.")
                return

            print("-" * 55)

            for row in rows:
                mssv, old_wrapped_dek, _ = row[:3]

                old_version = get_key_version(
                    old_wrapped_dek
                )

                if old_version == TARGET_VERSION:
                    skipped += 1
                    continue

                # Vault boc lai DEK bang KEK moi nhat.
                # API rewrap khong tra ve DEK dang ro.
                result = vault_request(
                    f"transit/rewrap/{KEY_NAME}",
                    {
                        "ciphertext": old_wrapped_dek
                    }
                )

                new_wrapped_dek = result["ciphertext"]

                new_version = get_key_version(
                    new_wrapped_dek
                )

                if new_version != TARGET_VERSION:
                    raise RuntimeError(
                        "Vault khong tra ve KEK Version 2."
                    )

                # Chi thay doi cot wrapped_dek
                cursor.execute("""
                    UPDATE public.students
                    SET wrapped_dek = %s
                    WHERE mssv = %s
                      AND wrapped_dek = %s
                """, (
                    new_wrapped_dek,
                    mssv,
                    old_wrapped_dek
                ))

                if cursor.rowcount != 1:
                    raise RuntimeError(
                        "Cap nhat khong thanh cong: " + mssv
                    )

                updated += 1

                print(
                    f"[OK] {mssv}: "
                    f"Version {old_version} -> "
                    f"Version {new_version}"
                )

            # Kiem tra cac truong du lieu ma hoa
            # khong thay doi sau khi Rewrap
            cursor.execute("""
                SELECT
                    mssv,
                    phone_ciphertext,
                    phone_nonce,
                    address_ciphertext,
                    address_nonce
                FROM public.students
                ORDER BY mssv
            """)

            after_data = {
                row[0]: (
                    row[1],
                    row[2],
                    row[3],
                    row[4]
                )
                for row in cursor.fetchall()
            }

            if original_data != after_data:
                raise RuntimeError(
                    "Du lieu ma hoa bi thay doi. "
                    "Huy toan bo transaction."
                )

            print(
                "[OK] Ban ma va nonce khong thay doi."
            )

    # Ket thuc with: PostgreSQL commit thanh cong
    print("=" * 55)
    print("KET QUA: REWRAP THANH CONG")
    print("Da cap nhat:", updated)
    print("Da dung Version 2:", skipped)
    print("Target KEK version:", TARGET_VERSION)
    print("PostgreSQL: Da commit")
    print("AES-GCM ciphertext: Khong thay doi")
    print("DEK plaintext: Khong duoc xuat ra")
    print("=" * 55)


if __name__ == "__main__":
    try:
        main()

    except psycopg.Error:
        print(
            "LOI: PostgreSQL gap su co. "
            "Cac thay doi chua commit duoc rollback."
        )
        raise SystemExit(1)

    except (RuntimeError, ValueError, KeyError) as error:
        print("REWRAP THAT BAI:", error)
        print(
            "Cac thay doi PostgreSQL chua commit "
            "duoc rollback."
        )
        raise SystemExit(1)
