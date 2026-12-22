import os
import secrets
import socket
import subprocess
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from app.store import Store

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def cluster(tmp_path_factory):
    if os.getenv("WA_TEST_DATABASE_URL"):
        yield os.environ["WA_TEST_DATABASE_URL"]
        return
    binaries = ROOT / ".pgtools/node_modules/@embedded-postgres/windows-x64/native/bin"
    if not (binaries / "initdb.exe").exists():
        pytest.skip(
            "Set WA_TEST_DATABASE_URL to a disposable local PostgreSQL admin database"
        )
    tmp = tmp_path_factory.mktemp("whatsapp")
    pw = secrets.token_hex(20)
    (tmp / "pw").write_text(pw)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    data = tmp / "data"
    subprocess.run(
        [
            binaries / "initdb.exe",
            "-D",
            data,
            "-U",
            "postgres",
            "-A",
            "scram-sha-256",
            "--pwfile",
            tmp / "pw",
            "-E",
            "UTF8",
            "--locale=C",
        ],
        check=True,
    )
    ctl = [binaries / "pg_ctl.exe", "-D", data, "-w"]
    subprocess.run(
        [*ctl, "-l", tmp / "pg.log", "-o", f"-h 127.0.0.1 -p {port}", "start"],
        check=True,
    )
    try:
        yield f"postgresql://postgres:{pw}@127.0.0.1:{port}/postgres"
    finally:
        subprocess.run([*ctl, "stop", "-m", "fast"], check=True)


@pytest.fixture
def db(cluster):
    name = "wa_test_" + uuid.uuid4().hex
    with psycopg.connect(cluster, autocommit=True) as admin:
        admin.execute("CREATE DATABASE " + name + " TEMPLATE template0")
        try:
            store = Store(make_conninfo(cluster, dbname=name))
            with store.tx() as c:
                c.execute(
                    (ROOT / "migrations/001_whatsapp.sql").read_text(encoding="utf8")
                )
            yield store
        finally:
            admin.execute("DROP DATABASE " + name)
