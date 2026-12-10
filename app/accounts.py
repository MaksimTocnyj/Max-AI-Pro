"""Email/password accounts with optional email verification and signed sessions."""
import base64, hashlib, hmac, json, re, secrets, time, uuid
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
    with store.connect() as c:
        row = c.execute("SELECT token_version FROM accounts WHERE id=?", (account_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Account not found")
    payload = _b64(json.dumps({"sub": account_id, "email": email, "ver": int(row["token_version"]), "iat": now,
                               "exp": now + config.AUTH_TOKEN_TTL_SECONDS}, separators=(",", ":")).encode())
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
        with store.connect() as c:
            row = c.execute("SELECT email,email_verified,token_version,display_name FROM accounts WHERE id=?", (str(data["sub"]),)).fetchone()
        if (not row or row["email"].lower() != str(data["email"]).lower()
                or int(data.get("ver", -1)) != int(row["token_version"])):
            raise ValueError("account not found or inactive")
        return {"id": str(data["sub"]), "email": row["email"], "email_verified": bool(row["email_verified"]), "display_name": row["display_name"]}
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid, expired, or unverified account session")


def register(email: str, password: str) -> dict:
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Введите корректный адрес электронной почты")
    if len(password) < 10 or len(password) > 128:
        raise HTTPException(status_code=422, detail="Пароль должен содержать от 10 до 128 символов")
    salt = secrets.token_bytes(16)
    account_id = str(uuid.uuid4())
    password_hash = _password_hash(password, salt)
    try:
        with store.connect() as c:
            c.execute("INSERT INTO accounts(id,email,password_hash,password_salt,email_verified) VALUES(?,?,?,?,0)",
                      (account_id, email, password_hash, _b64(salt)))
    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            raise HTTPException(status_code=409, detail="Аккаунт с таким email уже существует. Попробуйте войти или запросить письмо повторно.")
        raise
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    with store.connect() as c:
        c.execute("INSERT INTO email_verification_tokens(token_hash,account_id,expires_at) VALUES(?,?,?)",
                  (digest, account_id, int(time.time()) + 86400))
    return {"user": {"id": account_id, "email": email, "email_verified": False}, "verification_token": raw}


def resend_verification(email: str):
    email = email.strip().lower()
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    with store.connect() as c:
        row = c.execute("SELECT id,email_verified FROM accounts WHERE email=?", (email,)).fetchone()
        if not row or row["email_verified"]:
            return None
        c.execute("DELETE FROM email_verification_tokens WHERE account_id=?", (row["id"],))
        c.execute("INSERT INTO email_verification_tokens(token_hash,account_id,expires_at) VALUES(?,?,?)",
                  (digest, row["id"], int(time.time()) + 86400))
    return raw


def issue_session(account_id: str, email: str) -> dict:
    with store.connect() as conn:
        row = conn.execute("SELECT email_verified,display_name FROM accounts WHERE id=?", (account_id,)).fetchone()
    return {"access_token": _issue_token(account_id, email), "token_type": "bearer",
            "expires_in": config.AUTH_TOKEN_TTL_SECONDS,
            "user": {"id": account_id, "email": email, "email_verified": bool(row["email_verified"]),
                     "display_name": row["display_name"]}}


def verify_email(raw_token: str) -> dict:
    digest = hashlib.sha256(raw_token.encode()).hexdigest()
    now = int(time.time())
    with store.connect() as c:
        row = c.execute("""SELECT t.account_id,a.email,a.display_name FROM email_verification_tokens t
                           JOIN accounts a ON a.id=t.account_id
                           WHERE t.token_hash=? AND t.used_at IS NULL AND t.expires_at>=?""",
                        (digest, now)).fetchone()
        if not row:
            raise HTTPException(status_code=400, detail="Ссылка подтверждения недействительна или устарела")
        c.execute("UPDATE accounts SET email_verified=1 WHERE id=?", (row["account_id"],))
        c.execute("UPDATE email_verification_tokens SET used_at=? WHERE token_hash=?", (now, digest))
        c.execute("DELETE FROM email_verification_tokens WHERE account_id=? AND token_hash<>?",
                  (row["account_id"], digest))
    return {"access_token": _issue_token(row["account_id"], row["email"]), "token_type": "bearer",
            "expires_in": config.AUTH_TOKEN_TTL_SECONDS,
            "user": {"id": row["account_id"], "email": row["email"], "email_verified": True,
                     "display_name": row["display_name"]}}


def login(email: str, password: str) -> dict:
    email = email.strip().lower()
    now = int(time.time())
    with store.connect() as c:
        row = c.execute("SELECT id,email,password_hash,password_salt,email_verified,display_name FROM accounts WHERE email=?",
                        (email,)).fetchone()
        attempt = c.execute("SELECT attempts,window_started FROM auth_attempts WHERE email=?", (email,)).fetchone()
        if attempt and now - int(attempt["window_started"]) < 900 and int(attempt["attempts"]) >= 10:
            raise HTTPException(status_code=429, detail="Слишком много попыток. Попробуйте через 15 минут.")
        if not row:
            _password_hash(password[:128], b"max-ai-invalid-user")
            ok = False
        else:
            ok = hmac.compare_digest(_password_hash(password, _unb64(row["password_salt"])), row["password_hash"])
        if not ok:
            if attempt and now - int(attempt["window_started"]) < 900:
                c.execute("UPDATE auth_attempts SET attempts=attempts+1 WHERE email=?", (email,))
            else:
                c.execute("INSERT INTO auth_attempts(email,attempts,window_started) VALUES(?,?,?) "
                          "ON CONFLICT(email) DO UPDATE SET attempts=1,window_started=excluded.window_started",
                          (email, 1, now))
            c.commit()
            raise HTTPException(status_code=401, detail="Неверная почта или пароль")
        c.execute("DELETE FROM auth_attempts WHERE email=?", (email,))
    return {"access_token": _issue_token(row["id"], row["email"]), "token_type": "bearer",
            "expires_in": config.AUTH_TOKEN_TTL_SECONDS,
            "user": {"id": row["id"], "email": row["email"], "email_verified": bool(row["email_verified"]),
                     "display_name": row["display_name"]}}



def change_password(account_id: str, current_password: str, new_password: str) -> None:
    """Change an account password after verifying the current credential."""
    if len(new_password) < 10 or len(new_password) > 128:
        raise HTTPException(status_code=422, detail="Новый пароль должен содержать от 10 до 128 символов")
    with store.connect() as c:
        row = c.execute(
            "SELECT password_hash,password_salt FROM accounts WHERE id=?",
            (account_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Аккаунт не найден")
        candidate = _password_hash(current_password[:128], _unb64(row["password_salt"]))
        if not hmac.compare_digest(candidate, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Текущий пароль указан неверно")
        salt = secrets.token_bytes(16)
        c.execute(
            "UPDATE accounts SET password_hash=?,password_salt=?,token_version=token_version+1 WHERE id=?",
            (_password_hash(new_password, salt), _b64(salt), account_id),
        )
        # One-time verification links must not survive a credential change.
        c.execute("DELETE FROM email_verification_tokens WHERE account_id=?", (account_id,))



def update_profile(account_id: str, display_name: str) -> dict:
    name = " ".join(display_name.split())
    if len(name) > 60:
        raise HTTPException(status_code=422, detail="Имя должно быть не длиннее 60 символов")
    with store.connect() as c:
        c.execute("UPDATE accounts SET display_name=? WHERE id=?", (name, account_id))
        row = c.execute("SELECT id,email,email_verified,display_name FROM accounts WHERE id=?", (account_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Аккаунт не найден")
    return {"id": row["id"], "email": row["email"], "email_verified": bool(row["email_verified"]),
            "display_name": row["display_name"]}


def create_password_reset(email: str):
    email = email.strip().lower()
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    with store.connect() as c:
        row = c.execute("SELECT id,email_verified FROM accounts WHERE email=?", (email,)).fetchone()
        if not row:
            return None
        c.execute("DELETE FROM password_reset_tokens WHERE account_id=?", (row["id"],))
        c.execute("INSERT INTO password_reset_tokens(token_hash,account_id,expires_at) VALUES(?,?,?)",
                  (digest, row["id"], int(time.time()) + 3600))
    return raw


def reset_password(raw_token: str, new_password: str) -> dict:
    if len(new_password) < 10 or len(new_password) > 128:
        raise HTTPException(status_code=422, detail="Пароль должен содержать от 10 до 128 символов")
    digest = hashlib.sha256(raw_token.encode()).hexdigest()
    now = int(time.time())
    with store.connect() as c:
        row = c.execute("SELECT account_id FROM password_reset_tokens WHERE token_hash=? AND used_at IS NULL AND expires_at>=?",
                        (digest, now)).fetchone()
        if not row:
            raise HTTPException(status_code=400, detail="Ссылка сброса пароля недействительна или устарела")
        salt = secrets.token_bytes(16)
        c.execute("UPDATE accounts SET password_hash=?,password_salt=?,token_version=token_version+1 WHERE id=?",
                  (_password_hash(new_password, salt), _b64(salt), row["account_id"]))
        c.execute("UPDATE password_reset_tokens SET used_at=? WHERE token_hash=?", (now, digest))
        c.execute("DELETE FROM password_reset_tokens WHERE account_id=? AND token_hash<>?", (row["account_id"], digest))
        c.execute("DELETE FROM email_verification_tokens WHERE account_id=?", (row["account_id"],))
        account = c.execute("SELECT id,email FROM accounts WHERE id=?", (row["account_id"],)).fetchone()
    return {"id": account["id"], "email": account["email"]}
