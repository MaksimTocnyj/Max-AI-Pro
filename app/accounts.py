"""Email/password accounts and signed bearer sessions for Max AI clients."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import uuid
from fastapi import HTTPException
from . import config, store

EMAIL_RE = re.compile(r"^[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,63}$")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _password_hash(password: str, salt: bytes) -> str:
    return _b64(hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=64))


def _issue_token(account_id: str, email: str) -> str:
    if len(config.AUTH_SECRET) < 32:
        raise HTTPException(status_code=503, detail="Account authentication is not configured")
    now = int(time.time())
    payload = _b64(json.dumps({"sub": account_id, "email": email, "iat": now,
                               "exp": now + config.AUTH_TOKEN_TTL_SECONDS},
                              separators=(",", ":")).encode())
    signature = _b64(hmac.new(config.AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
    return payload + "." + signature


def verify_token(token: str) -> dict:
    if len(config.AUTH_SECRET) < 32:
        raise HTTPException(status_code=503, detail="Account authentication is not configured")
    try:
        payload, signature = token.split(".", 1)
        expected = _b64(hmac.new(config.AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        data = json.loads(_unb64(payload))
        if int(data["exp"]) < int(time.time()):
            raise ValueError("expired")
        return {"id": str(data["sub"]), "email": str(data["email"])}
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired account session")


def register(email: str, password: str) -> dict:
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    if len(password) < 10 or len(password) > 128:
        raise HTTPException(status_code=422, detail="Password must be 10–128 characters")
    salt = secrets.token_bytes(16)
    account_id = str(uuid.uuid4())
    password_hash = _password_hash(password, salt)
    try:
        with store.connect() as c:
            c.execute("INSERT INTO accounts(id,email,password_hash,password_salt) VALUES(?,?,?,?)",
                      (account_id, email, password_hash, _b64(salt)))
    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            raise HTTPException(status_code=409, detail="An account with this email already exists")
        raise
    return {"access_token": _issue_token(account_id, email), "token_type": "bearer",
            "expires_in": config.AUTH_TOKEN_TTL_SECONDS,
            "user": {"id": account_id, "email": email, "email_verified": False}}


def login(email: str, password: str) -> dict:
    email = email.strip().lower()
    now = int(time.time())
    with store.connect() as c:
        row = c.execute("SELECT id,email,password_hash,password_salt FROM accounts WHERE email=?",
                        (email,)).fetchone()
        attempt = c.execute("SELECT attempts,window_started FROM auth_attempts WHERE email=?",
                            (email,)).fetchone()
        if attempt and now - int(attempt["window_started"]) < 900 and int(attempt["attempts"]) >= 10:
            raise HTTPException(status_code=429, detail="Too many login attempts. Try again in 15 minutes.")
        if not row:
            salt = b"max-ai-invalid-user"
            _password_hash(password[:128], salt)
            ok = False
        else:
            ok = hmac.compare_digest(_password_hash(password, _unb64(row["password_salt"])),
                                     row["password_hash"])
        if not ok:
            if attempt and now - int(attempt["window_started"]) < 900:
                c.execute("UPDATE auth_attempts SET attempts=attempts+1 WHERE email=?", (email,))
            else:
                c.execute("INSERT INTO auth_attempts(email,attempts,window_started) VALUES(?,?,?) "
                          "ON CONFLICT(email) DO UPDATE SET attempts=1,window_started=excluded.window_started",
                          (email, 1, now))
            c.commit()
            raise HTTPException(status_code=401, detail="Incorrect email or password")
        c.execute("DELETE FROM auth_attempts WHERE email=?", (email,))
    return {"access_token": _issue_token(row["id"], row["email"]), "token_type": "bearer",
            "expires_in": config.AUTH_TOKEN_TTL_SECONDS,
            "user": {"id": row["id"], "email": row["email"], "email_verified": False}}
