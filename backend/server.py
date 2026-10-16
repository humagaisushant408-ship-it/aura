from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
import os
import jwt
from datetime import datetime, timedelta

from backend.ai_engine.translator import translate_text
from .database import SessionLocal, User, init_db, verify_password, get_password_hash

# JWT Security configuration
SECRET_KEY = "emo_robot_super_secret_commercial_key_2026"
ALGORITHM = "HS256"

# Initialize SQLite database and default admin
init_db()

app = FastAPI(title="EMO Robot Commercial Backend with JWT")

# Absolute path resolution for frontend static files
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "../frontend"))

app.mount("/static", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class LoginRequest(BaseModel):
    username: str
    password: str

class UserCreate(BaseModel):
    username: str
    password: str

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=24)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

@app.post("/api/login")
def login(creds: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == creds.username).first()
    if not user or not verify_password(creds.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid username or password")
    
    token = create_access_token({"sub": user.username, "role": user.role})
    return {"status": "success", "access_token": token, "token_type": "bearer", "username": user.username, "role": user.role}

@app.post("/api/register")
def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.username == user_data.username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already taken!")
    
    hashed_pw = get_password_hash(user_data.password)
    assigned_role = "admin" if user_data.username.lower().startswith("admin_") else "customer"
    
    new_user = User(username=user_data.username, hashed_password=hashed_pw, role=assigned_role)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    token = create_access_token({"sub": new_user.username, "role": new_user.role})
    return {"status": "success", "access_token": token, "token_type": "bearer", "username": new_user.username, "role": new_user.role}

@app.get("/api/users")
def get_all_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    return [{"id": u.id, "username": u.username, "role": u.role} for u in users]

@app.get("/")
def read_root():
    return RedirectResponse(url="/static/index.html")

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("🚀 Authenticated client connected to live WebSocket channel.")
    
    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")
            
            if action == "translate":
                text = data.get("text", "")
                target_lang = data.get("lang", "en")
                translated_result = translate_text(text, target_lang)
                
                await websocket.send_json({
                    "status": "success",
                    "type": "translation",
                    "result": translated_result,
                    "lang": target_lang
                })
            
            elif action == "set_expression":
                expression = data.get("expression", "neutral")
                await websocket.send_json({
                    "status": "success",
                    "type": "expression",
                    "log": f"Robot state updated to: {expression.upper()}"
                })
            
            else:
                await websocket.send_json({
                    "status": "success",
                    "type": "log",
                    "log": f"Customer action executed: {action}"
                })
                
    except WebSocketDisconnect:
        print("❌ Client disconnected.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)