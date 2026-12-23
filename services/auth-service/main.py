"""
EMO Robot — Auth Service (microservice)
----------------------------------------
Owns user accounts, roles, authentication and JWT issuance.

Roles:
    customer  default for every new account (sign-up can never create an admin)
    admin     can list accounts and change roles from the dashboard's Admin tab

The first admin is created on startup from EMO_ADMIN_USER / EMO_ADMIN_PASSWORD
when the database has no admin yet. Admin checks always read the role from the
database, so a demoted admin loses access immediately, even with an old token.

Endpoints:
    GET   /health
    POST  /login                    -> issue JWT
    POST  /register                 -> create a customer account + issue JWT
    GET   /me                       -> current user (needs Bearer token)
    GET   /users                    -> list accounts            (admin only)
    PATCH /users/{id}/role {role}   -> make admin / customer    (admin only)

Run locally:  python main.py   (port 8001, from this directory)
"""
import os
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

import bcrypt
import jwt
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

# --- Config (env-driven so the same image works locally and in Docker) -------
SECRET_KEY = os.getenv("EMO_SECRET_KEY", "emo_robot_super_secret_commercial_key_2026")
ALGORITHM = "HS256"
TOKEN_TTL_HOURS = int(os.getenv("EMO_TOKEN_TTL_HOURS", "24"))
ADMIN_USER = os.getenv("EMO_ADMIN_USER", "Sushant")
# No default password: without EMO_ADMIN_PASSWORD a random one is made and printed once.
ADMIN_PASSWORD = os.getenv("EMO_ADMIN_PASSWORD") or ""
ADMIN_PASSWORD_GENERATED = not ADMIN_PASSWORD
if ADMIN_PASSWORD_GENERATED:
    ADMIN_PASSWORD = secrets.token_urlsafe(12)
ROLES = ("admin", "customer")
# Default to the repo-root DB regardless of the directory the service starts in.
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_DEFAULT_DB = "sqlite:///" + os.path.join(_REPO_ROOT, "emo_robot.db").replace("\\", "/")


def database_url() -> str:
    """EMO_DB_URL wins; else Postgres when POSTGRES_HOST is set (Docker);
    else the repo-root SQLite file (running without Docker)."""
    if os.getenv("EMO_DB_URL"):
        return os.environ["EMO_DB_URL"]
    if os.getenv("POSTGRES_HOST"):
        user = quote_plus(os.getenv("POSTGRES_USER", "emo"))
        password = quote_plus(os.getenv("POSTGRES_PASSWORD", ""))
        host, port = os.environ["POSTGRES_HOST"], os.getenv("POSTGRES_PORT", "5432")
        name = os.getenv("POSTGRES_DB", "emo")
        return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"
    return _DEFAULT_DB


DATABASE_URL = database_url()

# --- Database ----------------------------------------------------------------
_sqlite = DATABASE_URL.startswith("sqlite")
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if _sqlite else {},  # SQLite-only option
    pool_pre_ping=not _sqlite,  # survive Postgres restarts
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    role = Column(String, default="customer")  # "admin" or "customer"


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def init_db() -> None:
    """Create tables and make sure at least one admin exists."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).filter(User.role == "admin").first():
            return
        user = db.query(User).filter(User.username == ADMIN_USER).first()
        if user:  # existing account becomes the first admin; password untouched
            user.role = "admin"
            print(f"[auth] No admin found: promoted existing user '{ADMIN_USER}' to admin.")
        else:
            db.add(User(username=ADMIN_USER, hashed_password=get_password_hash(ADMIN_PASSWORD),
                        role="admin"))
            print(f"[auth] Created first admin '{ADMIN_USER}'.")
            if ADMIN_PASSWORD_GENERATED:
                print(f"[auth] EMO_ADMIN_PASSWORD is not set. One-time admin password: {ADMIN_PASSWORD}")
                print("[auth] Set EMO_ADMIN_PASSWORD in .env to choose your own.")
        db.commit()
    finally:
        db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def public(user: User) -> dict:
    return {"id": user.id, "username": user.username, "role": user.role}


# --- Auth dependencies -------------------------------------------------------
def current_user(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in required.")
    try:
        payload = jwt.decode(authorization.split(" ", 1)[1], SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Your session expired. Please sign in again.")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid sign-in token.")
    user = db.query(User).filter(User.username == payload.get("sub")).first()
    if user is None:
        raise HTTPException(status_code=401, detail="This account no longer exists.")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":  # role read from the database, not the token
        raise HTTPException(status_code=403, detail="Admins only.")
    return user


# --- Schemas -----------------------------------------------------------------
class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str
    password: str


class RoleChange(BaseModel):
    role: str


# --- App ---------------------------------------------------------------------
app = FastAPI(title="EMO Auth Service")
init_db()


def create_access_token(user: User) -> str:
    return jwt.encode({
        "sub": user.username, "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_TTL_HOURS),
    }, SECRET_KEY, algorithm=ALGORITHM)


def session_response(user: User) -> dict:
    return {"status": "success", "access_token": create_access_token(user),
            "token_type": "bearer", "username": user.username, "role": user.role}


@app.get("/health")
def health():
    return {"service": "auth", "status": "ok"}


@app.post("/login")
def login(creds: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == creds.username.strip()).first()
    if not user or not verify_password(creds.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid username or password")
    return session_response(user)


@app.post("/register")
def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    username = user_data.username.strip()
    if not 3 <= len(username) <= 32:
        raise HTTPException(status_code=400, detail="Username must be 3 to 32 characters.")
    if len(user_data.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=400, detail="Username already taken!")
    new_user = User(username=username, hashed_password=get_password_hash(user_data.password),
                    role="customer")  # admins are promoted by another admin, never self-made
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return session_response(new_user)


@app.get("/me")
def me(user: User = Depends(current_user)):
    return public(user)


@app.get("/users")
def get_all_users(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [public(u) for u in db.query(User).order_by(User.id).all()]


@app.patch("/users/{user_id}/role")
def change_role(user_id: int, change: RoleChange,
                admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if change.role not in ROLES:
        raise HTTPException(status_code=400, detail=f"Role must be one of: {', '.join(ROLES)}.")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == admin.id and change.role != "admin":
        raise HTTPException(status_code=400,
                            detail="You can't remove your own admin role. Ask another admin.")
    if target.role == "admin" and change.role != "admin" and \
            db.query(User).filter(User.role == "admin").count() <= 1:
        raise HTTPException(status_code=400, detail="There must always be at least one admin.")
    target.role = change.role
    db.commit()
    print(f"[auth] {admin.username} set {target.username} -> {change.role}")
    return public(target)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8001")))
