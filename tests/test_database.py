
from unittest.mock import Mock

import pytest
import database


# Cach ly cau hinh kiem thu khoi moi truong that
@pytest.fixture
def db_mock(monkeypatch):
    variables = [
        "DB_MODE",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
        "DB_SSLMODE",
        "DB_SSLROOTCERT",
        "SUPABASE_DB_HOST",
        "SUPABASE_DB_PORT",
        "SUPABASE_DB_NAME",
        "SUPABASE_DB_USER",
        "SUPABASE_DB_PASSWORD",
        "SUPABASE_DB_SSLROOTCERT",
    ]

    for name in variables:
        monkeypatch.delenv(name, raising=False)

    connection = Mock()
    monkeypatch.setattr(
        database.psycopg, "connect", connection
    )

    return connection


def configure_supabase(monkeypatch):
    monkeypatch.setenv("DB_MODE", "supabase")
    monkeypatch.setenv(
        "SUPABASE_DB_HOST", "db.example.invalid"
    )
    monkeypatch.setenv(
        "SUPABASE_DB_USER", "postgres.test"
    )
    monkeypatch.setenv(
        "SUPABASE_DB_PASSWORD", "test-only-password"
    )


# Test 1: Cau hinh PostgreSQL local
def test_local_database(db_mock):
    database.connect_db()

    config = db_mock.call_args.kwargs

    assert config["host"] == "127.0.0.1"
    assert config["port"] == 5432
    assert config["dbname"] == "edusecure_db"
    assert config["user"] == "edusecure_app"
    assert config["sslmode"] == "prefer"
    assert config["connect_timeout"] == 5

    db_mock.assert_called_once()


# Test 2: PostgreSQL tu xa phai su dung TLS
def test_remote_database_tls(db_mock, monkeypatch):
    monkeypatch.setenv(
        "DB_HOST", "db.example.invalid"
    )

    database.connect_db()

    config = db_mock.call_args.kwargs

    assert config["sslmode"] == "verify-full"
    assert config["gssencmode"] == "disable"


# Test 3: Cau hinh Supabase hop le
def test_supabase_configuration(
    db_mock, monkeypatch, tmp_path
):
    configure_supabase(monkeypatch)

    ca_file = tmp_path / "test-ca.crt"
    ca_file.write_text("Test CA placeholder")

    monkeypatch.setenv(
        "SUPABASE_DB_SSLROOTCERT", str(ca_file)
    )

    database.connect_db()

    config = db_mock.call_args.kwargs

    assert config["host"] == "db.example.invalid"
    assert config["port"] == 5432
    assert config["dbname"] == "postgres"
    assert config["user"] == "postgres.test"
    assert config["sslmode"] == "verify-full"
    assert config["gssencmode"] == "disable"
    assert config["sslrootcert"] == str(ca_file.resolve())


# Test 4: Tu choi DB_MODE khong hop le
def test_invalid_database_mode(db_mock, monkeypatch):
    monkeypatch.setenv("DB_MODE", "invalid")

    with pytest.raises(ValueError, match="DB_MODE"):
        database.connect_db()

    db_mock.assert_not_called()


# Test 5, 6, 7: Thieu thong tin Supabase
@pytest.mark.parametrize(
    "variable",
    [
        "SUPABASE_DB_HOST",
        "SUPABASE_DB_USER",
        "SUPABASE_DB_PASSWORD",
    ]
)
def test_missing_supabase_configuration(
    db_mock, monkeypatch, variable
):
    configure_supabase(monkeypatch)
    monkeypatch.delenv(variable)

    with pytest.raises(
        ValueError, match="SUPABASE_DB_HOST"
    ):
        database.connect_db()

    db_mock.assert_not_called()


# Test 8: Supabase thieu CA
def test_supabase_missing_ca(db_mock, monkeypatch):
    configure_supabase(monkeypatch)

    with pytest.raises(
        ValueError, match="SUPABASE_DB_SSLROOTCERT"
    ):
        database.connect_db()

    db_mock.assert_not_called()


# Test 9: Tep CA khong ton tai
def test_nonexistent_ca(
    db_mock, monkeypatch, tmp_path
):
    configure_supabase(monkeypatch)

    monkeypatch.setenv(
        "SUPABASE_DB_SSLROOTCERT",
        str(tmp_path / "missing-ca.crt")
    )

    with pytest.raises(
        ValueError, match="does not exist"
    ):
        database.connect_db()

    db_mock.assert_not_called()


# Test 10: Tu choi ket noi tu xa khong an toan
def test_reject_insecure_remote_connection(
    db_mock, monkeypatch
):
    monkeypatch.setenv(
        "DB_HOST", "db.example.invalid"
    )
    monkeypatch.setenv("DB_SSLMODE", "disable")

    with pytest.raises(
        ValueError, match="verify-full"
    ):
        database.connect_db()

    db_mock.assert_not_called()
