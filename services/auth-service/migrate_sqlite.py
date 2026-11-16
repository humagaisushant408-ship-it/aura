"""
One-time copy of user accounts from the old SQLite file (emo_robot.db) into the
database auth-service uses now (Postgres when running in Docker).

Copies id, username, hashed_password and role exactly, so everyone keeps their
current password. An account that already exists in the target (for example
the first admin auth-service creates from .env) takes the old password and
role. Meant to run once; running it again changes nothing.

Docker, development (the project folder is mounted at /app):
    docker compose exec auth-service python migrate_sqlite.py /app/emo_robot.db
    (Git Bash rewrites /app/... into a Windows path: prefix the command with
    MSYS_NO_PATHCONV=1, or run it from PowerShell.)

Docker, production (no project folder inside the container):
    docker compose -f docker-compose.prod.yml cp emo_robot.db auth-service:/tmp/emo_robot.db
    docker compose -f docker-compose.prod.yml exec auth-service python migrate_sqlite.py /tmp/emo_robot.db
"""
import sys

from sqlalchemy import create_engine, text

import main  # the target database: engine, User model; creates tables + first admin


def migrate(sqlite_path: str) -> None:
    source = create_engine(f"sqlite:///{sqlite_path}")
    with source.connect() as conn:
        rows = conn.execute(text(
            "SELECT id, username, hashed_password, role FROM users ORDER BY id")).all()
    print(f"Source: {sqlite_path} ({len(rows)} users)")
    print(f"Target: {main.engine.dialect.name} database")

    db = main.SessionLocal()
    copied = updated = skipped = 0
    try:
        for r in rows:
            existing = db.query(main.User).filter(main.User.username == r.username).first()
            if existing:
                # e.g. the first admin auth-service created from .env before this ran:
                # the old password and role win, so that person's login keeps working.
                if (existing.hashed_password, existing.role) == (r.hashed_password, r.role):
                    skipped += 1
                    print(f"  same  {r.username} (already up to date)")
                else:
                    existing.hashed_password, existing.role = r.hashed_password, r.role or "customer"
                    updated += 1
                    print(f"  update {r.username}: password and role taken from the old database")
                continue
            keep_id = db.get(main.User, r.id) is None  # keep the old id when it is free
            user = main.User(id=r.id if keep_id else None, username=r.username,
                             hashed_password=r.hashed_password, role=r.role or "customer")
            db.add(user)
            db.flush()
            copied += 1
            print(f"  copy  {r.username} ({user.role}) -> id {user.id}")
        db.commit()

        if main.engine.dialect.name == "postgresql":
            # Rows inserted with explicit ids don't move Postgres' id counter;
            # move it past the highest id so the next sign-up gets a fresh one.
            db.execute(text("SELECT setval(pg_get_serial_sequence('users', 'id'), "
                            "(SELECT COALESCE(MAX(id), 1) FROM users))"))
            db.commit()
    finally:
        db.close()
    print(f"Done: {copied} copied, {updated} updated, {skipped} already up to date.")


if __name__ == "__main__":
    migrate(sys.argv[1] if len(sys.argv) > 1 else "/app/emo_robot.db")
