"""
EMO Robot — Auth Service (microservice)
----------------------------------------
Owns user accounts, authentication and JWT issuance.

Decomposed from backend/server.py (login/register/users) + backend/database.py.
Runs as an independent container. No imports from the old monolith.

Endpoints:
    GET  /health
    POST /login      -> issue JWT
    POST /register   -> create user + issue JWT
    GET  /users      -> list users

Run locally:  uvicorn main:app --port 8001   (from this directory)
"""
import os
from datetime import datetime, timedelta

import jwt
import bcrypt
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# --- Config (env-driven so the same image works locally and in Docker) -------
SECRET_KEY = os.getenv("EMO_SECRET_KEY", "emo_robot_super_secret_commercial_key_2026")
ALGORITHM = "HS256"
TOKEN_TTL_HOURS = int(os.getenv("EMO_TOKEN_TTL_HOURS", "24"))
# Default to the repo-root DB regardless of the directory the service starts in.
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_DEFAULT_DB = "sqlite:///" + os.path.join(_REPO_ROOT, "emo_robot.db").replace("\\", "/")
DATABASE_URL = os.getenv("EMO_DB_URL", _DEFAULT_DB)

# --- Database ----------------------------------------------------------------
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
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
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == "Sushant").first():
            db.add(User(
                username="Sushant",
                hashed_password=get_password_hash("change-me"),
                role="admin",
            ))
            db.commit()
    finally:
        db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- Schemas -----------------------------------------------------------------
class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str
    password: str


# --- App ---------------------------------------------------------------------
app = FastAPI(title="EMO Auth Service")
init_db()


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    to_encode.update({"exp": datetime.utcnow() + timedelta(hours=TOKEN_TTL_HOURS)})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


@app.get("/health")
def health():
    return {"service": "auth", "status": "ok"}


@app.post("/login")
def login(creds: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == creds.username).first()
    if not user or not verify_password(creds.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid username or password")
    token = create_access_token({"sub": user.username, "role": user.role})
    return {
        "status": "success", "access_token": token, "token_type": "bearer",
        "username": user.username, "role": user.role,
    }


@app.post("/register")
def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == user_data.username).first():
        raise HTTPException(status_code=400, detail="Username already taken!")
    role = "admin" if user_data.username.lower().startswith("admin_") else "customer"
    new_user = User(
        username=user_data.username,
        hashed_password=get_password_hash(user_data.password),
        role=role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    token = create_access_token({"sub": new_user.username, "role": new_user.role})
    return {
        "status": "success", "access_token": token, "token_type": "bearer",
        "username": new_user.username, "role": new_user.role,
    }


@app.get("/users")
def get_all_users(db: Session = Depends(get_db)):
    return [{"id": u.id, "username": u.username, "role": u.role}
            for u in db.query(User).all()]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8001")))
