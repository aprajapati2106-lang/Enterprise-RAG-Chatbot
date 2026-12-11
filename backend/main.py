from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from document.document import document_router
from auth.auth import (
    get_current_user,
    hash_password,
    issue_token_pair,
    revoke_refresh_token,
    rotate_refresh_token,
    verify_password,
)
from chat.chat import router as chat_router
from config import CORS_ORIGINS
from database.database import UserDB, get_db
from database.schemas import LoginModel, RefreshTokenModel, RegisterModel, TokenOut, UserOut

app = FastAPI(title="Enterprise RAG AI Chatbot")
app.include_router(document_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)


@app.get("/")
def health():
    return {"status": "ok"}


@app.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterModel, db: Session = Depends(get_db)):
    if db.query(UserDB).filter(UserDB.username == data.username).first():
        raise HTTPException(status_code=409, detail="Username already exists")

    user = UserDB(
        first_name=data.first_name,
        last_name=data.last_name,
        username=data.username,
        email=data.email,
        password=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/login", response_model=TokenOut)
def login(data: LoginModel, db: Session = Depends(get_db)):
    user = db.query(UserDB).filter(UserDB.username == data.username).first()
    if user is None or not verify_password(data.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return issue_token_pair(db, user.id)


@app.post("/refresh", response_model=TokenOut)
def refresh(data: RefreshTokenModel, db: Session = Depends(get_db)):
    return rotate_refresh_token(db, data.refresh_token)


@app.post("/logout")
def logout(data: RefreshTokenModel, db: Session = Depends(get_db)):
    revoke_refresh_token(db, data.refresh_token)
    return {"message": "Logged out"}


@app.get("/me", response_model=UserOut)
def me(user: UserDB = Depends(get_current_user)):
    return user