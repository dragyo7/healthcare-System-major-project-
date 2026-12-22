"""
Back up a MySQL database and prove the backup restores (DEC-087).

    python scripts/db_backup.py backup --db rag_healthcare --out backups
    python scripts/db_backup.py verify backups/rag_healthcare_20261221T101500.sql

Scheduled, encrypted, off-site (DEC-100):
    python scripts/db_backup.py keygen D:/cdss_keys/backup.key        (once; keep the key OFF the backup disk)
    python scripts/db_backup.py backup --db rag_healthcare --key-file D:/cdss_keys/backup.key --copy-to "E:/OneDrive/cdss_backups" --keep 14
    python scripts/db_backup.py verify backups/rag_healthcare_<stamp>.sql.enc --key-file D:/cdss_keys/backup.key
With --key-file the plaintext dump is replaced by <dump>.sql.enc (Fernet: AES-128-CBC + HMAC-SHA256), so only the
encrypted file is kept or copied. --copy-to copies the encrypted dump and its .json to a second place (a synced
folder or network share). --keep N deletes all but the newest N backups of that database in --out.
scripts/register_backup_task.ps1 schedules the backup and its verify daily with Windows Task Scheduler.

Connection: DB_HOST (127.0.0.1), DB_PORT (3306), DB_USER from the environment; the password from MYSQL_PWD,
which the MySQL tools read themselves, so it never appears on a command line.

backup writes the dump (one consistent snapshot, --single-transaction), its SHA-256, and the row count of every
table at dump time. verify checks the hash, loads the dump into a throwaway MySQL server on its own port and
data folder, and compares every table's row count. It never writes to the server the backup came from.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

MYSQL_BIN = Path(os.environ.get("MYSQL_BIN", r"C:\Program Files\MySQL\MySQL Server 8.0\bin"))


def tool(name: str) -> str:
    exe = MYSQL_BIN / (name + (".exe" if os.name == "nt" else ""))
    return str(exe) if exe.exists() else name


def connection() -> list:
    return [f"--host={os.environ.get('DB_HOST', '127.0.0.1')}", f"--port={os.environ.get('DB_PORT', '3306')}",
            f"--user={os.environ['DB_USER']}"]


def row_counts(args: list, db: str) -> dict:
    """Exact COUNT(*) per base table (information_schema row counts are estimates)."""
    tables = subprocess.run([tool("mysql"), *args, "-N", "-B", "-e",
                             f"SELECT table_name FROM information_schema.tables WHERE table_schema='{db}' "
                             "AND table_type='BASE TABLE' ORDER BY table_name"],
                            check=True, capture_output=True, text=True).stdout.split()
    if not tables:
        return {}
    query = " UNION ALL ".join(f"SELECT '{t}', COUNT(*) FROM `{db}`.`{t}`" for t in tables)
    out = subprocess.run([tool("mysql"), *args, "-N", "-B", "-e", query], check=True, capture_output=True, text=True).stdout
    return {name: int(n) for name, n in (line.split("\t") for line in out.strip().splitlines())}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def encrypt(dump: Path, key_file: Path) -> Path:
    from cryptography.fernet import Fernet  # ponytail: whole file in memory, fine for a clinic-sized dump; stream it past ~1 GB
    enc = dump.with_suffix(".sql.enc")
    enc.write_bytes(Fernet(key_file.read_bytes().strip()).encrypt(dump.read_bytes()))
    dump.unlink()
    return enc


def decrypt(enc: Path, key_file: Path, into: Path) -> Path:
    from cryptography.fernet import Fernet
    plain = into / enc.name.removesuffix(".enc")
    plain.write_bytes(Fernet(key_file.read_bytes().strip()).decrypt(enc.read_bytes()))  # raises InvalidToken if tampered
    return plain


def prune(out: Path, db: str, keep: int) -> None:
    dumps = sorted(p for p in out.glob(f"{db}_*.sql*") if p.suffix in (".sql", ".enc"))
    for old in dumps[:-keep] if keep > 0 else []:
        old.unlink()
        old_meta = out / (old.name.split(".sql")[0] + ".json")
        old_meta.unlink(missing_ok=True)
        print(f"prune: removed {old.name}")


def backup(db: str, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    dump = out / f"{db}_{datetime.now().strftime('%Y%m%dT%H%M%S')}.sql"
    counts = row_counts(connection(), db)
    subprocess.run([tool("mysqldump"), *connection(), "--single-transaction", "--routines", "--triggers",
                    "--no-tablespaces", "--set-gtid-purged=OFF", "--databases", db, f"--result-file={dump}"], check=True)
    meta = {"database": db, "created": datetime.now().isoformat(timespec="seconds"), "sha256": sha256(dump),
            "row_counts": counts}
    dump.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"backup: {dump} ({dump.stat().st_size} bytes, {len(counts)} tables, {sum(counts.values())} rows)")
    return dump


def verify(dump: Path, port: int, key_file: Path = None) -> bool:
    meta = json.loads((dump.parent / (dump.name.split(".sql")[0] + ".json")).read_text(encoding="utf-8"))
    if dump.suffix == ".enc":
        if not key_file:
            print("verify: FAILED, an encrypted dump needs --key-file")
            return False
        tmp = Path(tempfile.mkdtemp(prefix="cdss_decrypt_"))
        try:
            return check(decrypt(dump, key_file, tmp), port, meta)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return check(dump, port, meta)


def check(dump: Path, port: int, meta: dict) -> bool:
    if sha256(dump) != meta["sha256"]:
        print("verify: FAILED, the dump does not match its recorded SHA-256")
        return False
    work = Path(tempfile.mkdtemp(prefix="cdss_restore_"))
    data = work / "data"
    server = None
    try:
        subprocess.run([tool("mysqld"), "--initialize-insecure", f"--datadir={data}"], check=True, capture_output=True)
        server = subprocess.Popen([tool("mysqld"), f"--datadir={data}", f"--port={port}", "--bind-address=127.0.0.1",
                                   "--mysqlx=OFF", f"--socket={work / 'mysql.sock'}", "--skip-log-bin"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        scratch = ["--host=127.0.0.1", f"--port={port}", "--user=root"]
        env = {k: v for k, v in os.environ.items() if k != "MYSQL_PWD"}  # the throwaway root has no password
        for _ in range(60):
            if subprocess.run([tool("mysqladmin"), *scratch, "ping"], capture_output=True, env=env).returncode == 0:
                break
            time.sleep(1)
        else:
            print("verify: FAILED, the throwaway server did not start")
            return False
        with open(dump, "rb") as f:
            subprocess.run([tool("mysql"), *scratch], stdin=f, check=True, env=env)
        os.environ.pop("MYSQL_PWD", None)
        restored = row_counts(scratch, meta["database"])
        diff = {t: (meta["row_counts"].get(t), restored.get(t)) for t in set(meta["row_counts"]) | set(restored)
                if meta["row_counts"].get(t) != restored.get(t)}
        if diff:
            print(f"verify: FAILED, row counts differ (at backup, restored): {diff}")
            return False
        print(f"verify: OK, {len(restored)} tables and {sum(restored.values())} rows restored on a throwaway server")
        return True
    finally:
        if server:
            subprocess.run([tool("mysqladmin"), "--host=127.0.0.1", f"--port={port}", "--user=root", "shutdown"],
                           capture_output=True, env={k: v for k, v in os.environ.items() if k != "MYSQL_PWD"})
            try:
                server.wait(timeout=60)
            except subprocess.TimeoutExpired:
                server.kill()
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--db", required=True)
    b.add_argument("--out", type=Path, default=Path("backups"))
    b.add_argument("--key-file", type=Path)
    b.add_argument("--copy-to", type=Path)
    b.add_argument("--keep", type=int, default=0)
    v = sub.add_parser("verify")
    v.add_argument("dump", type=Path)
    v.add_argument("--port", type=int, default=3307)
    v.add_argument("--key-file", type=Path)
    k = sub.add_parser("keygen")
    k.add_argument("key_file", type=Path)
    a = p.parse_args()
    if a.cmd == "keygen":
        from cryptography.fernet import Fernet
        if a.key_file.exists():
            sys.exit(f"keygen: {a.key_file} exists; refusing to overwrite a key that may protect existing backups")
        a.key_file.parent.mkdir(parents=True, exist_ok=True)
        a.key_file.write_bytes(Fernet.generate_key())
        print(f"keygen: wrote {a.key_file}. Keep a second copy somewhere safe: without it the backups cannot be read.")
    elif a.cmd == "backup":
        dump = backup(a.db, a.out)
        if a.key_file:
            dump = encrypt(dump, a.key_file)
            print(f"backup: encrypted to {dump.name}, plaintext removed")
        if a.copy_to:
            a.copy_to.mkdir(parents=True, exist_ok=True)
            meta = dump.parent / (dump.name.split(".sql")[0] + ".json")
            for f in (dump, meta):
                shutil.copy2(f, a.copy_to / f.name)
            print(f"backup: copied to {a.copy_to}")
        prune(a.out, a.db, a.keep)
    else:
        sys.exit(0 if verify(a.dump, a.port, a.key_file) else 1)
