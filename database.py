"""Shared PostgreSQL connection settings for the application and its CLI tools."""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().with_name(".env"))


def connect_db():
    mode = os.getenv("DB_MODE", "local").strip().lower()
    if mode not in {"local", "supabase"}:
        raise ValueError("DB_MODE must be local or supabase.")

    if mode == "local":
        host = os.getenv("DB_HOST", "127.0.0.1")
        name = os.getenv("DB_NAME", "edusecure_db")
        user = os.getenv("DB_USER", "edusecure_app")
        port = os.getenv("DB_PORT", "5432")
        password = os.getenv("DB_PASSWORD")
        remote = host.strip().lower() not in {"localhost", "127.0.0.1", "::1"}
        sslmode = os.getenv("DB_SSLMODE") or ("verify-full" if remote else "prefer")
        ca_file = os.getenv("DB_SSLROOTCERT")
    else:
        host = os.getenv("SUPABASE_DB_HOST", "").strip()
        name = os.getenv("SUPABASE_DB_NAME", "postgres")
        user = os.getenv("SUPABASE_DB_USER", "").strip()
        port = os.getenv("SUPABASE_DB_PORT", "5432")
        password = os.getenv("SUPABASE_DB_PASSWORD")
        if not host or not user or not password:
            raise ValueError("Set SUPABASE_DB_HOST, SUPABASE_DB_USER and SUPABASE_DB_PASSWORD.")
        remote = True
        sslmode = "verify-full"
        ca_file = os.getenv("SUPABASE_DB_SSLROOTCERT")
        if not ca_file:
            raise ValueError("Set SUPABASE_DB_SSLROOTCERT to the trusted CA file.")

    tls = {"sslmode": sslmode}
    if remote:
        if sslmode != "verify-full":
            raise ValueError("Remote PostgreSQL connections require sslmode=verify-full.")
        tls["gssencmode"] = "disable"  # Use TLS even with GSS encryption available.
    if ca_file:
        ca_path = Path(ca_file).expanduser()
        if not ca_path.is_file():
            raise ValueError("The configured PostgreSQL CA file does not exist.")
        tls["sslrootcert"] = str(ca_path.resolve())

    return psycopg.connect(
        host=host, port=int(port), dbname=name, user=user, password=password,
        connect_timeout=5, **tls,
    )
