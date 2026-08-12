from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, HttpUrl
from sqlalchemy.orm import Session

from datetime import datetime, timedelta

import string
import random

from database import SessionLocal, engine
from models import Base, URL


# --------------------------------
# FastAPI application
# --------------------------------

app = FastAPI()


# --------------------------------
# Templates
# --------------------------------

templates = Jinja2Templates(
    directory="templates"
)


# --------------------------------
# Create database tables
# --------------------------------

Base.metadata.create_all(bind=engine)


# --------------------------------
# Database connection
# --------------------------------

def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# --------------------------------
# Request model
# --------------------------------

class URLRequest(BaseModel):

    url: HttpUrl

    custom_code: str | None = None

    expires_in_days: int | None = None


# --------------------------------
# Home page
# --------------------------------

@app.get("/")
def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )


# --------------------------------
# Create short URL
# --------------------------------

@app.post("/shorten")
def shorten_url(
    data: URLRequest,
    request: Request,
    db: Session = Depends(get_db)
):

    # --------------------------------
    # Custom short code
    # --------------------------------

    if data.custom_code:

        custom_code = data.custom_code.strip()

        # Check length

        if len(custom_code) < 3 or len(custom_code) > 20:

            raise HTTPException(
                status_code=400,
                detail="Custom code must be between 3 and 20 characters."
            )

        # Allowed characters

        allowed = (
            string.ascii_letters
            + string.digits
            + "-_"
        )

        if not all(
            character in allowed
            for character in custom_code
        ):

            raise HTTPException(
                status_code=400,
                detail="Custom code can contain only letters, numbers, - and _."
            )

        # Check duplicate custom code

        existing_url = db.query(URL).filter(
            URL.short_code == custom_code
        ).first()

        if existing_url:

            raise HTTPException(
                status_code=409,
                detail="This custom code is already in use."
            )

        short_code = custom_code

    else:

        # --------------------------------
        # Generate random short code
        # --------------------------------

        characters = (
            string.ascii_letters
            + string.digits
        )

        while True:

            short_code = ''.join(
                random.choices(
                    characters,
                    k=6
                )
            )

            existing_url = db.query(URL).filter(
                URL.short_code == short_code
            ).first()

            if not existing_url:
                break


    # --------------------------------
    # Expiration
    # --------------------------------

    expires_at = None

    if data.expires_in_days is not None:

        if data.expires_in_days < 1:

            raise HTTPException(
                status_code=400,
                detail="Expiration must be at least 1 day."
            )

        expires_at = (
            datetime.utcnow()
            + timedelta(
                days=data.expires_in_days
            )
        )


    # --------------------------------
    # Save URL
    # --------------------------------

    new_url = URL(
        original_url=str(data.url),
        short_code=short_code,
        clicks=0,
        expires_at=expires_at
    )

    db.add(new_url)

    db.commit()

    db.refresh(new_url)


    # --------------------------------
    # Create correct URL
    # --------------------------------

    short_url = (
        str(request.base_url)
        + short_code
    )


    # --------------------------------
    # Return result
    # --------------------------------

    return {
        "short_url": short_url,
        "original_url": str(data.url),
        "short_code": short_code,
        "clicks": 0,
        "expires_at": expires_at
    }


# --------------------------------
# URL history
# --------------------------------

# IMPORTANT:
# This route must come BEFORE
# /{short_code}

@app.get("/api/history")
def get_history(
    request: Request,
    db: Session = Depends(get_db)
):

    urls = (
        db.query(URL)
        .order_by(URL.created_at.desc())
        .all()
    )

    return [

        {
            "id": url.id,

            "original_url":
                url.original_url,

            "short_url":
                str(request.base_url)
                + url.short_code,

            "short_code":
                url.short_code,

            "clicks":
                url.clicks,

            "created_at":
                url.created_at,

            "expires_at":
                url.expires_at
        }

        for url in urls
    ]


# --------------------------------
# Redirect short URL
# --------------------------------

@app.get("/{short_code}")
def redirect_url(
    short_code: str,
    db: Session = Depends(get_db)
):

    # Find URL in database

    url = (
        db.query(URL)
        .filter(
            URL.short_code == short_code
        )
        .first()
    )


    # --------------------------------
    # URL doesn't exist
    # --------------------------------

    if not url:

        raise HTTPException(
            status_code=404,
            detail="Short URL not found."
        )


    # --------------------------------
    # Check expiration
    # --------------------------------

    if (
        url.expires_at
        and datetime.utcnow() > url.expires_at
    ):

        raise HTTPException(
            status_code=410,
            detail="This short URL has expired."
        )


    # --------------------------------
    # Increase click count
    # --------------------------------

    url.clicks += 1

    db.commit()


    # --------------------------------
    # Redirect
    # --------------------------------

    return RedirectResponse(
        url=url.original_url,
        status_code=307
    )