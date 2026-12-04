from datetime import timedelta
import os
from pathlib import Path
import secrets

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env", interpolate=False)

DB_PATH = os.getenv("NETPULSE_DB_PATH", "netpulse.db")

JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_TTL = timedelta(minutes=30)
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(48)
if len(JWT_SECRET_KEY.encode()) < 32:
    raise ValueError("JWT_SECRET_KEY must be at least 32 bytes")

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
if "*" in CORS_ORIGINS:
    raise ValueError("CORS_ORIGINS must contain explicit frontend origins")
