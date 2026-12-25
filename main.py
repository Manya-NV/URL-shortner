
import os
import string
import secrets

from datetime import datetime, timedelta

from dotenv import load_dotenv
from itsdangerous import (
    URLSafeTimedSerializer,
    BadSignature,
    SignatureExpired
)

from fastapi import (
    FastAPI,
    Depends,
    Request,
    HTTPException,
    status
)
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from pydantic import BaseModel, HttpUrl, EmailStr, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import SessionLocal, engine
from models import Base, URL, User
from schemas import UserCreate, UserLogin, TokenResponse
from security import hash_password, verify_password, create_access_token
from auth import get_current_user


# Load environment variables
load_dotenv()

# Application setup
app = FastAPI()
templates = Jinja2Templates(directory="templates")

Base.metadata.create_all(bind=engine)


# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Request models
class URLRequest(BaseModel):
    url: HttpUrl
    custom_code: str | None = None
    expires_in_days: int | None = None


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


# Password reset configuration
def get_reset_serializer():
    secret = os.getenv("PASSWORD_RESET_SECRET")

    if not secret:
        raise RuntimeError(
            "PASSWORD_RESET_SECRET is missing from .env"
        )

    return URLSafeTimedSerializer(
        secret,
        salt="password-reset"
    )


# Home page
@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )


# User registration
@app.post("/register", status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, db: Session = Depends(get_db)):

    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    new_user = User(
        email=data.email,
        hashed_password=hash_password(data.password)
    )

    db.add(new_user)

    try:
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    return {"message": "Registration successful"}


# User login
@app.post("/login", response_model=TokenResponse)
def login(data: UserLogin, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.email == data.email
    ).first()

    if not user or not verify_password(
        data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# Request password reset
@app.post("/forgot-password")
def forgot_password(
    data: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db)
):

    user = db.query(User).filter(
        User.email == str(data.email)
    ).first()

    # Generic response for an unknown email
    if not user:
        return {
            "message": "If the account exists, a reset link can be generated."
        }

    serializer = get_reset_serializer()

    token = serializer.dumps({
        "user_id": user.id,
        "password_hash": user.hashed_password
    })

    reset_link = (
        f"{str(request.base_url).rstrip('/')}"
        f"/reset-password?token={token}"
    )

    return {
        "message": "Password reset link generated successfully.",
        "reset_link": reset_link
    }


# Display password reset page
@app.get("/reset-password")
def reset_password_page(
    request: Request,
    token: str
):

    return templates.TemplateResponse(
        request=request,
        name="reset_password.html",
        context={"token": token}
    )


# Reset password
@app.post("/reset-password")
def reset_password(
    data: PasswordResetConfirm,
    db: Session = Depends(get_db)
):

    serializer = get_reset_serializer()

    try:
        payload = serializer.loads(
            data.token,
            max_age=1800
        )

    except SignatureExpired:
        raise HTTPException(
            status_code=400,
            detail="Reset link has expired. Request a new one."
        )

    except BadSignature:
        raise HTTPException(
            status_code=400,
            detail="Invalid password reset link."
        )

    user = db.query(User).filter(
        User.id == payload.get("user_id")
    ).first()

    # Reject invalid or previously used links
    if (
        not user
        or payload.get("password_hash") != user.hashed_password
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid or already used reset link."
        )

    user.hashed_password = hash_password(
        data.new_password
    )

    db.commit()

    return {
        "message": "Password reset successfully. Please log in."
    }


# Get logged-in user profile
@app.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):

    return {
        "user_id": current_user.id,
        "email": current_user.email
    }


# Shorten URL
@app.post("/shorten")
def shorten_url(
    data: URLRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    original_url = str(data.url)

    if data.expires_in_days is not None:

        if data.expires_in_days not in [1, 7, 30]:
            raise HTTPException(
                status_code=400,
                detail="Expiration must be 1, 7, or 30 days"
            )

        expires_at = datetime.utcnow() + timedelta(
            days=data.expires_in_days
        )

    else:
        expires_at = None

    if data.custom_code:

        short_code = data.custom_code.strip()

        if not short_code or len(short_code) > 50:
            raise HTTPException(
                status_code=400,
                detail="Invalid custom short code"
            )

        existing = db.query(URL).filter(
            URL.short_code == short_code
        ).first()

        if existing:
            raise HTTPException(
                status_code=400,
                detail="Custom code already exists"
            )

    else:

        short_code = None

        for _ in range(10):

            candidate = "".join(
                secrets.choice(
                    string.ascii_letters + string.digits
                )
                for _ in range(6)
            )

            existing = db.query(URL).filter(
                URL.short_code == candidate
            ).first()

            if not existing:
                short_code = candidate
                break

        if not short_code:
            raise HTTPException(
                status_code=500,
                detail="Unable to generate short code"
            )

    new_url = URL(
        original_url=original_url,
        short_code=short_code,
        user_id=current_user.id,
        expires_at=expires_at
    )

    db.add(new_url)
    db.commit()
    db.refresh(new_url)

    short_url = str(request.base_url) + short_code

    return {
        "original_url": original_url,
        "short_code": short_code,
        "short_url": short_url,
        "expires_at": expires_at
    }


# Get logged-in user's URL history
@app.get("/api/history")
def get_history(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    urls = db.query(URL).filter(
        URL.user_id == current_user.id
    ).order_by(
        URL.id.desc()
    ).all()

    result = []

    for url in urls:

        result.append({
            "id": url.id,
            "original_url": url.original_url,
            "short_code": url.short_code,
            "short_url": str(request.base_url) + url.short_code,
            "clicks": url.clicks,
            "created_at": url.created_at,
            "expires_at": url.expires_at
        })

    return result


# Delete URL (only its owner can delete)
@app.delete("/api/urls/{url_id}")
def delete_url(
    url_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    url = db.query(URL).filter(
        URL.id == url_id,
        URL.user_id == current_user.id
    ).first()

    if not url:
        raise HTTPException(
            status_code=404,
            detail="URL not found"
        )

    db.delete(url)
    db.commit()

    return {
        "message": "URL deleted successfully"
    }


# Redirect short URL
@app.get("/{short_code}")
def redirect_url(
    short_code: str,
    db: Session = Depends(get_db)
):

    url = db.query(URL).filter(
        URL.short_code == short_code
    ).first()

    if not url:
        raise HTTPException(
            status_code=404,
            detail="Short URL not found"
        )

    if url.expires_at and url.expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=410,
            detail="This short URL has expired"
        )

    url.clicks += 1
    db.commit()

    return RedirectResponse(
        url=url.original_url,
        status_code=307
    )
