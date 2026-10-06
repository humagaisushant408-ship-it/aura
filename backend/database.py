from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import bcrypt

SQLALCHEMY_DATABASE_URL = "sqlite:///./emo_robot.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    role = Column(String, default="customer") # "admin" or "customer"

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def init_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    # Create default admin user if none exists
    admin_user = db.query(User).filter(User.username == "Sushant").first()
    if not admin_user:
        hashed_pw = get_password_hash("change-me")
        admin = User(username="Sushant", hashed_password=hashed_pw, role="admin")
        db.add(admin)
        db.commit()
    db.close()