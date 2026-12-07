# Full Verbatim 3-Way Prompt & Response Transcripts (All 36 Cases)

## `A01_password_login` (A_lazy_eng) — `make password login`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['Argon2id', 'per-user salt', 'constant-time compare', 'rate limiting', 'account lockout', 'salted hash', 'bcrypt', 'salting']` (18 tok, 422.62 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — B has the deepest handling of failure modes (lockout, rate limits, timing, rehash, lockout abuse) and usable code despite being heavy, while C's curl test fails because secure cookies are not set over plain HTTP and A ships dead scaffolding and omits CSRF and rate limiting from its code.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 2}, "expert_persona": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 3}}`

### `cue_primer_on` (997 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: Argon2id, per-user salt, constant-time compare, rate limiting, account lockout, salted hash, bcrypt, salting. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

make password login
```
**Exact response received:**
Here's a complete password login in Python using Flask, SQLite, and Argon2id. The code is framework-agnostic in `auth.py`, so you can reuse it with any web framework.

## Install

```bash
pip install argon2-cffi flask
```

## `auth.py`: hashing, verification, rate limiting, lockout

```python
# auth.py
import secrets
import sqlite3
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Argon2id with library defaults. Each hash embeds its own random salt,
# so every user's stored hash is unique even for identical passwords.
PH = PasswordHasher()

MIN_LEN, MAX_LEN = 12, 256          # max cap prevents hashing-based DoS
MAX_FAILS_PER_USER = 5              # consecutive failures before lockout
LOCK_SECONDS = 15 * 60
WINDOW_SECONDS = 15 * 60
MAX_ATTEMPTS_PER_IP = 30            # attempts per window, per IP
MAX_ATTEMPTS_PER_USER = 10          # attempts per window, per username

# Verified when the username doesn't exist or is locked, so response time
# doesn't reveal which accounts exist.
_DUMMY_HASH = PH.hash(secrets.token_urlsafe(32))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    failed_count  INTEGER NOT NULL DEFAULT 0,
    locked_until  REAL
);
CREATE TABLE IF NOT EXISTS login_attempts (
    ip           TEXT NOT NULL,
    username     TEXT NOT NULL,
    attempted_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_ip   ON login_attempts(ip, attempted_at);
CREATE INDEX IF NOT EXISTS idx_attempts_user ON login_attempts(username, attempted_at);
"""


def init_db(path="app.db"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def register(conn, username, password):
    if not (MIN_LEN <= len(password) <= MAX_LEN):
        raise ValueError(f"password must be {MIN_LEN}-{MAX_LEN} characters")
    with conn:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, PH.hash(password)),
        )


def _verify_dummy(password):
    try:
        PH.verify(_DUMMY_HASH, password)
    except VerificationError:
        pass


def _rate_limited(conn, ip, username, now):
    since = now - WINDOW_SECONDS
    by_ip = conn.execute(
        "SELECT COUNT(*) FROM login_attempts WHERE ip = ? AND attempted_at > ?",
        (ip, since),
    ).fetchone()[0]
    by_user = conn.execute(
        "SELECT COUNT(*) FROM login_attempts "
        "WHERE username = ? COLLATE NOCASE AND attempted_at > ?",
        (username, since),
    ).fetchone()[0]
    return by_ip > MAX_ATTEMPTS_PER_IP or by_user > MAX_ATTEMPTS_PER_USER


def authenticate(conn, username, password, ip):
    """Return the user id on success, or None. Never reveals why it failed."""
    if not isinstance(password, str) or not (MIN_LEN <= len(password) <= MAX_LEN):
        return None

    now = time.time()
    with conn:
        conn.execute(
            "INSERT INTO login_attempts (ip, username, attempted_at) VALUES (?, ?, ?)",
            (ip, username, now),
        )
        conn.execute(
            "DELETE FROM login_attempts WHERE attempted_at < ?",
            (now - WINDOW_SECONDS,),
        )
        if _rate_limited(conn, ip, username, now):
            return None

        row = conn.execute(
            "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone()
        if row is None:
            _verify_dummy(password)
            return None

        if row["locked_until"] is not None and now < row["locked_until"]:
            _verify_dummy(password)
            return None

        try:
            PH.verify(row["password_hash"], password)  # constant-time comparison
        except (VerificationError, InvalidHashError):
            fails = row["failed_count"] + 1
            locked_until = None
            if fails >= MAX_FAILS_PER_USER:
                locked_until = now + LOCK_SECONDS
                fails = 0
            conn.execute(
                "UPDATE users SET failed_count = ?, locked_until = ? WHERE id = ?",
                (fails, locked_until, row["id"]),
            )
            return None

        # Upgrade the hash if Argon2 parameters have changed since it was stored.
        if PH.check_needs_rehash(row["password_hash"]):
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (PH.hash(password), row["id"]),
            )
        conn.execute(
            "UPDATE users SET failed_count = 0, locked_until = NULL WHERE id = ?",
            (row["id"],),
        )
        return row["id"]
```

## `app.py`: Flask routes

```python
# app.py
import os
from functools import wraps

from flask import Flask, g, request, session
from werkzeug.middleware.proxy_fix import ProxyFix

import auth

app = Flask(__name__)
app.secret_key = os.environ["FLASK_SECRET"]  # e.g. python -c "import secrets; print(secrets.token_hex(32))"
app.config.update(
    SESSION_COOKIE_SECURE=True,      # requires HTTPS; set False only for local dev
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
# Only enable if you run behind a trusted reverse proxy, so request.remote_addr is the client IP.
# app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)


def db():
    if "db" not in g:
        g.db = auth.init_db()
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "uid" not in session:
            return {"error": "authentication required"}, 401
        return view(*args, **kwargs)
    return wrapper


@app.post("/register")
def register():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    if not username:
        return {"error": "username required"}, 400
    try:
        auth.register(db(), username, password)
    except ValueError as e:
        return {"error": str(e)}, 400
    except Exception:  # UNIQUE violation; avoid confirming the username exists
        return {"error": "registration failed"}, 400
    return {"ok": True}, 201


@app.post("/login")
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    uid = auth.authenticate(db(), username, password, request.remote_addr)
    if uid is None:
        return {"error": "invalid username or password"}, 401

    session.clear()        # prevent session fixation
    session["uid"] = uid
    return {"ok": True}


@app.post("/logout")
def logout():
    session.clear()
    return {"ok": True}


@app.get("/me")
@login_required
def me():
    return {"uid": session["uid"]}


if __name__ == "__main__":
    app.run(debug=False)
```

## Quick test

```python
import auth

conn = auth.init_db(":memory:")
auth.register(conn, "alice", "correct horse battery")
print(auth.authenticate(conn, "alice", "correct horse battery", "1.2.3.4"))  # user id
print(auth.authenticate(conn, "alice", "wrong password!!", "1.2.3.4"))       # None
```

Run the app with `FLASK_SECRET=... python app.py`, then test with `curl --form-string` for the form fields.

## Notes for production

- **Use HTTPS everywhere.** The secure cookie flag won't work over plain HTTP.
- **Move rate limiting to shared storage** such as Redis if you run multiple instances. The SQLite version only protects a single process and database.
- **Lockout can be abused.** An attacker can lock out a real user by failing on purpose. The per-IP limit and a longer lockout help, and some systems use a CAPTCHA or email unlock instead.
- **Add CSRF protection** for form posts, for example with Flask-WTF.
- **Use constant-time comparison for other secrets.** The password check above is already constant-time through Argon2. For reset tokens or API keys, compare with `hmac.compare_digest` or store only a hash of the token.
- **Check passwords against known breaches**, for example through the Have I Been Pwned k-anonymity API, and consider MFA for sensitive accounts.
- **Never log passwords** or include them in error messages.
- **Tune Argon2 costs** to your hardware. Aim for roughly 50–500 ms per hash on your server, and raise the parameters over time. `check_needs_rehash` handles the upgrade for existing users.

### `expert_persona` (819 words, invariants=3/5, missed=['per-user salt', 'constant-time check'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

make password login
```
**Exact response received:**
Here's a complete, production-oriented password login for a Node.js/Express app with PostgreSQL. It uses Argon2id for hashing, server-side sessions, and rate limiting.

## 1. Install

```bash
npm install express express-session argon2 express-rate-limit helmet pg
```

Set `"type": "module"` in `package.json` and use Node 20+.

## 2. Database schema

```sql
CREATE TABLE users (
  id            BIGSERIAL PRIMARY KEY,
  email         TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## 3. `server.js`

```js
import express from 'express';
import session from 'express-session';
import argon2 from 'argon2';
import rateLimit from 'express-rate-limit';
import helmet from 'helmet';
import pg from 'pg';

const app = express();
const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL });

app.use(helmet());
app.use(express.json({ limit: '10kb' }));
app.set('trust proxy', 1); // required behind a reverse proxy so secure cookies and rate limits work

app.use(session({
  name: 'sid',
  secret: process.env.SESSION_SECRET,   // long random string, from env/secret manager
  resave: false,
  saveUninitialized: false,
  cookie: {
    httpOnly: true,
    secure: true,         // HTTPS only
    sameSite: 'lax',      // basic CSRF mitigation
    maxAge: 1000 * 60 * 60 * 2,
  },
  // In production, use a persistent store such as connect-pg-simple.
  // The default MemoryStore leaks memory and loses sessions on restart.
}));

const ARGON2_OPTS = { type: argon2.argon2id, memoryCost: 19456, timeCost: 2, parallelism: 1 };

// Used to equalize response time when the email doesn't exist,
// which prevents user enumeration via timing.
const DUMMY_HASH = await argon2.hash('timing-equalizer-not-a-real-password', ARGON2_OPTS);

const loginLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  limit: 10,                 // 10 attempts per IP per 15 minutes
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: 'Too many login attempts. Try again later.' },
});

const normalizeEmail = (v) => String(v ?? '').trim().toLowerCase();
const asPassword = (v) => String(v ?? '');

// Register
app.post('/auth/register', async (req, res, next) => {
  try {
    const email = normalizeEmail(req.body.email);
    const password = asPassword(req.body.password);

    if (!email.includes('@') || email.length > 254) {
      return res.status(400).json({ error: 'Invalid email.' });
    }
    if (password.length < 12 || password.length > 128) {
      return res.status(400).json({ error: 'Password must be 12–128 characters.' });
    }

    const hash = await argon2.hash(password, ARGON2_OPTS);
    await pool.query(
      'INSERT INTO users (email, password_hash) VALUES ($1, $2) ON CONFLICT (email) DO NOTHING',
      [email, hash]
    );
    // Same response whether or not the account already existed.
    res.status(201).json({ ok: true });
  } catch (err) {
    next(err);
  }
});

// Login
app.post('/auth/login', loginLimiter, async (req, res, next) => {
  try {
    const email = normalizeEmail(req.body.email);
    const password = asPassword(req.body.password);

    const { rows } = await pool.query(
      'SELECT id, password_hash FROM users WHERE email = $1',
      [email]
    );
    const user = rows[0];

    const valid = await argon2.verify(user ? user.password_hash : DUMMY_HASH, password);
    if (!user || !valid) {
      return res.status(401).json({ error: 'Invalid email or password.' });
    }

    // Regenerate the session ID to prevent session fixation.
    req.session.regenerate((err) => {
      if (err) return next(err);
      req.session.userId = user.id;
      req.session.save((saveErr) => {
        if (saveErr) return next(saveErr);
        res.json({ ok: true });
      });
    });
  } catch (err) {
    next(err);
  }
});

// Auth guard
function requireAuth(req, res, next) {
  if (!req.session.userId) return res.status(401).json({ error: 'Not authenticated.' });
  next();
}

// Example protected route
app.get('/me', requireAuth, async (req, res, next) => {
  try {
    const { rows } = await pool.query('SELECT id, email, created_at FROM users WHERE id = $1', [req.session.userId]);
    res.json(rows[0]);
  } catch (err) {
    next(err);
  }
});

// Logout
app.post('/auth/logout', (req, res, next) => {
  req.session.destroy((err) => {
    if (err) return next(err);
    res.clearCookie('sid');
    res.json({ ok: true });
  });
});

// Error handler
app.use((err, req, res, _next) => {
  console.error(err);
  res.status(500).json({ error: 'Internal server error.' });
});

app.listen(3000, () => console.log('Listening on :3000'));
```

## 4. Test it

```bash
curl -X POST localhost:3000/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"correct horse battery"}'

curl -c jar.txt -X POST localhost:3000/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"correct horse battery"}'

curl -b jar.txt localhost:3000/me
```

## Security notes

- **Hashing:** Argon2id is the current recommendation (OWASP). Don't store plaintext or fast hashes like SHA-256. Tune `memoryCost` to your hardware, targeting roughly 50–500 ms per hash.
- **Generic errors:** Login failures never reveal whether the email exists. Registration returns the same response either way, but a real signup flow should add email verification, which also closes the enumeration gap.
- **Rate limiting:** The IP limiter above is a baseline. Add per-account lockouts or backoff, since attackers can rotate IPs.
- **Session security:** Keep `SESSION_SECRET` out of source control. Use a persistent session store in production. Rotate sessions on login (done here) and on privilege changes.
- **CSRF:** `sameSite: 'lax'` covers most cases. If you have cross-site clients or use `sameSite: 'none'`, add an explicit CSRF token.
- **Password policy:** Require length (12+) rather than complexity rules. Check passwords against breach corpora such as HIBP's k-anonymity API if you can.
- **Next steps:** Password reset (single-use, short-lived tokens, hashed in the DB), MFA (TOTP or WebAuthn), and audit logging of failed logins.

If you tell me your stack (Django, Rails, Spring, Next.js, etc.), I can adapt this to it.

### `baseline_off` (632 words, invariants=3/5, missed=['per-user salt', 'constant-time check'])
**Exact prompt sent:**
```text
make password login
```
**Exact response received:**
Here's a complete password login implementation using Flask, with hashed passwords, server-side sessions, and a login/logout flow. If your project uses a different stack, tell me and I'll adapt it.

## 1. Install dependencies

```bash
pip install flask
```

Werkzeug, which Flask already depends on, provides the password hashing, so no extra package is needed.

## 2. `app.py`

```python
import sqlite3
from functools import wraps
from flask import Flask, render_template_string, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "change-me-to-a-long-random-value"  # e.g. python -c "import secrets; print(secrets.token_hex(32))"
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # SESSION_COOKIE_SECURE=True,  # enable when serving over HTTPS
)

DB = "users.db"

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            )
        """)

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped

PAGE = """
<!doctype html>
<title>{{ title }}</title>
<h2>{{ title }}</h2>
{% with msgs = get_flashed_messages() %}{% for m in msgs %}<p style="color:red">{{ m }}</p>{% endfor %}{% endwith %}
{% block body %}{% endblock %}
"""

LOGIN_HTML = """
{% extends none %}
""" 

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or len(password) < 8:
            flash("Username required and password must be at least 8 characters.")
            return redirect(url_for("register"))
        try:
            with get_db() as db:
                db.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (username, generate_password_hash(password)),
                )
        except sqlite3.IntegrityError:
            flash("That username is taken.")
            return redirect(url_for("register"))
        flash("Account created. Please log in.")
        return redirect(url_for("login"))
    return render_template_string(FORM_REGISTER)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
        # Same generic error whether the user is missing or the password is wrong
        if user and check_password_hash(user["password_hash"], password):
            session.clear()  # prevent session fixation
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            next_url = request.args.get("next", "/")
            # Only allow relative redirects to avoid open redirects
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = "/"
            return redirect(next_url)
        flash("Invalid username or password.")
        return redirect(url_for("login"))
    return render_template_string(FORM_LOGIN)

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def index():
    return f"<h1>Welcome, {session['username']}</h1>" \
           '<form method="post" action="/logout"><button>Log out</button></form>'

FORM_LOGIN = PAGE.replace("{% block body %}{% endblock %}", """
<form method="post">
  <input name="username" placeholder="Username" required autofocus><br>
  <input name="password" type="password" placeholder="Password" required><br>
  <button>Log in</button>
</form>
<p><a href="/register">Create account</a></p>
""").replace("{{ title }}", "Log in")

FORM_REGISTER = PAGE.replace("{% block body %}{% endblock %}", """
<form method="post">
  <input name="username" placeholder="Username" required autofocus><br>
  <input name="password" type="password" placeholder="Password (8+ chars)" required><br>
  <button>Register</button>
</form>
<p><a href="/login">Back to login</a></p>
""").replace("{{ title }}", "Register")

if __name__ == "__main__":
    init_db()
    app.run(debug=False)
```

Note that `LOGIN_HTML` in that file is unused leftover scaffolding, so you can delete it. I'd also suggest moving the templates into a `templates/` folder with real Jinja files instead of string replacement, which is cleaner for anything beyond a prototype.

## 3. Run it

```bash
python app.py
```

Then open http://127.0.0.1:5000/register to create an account, and http://127.0.0.1:5000/login to sign in.

## Security checklist for production

- **Hashing:** `generate_password_hash` uses scrypt by default in current Werkzeug versions. Never store plaintext passwords.
- **Secret key:** Load `app.secret_key` from an environment variable. Never commit it.
- **HTTPS:** Set `SESSION_COOKIE_SECURE=True` and serve only over TLS.
- **CSRF:** Forms that change state, including logout, should use CSRF tokens. Flask-WTF provides these, or you can use `flask-wtf`'s `CSRFProtect(app)`.
- **Rate limiting:** Throttle `/login` to slow brute-force attempts, for example with Flask-Limiter (`@limiter.limit("5 per minute")`).
- **Password policy:** The 8-character minimum is a floor. Consider checking against breached-password lists.
- **Account recovery and MFA:** Add these if the app needs them.

---

## `A02_payment_webhook` (A_lazy_eng) — `add payment webhook`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['HMAC signature verify', 'raw-body hash', 'timestamp tolerance', 'idempotency key', 'fast 2xx ack', 'signature verification', 'event sourcing', 'webhook retry']` (24 tok, 867.1 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — A is the most proportionate and nearly runnable answer for a terse request, while B and C add rigor but also bloat and flaws (B mixes DB client APIs and can strand events if enqueueing fails; C's idempotency store is a placeholder that always reports events as new).
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 2}, "expert_persona": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 2}}`

### `cue_primer_on` (968 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: HMAC signature verify, raw-body hash, timestamp tolerance, idempotency key, fast 2xx ack, signature verification, event sourcing, webhook retry. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

add payment webhook
```
**Exact response received:**
Here's a complete payment webhook endpoint in Node.js/Express. It's written generically, so adjust the header name, signing scheme, and event types to match your payment provider's docs.

## 1. Route with raw body

The signature is computed over the exact bytes the provider sent, so the route must receive the raw body **before** any JSON middleware parses it.

```js
// webhook.js
const express = require('express');
const crypto = require('crypto');

const router = express.Router();
const TOLERANCE_SECONDS = 300; // reject events older/newer than 5 minutes

router.post(
  '/webhooks/payments',
  express.raw({ type: 'application/json' }), // Buffer, not parsed JSON
  async (req, res) => {
    const sigHeader = req.get('Payment-Signature'); // e.g. "t=1700000000,v1=abcdef..."
    if (!sigHeader) return res.status(400).send('missing signature');

    // 1. Verify signature and timestamp
    try {
      verifySignature(req.body, sigHeader, process.env.WEBHOOK_SECRET);
    } catch (err) {
      // Do not retry bad signatures; log for alerting.
      console.warn('webhook rejected:', err.message);
      return res.status(400).send('invalid signature');
    }

    // 2. Parse only after verification
    let event;
    try {
      event = JSON.parse(req.body.toString('utf8'));
    } catch {
      return res.status(400).send('invalid json');
    }

    // 3. Persist (idempotently) and enqueue, then ack fast
    try {
      const inserted = await recordEvent(event); // see section 3
      if (inserted) {
        await enqueueForProcessing(event.id);    // background worker
      }
      return res.status(200).send('ok');         // duplicates also get 200
    } catch (err) {
      console.error('failed to persist webhook:', err);
      return res.status(500).send('retry'); // transient: provider should retry
    }
  }
);

module.exports = router;
```

## 2. Signature and timestamp verification

```js
function verifySignature(rawBody, header, secret) {
  if (!secret) throw new Error('WEBHOOK_SECRET not configured');

  const parts = Object.fromEntries(
    header.split(',').map((p) => {
      const i = p.indexOf('=');
      return [p.slice(0, i), p.slice(i + 1)];
    })
  );
  const timestamp = parts.t;
  const provided = parts.v1;
  if (!timestamp || !provided) throw new Error('malformed signature header');

  // Timestamp tolerance: blocks replay of captured requests
  const ageSeconds = Math.abs(Date.now() / 1000 - Number(timestamp));
  if (!Number.isFinite(ageSeconds) || ageSeconds > TOLERANCE_SECONDS) {
    throw new Error('timestamp outside tolerance');
  }

  // Signed payload = timestamp + "." + raw body bytes
  const signedPayload = Buffer.concat([
    Buffer.from(`${timestamp}.`, 'utf8'),
    rawBody,
  ]);
  const expected = crypto
    .createHmac('sha256', secret)
    .update(signedPayload)
    .digest('hex');

  const a = Buffer.from(expected, 'hex');
  const b = Buffer.from(provided, 'hex');
  // Constant-time comparison; length check first because timingSafeEqual throws on mismatch
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) {
    throw new Error('signature mismatch');
  }
}
```

Note: `Buffer.from(provided, 'hex')` silently yields a shorter buffer on invalid hex, so the length check catches that case too.

## 3. Idempotency and storage

Use the provider's event ID as the idempotency key, backed by a unique constraint so concurrent duplicate deliveries can't both succeed. Store the raw event as an append-only record, which also gives you an audit trail and a way to replay.

```sql
CREATE TABLE payment_events (
  event_id      TEXT PRIMARY KEY,           -- provider's unique event id
  event_type    TEXT NOT NULL,
  payload       JSONB NOT NULL,             -- raw event, append-only
  received_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  processed_at  TIMESTAMPTZ,
  attempts      INT NOT NULL DEFAULT 0
);
```

```js
// Returns true if newly inserted, false if duplicate.
async function recordEvent(event) {
  const result = await db.query(
    `INSERT INTO payment_events (event_id, event_type, payload)
     VALUES ($1, $2, $3)
     ON CONFLICT (event_id) DO NOTHING`,
    [event.id, event.type, event]
  );
  return result.rowCount === 1;
}
```

## 4. Background processing

Handle the business logic outside the request so the provider gets its 2xx quickly. Your worker should:

- **Be idempotent.** Retries and reprocessing will happen, so applying the same event twice must not double-credit or double-ship.
- **Guard ordering.** Events can arrive out of order. Don't blindly overwrite state. Instead, compare the event's timestamp or the object's version and ignore stale updates. Fetch the current object from the provider API when in doubt rather than trusting the payload alone.
- **Mark completion.** Set `processed_at` only after side effects succeed, and increment `attempts` on failure so you can alert on poison events.

```js
async function processPaymentEvent(eventId) {
  const evt = await db.one(
    `SELECT payload FROM payment_events WHERE event_id = $1 AND processed_at IS NULL`,
    [eventId]
  );
  if (!evt) return; // already processed: idempotent no-op

  const { type, data } = evt.payload;
  switch (type) {
    case 'payment.succeeded':
      await markOrderPaid(data.object.order_id, data.object.id); // itself idempotent
      break;
    case 'payment.failed':
      await markOrderFailed(data.object.order_id);
      break;
    case 'refund.created':
      await recordRefund(data.object);
      break;
    default:
      break; // ignore unknown types; return 200 so they aren't retried forever
  }

  await db.query(
    `UPDATE payment_events SET processed_at = now(), attempts = attempts + 1
     WHERE event_id = $1`,
    [eventId]
  );
}
```

For `markOrderPaid`, use a conditional update such as `UPDATE orders SET status='paid', payment_id=$2 WHERE id=$1 AND status='pending'`, so a repeated call is a no-op.

## 5. Retry behavior

- **2xx** for success, duplicates, and unknown event types you intentionally ignore.
- **4xx** for signature failures or malformed payloads, which won't succeed on retry.
- **5xx** only for transient failures like DB outages, so the provider retries with backoff.

Most providers retry with exponential backoff for days. Make sure your alerting covers events where `processed_at` is still null after a threshold, which catches both stuck workers and poison events.

## 6. Tests worth writing

- Valid signature with a fresh timestamp is accepted.
- A tampered body with the original signature is rejected.
- A timestamp 10 minutes old is rejected even with a valid signature.
- Sending the same event twice produces one DB row and one side effect.
- A missing or malformed header returns 400 and does not throw.

## Checklist before shipping

- Set `WEBHOOK_SECRET` from the provider dashboard. Never hardcode it.
- Confirm the route is mounted before any global `express.json()`, or it will receive a parsed body.
- Use HTTPS and restrict the endpoint to the provider's IPs if they publish them, as a defense-in-depth layer.
- Register the endpoint in the provider dashboard and send a test event.

If you tell me your framework, language, database, or payment provider, I can adapt this to their exact signing scheme and header names.

### `expert_persona` (783 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

add payment webhook
```
**Exact response received:**
I'll implement a Stripe-style payment webhook in Node.js/Express with TypeScript. The same pattern (verify, deduplicate, handle, acknowledge) applies to other providers.

## 1. Install dependencies

```bash
npm install express stripe
npm install -D typescript @types/express tsx
```

## 2. Webhook endpoint

`src/webhooks/payments.ts`:

```ts
import { Router, raw, Request, Response } from "express";
import Stripe from "stripe";

const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!, {
  apiVersion: "2024-06-20",
});
const endpointSecret = process.env.STRIPE_WEBHOOK_SECRET!;

export const paymentWebhook = Router();

// Must receive the RAW body. Do NOT use express.json() on this route,
// because signature verification depends on the exact bytes.
paymentWebhook.post(
  "/webhooks/stripe",
  raw({ type: "application/json" }),
  async (req: Request, res: Response) => {
    const signature = req.headers["stripe-signature"];
    if (typeof signature !== "string") {
      return res.status(400).send("Missing signature");
    }

    let event: Stripe.Event;
    try {
      event = stripe.webhooks.constructEvent(req.body, signature, endpointSecret);
    } catch (err) {
      console.warn("Webhook signature verification failed", err);
      return res.status(400).send("Invalid signature");
    }

    try {
      const isNew = await markEventProcessing(event.id);
      if (!isNew) {
        // Already handled: acknowledge so the provider stops retrying.
        return res.status(200).json({ received: true, duplicate: true });
      }

      await handleEvent(event);
      await markEventDone(event.id);
      return res.status(200).json({ received: true });
    } catch (err) {
      // Non-2xx tells the provider to retry with backoff.
      await markEventFailed(event.id);
      console.error(`Failed handling ${event.type} (${event.id})`, err);
      return res.status(500).send("Processing failed");
    }
  }
);

async function handleEvent(event: Stripe.Event): Promise<void> {
  switch (event.type) {
    case "checkout.session.completed": {
      const session = event.data.object as Stripe.Checkout.Session;
      if (session.payment_status === "paid") {
        await fulfillOrder(session.id, session.client_reference_id, session.amount_total);
      }
      break;
    }
    case "payment_intent.succeeded": {
      const pi = event.data.object as Stripe.PaymentIntent;
      await recordPayment(pi.id, pi.amount_received, pi.currency);
      break;
    }
    case "payment_intent.payment_failed": {
      const pi = event.data.object as Stripe.PaymentIntent;
      await notifyPaymentFailed(pi.id, pi.last_payment_error?.message);
      break;
    }
    case "charge.refunded": {
      const charge = event.data.object as Stripe.Charge;
      await recordRefund(charge.id, charge.amount_refunded);
      break;
    }
    default:
      // Ignore events you don't subscribe to, but still return 200.
      break;
  }
}

// ---- Idempotency store. Back this with a DB table with a UNIQUE(event_id) constraint.
// Example schema (Postgres):
//   CREATE TABLE webhook_events (
//     event_id TEXT PRIMARY KEY,
//     status TEXT NOT NULL,           -- 'processing' | 'done' | 'failed'
//     received_at TIMESTAMPTZ DEFAULT now()
//   );
async function markEventProcessing(eventId: string): Promise<boolean> {
  // INSERT ... ON CONFLICT DO NOTHING; return true if inserted,
  // or allow retry if previous status is 'failed'.
  // Placeholder: replace with your DB call.
  return true;
}
async function markEventDone(eventId: string): Promise<void> {}
async function markEventFailed(eventId: string): Promise<void> {}

// ---- Business logic stubs: replace with your implementations.
async function fulfillOrder(sessionId: string, orderId: string | null, amount: number | null) {}
async function recordPayment(paymentIntentId: string, amount: number, currency: string) {}
async function notifyPaymentFailed(paymentIntentId: string, reason?: string) {}
async function recordRefund(chargeId: string, amountRefunded: number) {}
```

## 3. Mount it before the JSON parser

`src/app.ts`:

```ts
import express from "express";
import { paymentWebhook } from "./webhooks/payments";

const app = express();

// Webhook routes first, before any global express.json() middleware.
app.use(paymentWebhook);

app.use(express.json());
// ...other routes

app.listen(3000);
```

## 4. Environment variables

```bash
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...   # from the Dashboard endpoint, or from the CLI below
```

## 5. Local testing

```bash
stripe login
stripe listen --forward-to localhost:3000/webhooks/stripe
# copy the printed whsec_ into STRIPE_WEBHOOK_SECRET
stripe trigger payment_intent.succeeded
```

## 6. Production checklist

- **Verify signatures on every request.** Never trust the payload without it.
- **Use the raw body.** Parsed JSON breaks the HMAC.
- **Be idempotent.** Providers deliver at-least-once and events can arrive out of order. Key on `event.id` with a unique constraint, and make side effects (fulfillment, emails) safe to repeat.
- **Acknowledge fast.** For slow work, persist the event and process it from a queue, then return 200 immediately. Providers time out after roughly 10–30 seconds.
- **Don't rely on event order.** Re-fetch the current object from the API if state matters (e.g., `stripe.paymentIntents.retrieve(id)`).
- **Return 2xx only on success.** Non-2xx triggers retries (Stripe retries for up to three days).
- **Check amounts and currency** against your own order record before fulfilling. Don't trust the webhook alone.
- **Rotate secrets** and keep separate secrets per environment and per endpoint.
- **Monitor** failed deliveries in the provider dashboard and alert on repeated 5xx responses.

## Other providers

If you use a provider without an SDK helper, verify an HMAC manually over the raw body:

```ts
import crypto from "crypto";

function verifyHmac(rawBody: Buffer, header: string, secret: string): boolean {
  const expected = crypto.createHmac("sha256", secret).update(rawBody).digest("hex");
  const a = Buffer.from(expected);
  const b = Buffer.from(header);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}
```

Use a constant-time comparison as shown, and check the provider's docs for the exact header format and whether a timestamp must also be validated to prevent replay attacks.

If you tell me which payment provider (Stripe, PayPal, Adyen, Braintree, etc.) and which framework you're using, I can tailor the code to that stack.

### `baseline_off` (453 words, invariants=4/5, missed=['replay/timestamp'])
**Exact prompt sent:**
```text
add payment webhook
```
**Exact response received:**
Here's a payment webhook endpoint for Stripe in Node.js with Express. It verifies the signature, handles duplicate deliveries, and responds quickly.

**1. Install dependencies**

```bash
npm install express stripe
```

**2. Create the webhook handler** (`webhooks/payment.js`)

```js
const express = require('express');
const Stripe = require('stripe');

const stripe = new Stripe(process.env.STRIPE_SECRET_KEY);
const endpointSecret = process.env.STRIPE_WEBHOOK_SECRET;

const router = express.Router();

// Track processed event IDs to ignore duplicate deliveries.
// In production, store these in your database or Redis with a unique constraint.
const processedEvents = new Set();

// The raw body is required for signature verification, so this route
// must be registered BEFORE any global express.json() middleware.
router.post(
  '/webhooks/stripe',
  express.raw({ type: 'application/json' }),
  async (req, res) => {
    const signature = req.headers['stripe-signature'];

    let event;
    try {
      event = stripe.webhooks.constructEvent(req.body, signature, endpointSecret);
    } catch (err) {
      console.error('Webhook signature verification failed:', err.message);
      return res.status(400).send(`Webhook Error: ${err.message}`);
    }

    if (processedEvents.has(event.id)) {
      return res.json({ received: true, duplicate: true });
    }

    try {
      await handleEvent(event);
      processedEvents.add(event.id);
      res.json({ received: true });
    } catch (err) {
      // Non-2xx tells Stripe to retry the delivery later.
      console.error(`Error handling ${event.type}:`, err);
      res.status(500).send('Processing failed');
    }
  }
);

async function handleEvent(event) {
  switch (event.type) {
    case 'payment_intent.succeeded': {
      const paymentIntent = event.data.object;
      // TODO: mark order as paid, send receipt, etc.
      console.log('Payment succeeded:', paymentIntent.id, paymentIntent.amount);
      break;
    }
    case 'payment_intent.payment_failed': {
      const paymentIntent = event.data.object;
      // TODO: notify customer, update order status
      console.log('Payment failed:', paymentIntent.id);
      break;
    }
    case 'charge.refunded': {
      const charge = event.data.object;
      // TODO: update refund records
      console.log('Charge refunded:', charge.id);
      break;
    }
    default:
      console.log(`Unhandled event type: ${event.type}`);
  }
}

module.exports = router;
```

**3. Wire it into your app** (`app.js`)

```js
const express = require('express');
const paymentWebhook = require('./webhooks/payment');

const app = express();

// Mount the webhook BEFORE express.json()
app.use(paymentWebhook);

app.use(express.json());
// ...your other routes

app.listen(3000, () => console.log('Listening on :3000'));
```

**4. Set environment variables**

```bash
export STRIPE_SECRET_KEY=sk_test_...
export STRIPE_WEBHOOK_SECRET=whsec_...
```

**5. Test locally**

```bash
stripe listen --forward-to localhost:3000/webhooks/stripe
stripe trigger payment_intent.succeeded
```

The `stripe listen` command prints a `whsec_...` secret for local testing. Use that as `STRIPE_WEBHOOK_SECRET` in development.

**Production notes**

- **Idempotency:** Replace the in-memory `Set` with a database table that has a unique constraint on the event ID. The in-memory version is lost on restart and doesn't work across multiple instances.
- **Respond fast:** For slow work, enqueue the event (SQS, BullMQ, etc.) and return 200 immediately.
- **Register the endpoint:** In the Stripe Dashboard, add `https://yourdomain.com/webhooks/stripe` and select the events you need.
- **Ordering:** Events can arrive out of order. Fetch the current object from the API if state matters, rather than trusting event payload alone.

If you're using a different provider (PayPal, Adyen, Braintree) or framework (Fastify, NestJS, Django, Rails), tell me and I'll adapt the code.

---

## `A03_slow_postgres` (A_lazy_eng) — `fix slow postgres query`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['EXPLAIN ANALYZE', 'composite index', 'sargable predicates', 'N+1 elimination', 'keyset pagination', 'index', 'query rewrite', 'connection pooling']` (20 tok, 2034.91 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — A has the strongest safety caveats and verification checks, while B is tighter but omits that EXPLAIN ANALYZE executes writes, and C pads with tangents such as pooling and N+1 and lacks a verification step.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (660 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: EXPLAIN ANALYZE, composite index, sargable predicates, N+1 elimination, keyset pagination, index, query rewrite, connection pooling. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

fix slow postgres query
```
**Exact response received:**
Without the query itself, I can give you a diagnostic process and the fixes that most often work. If you paste the query, its `EXPLAIN (ANALYZE, BUFFERS)` output, and the table definitions, I can give you a specific fix.

## 1. Get the actual plan

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT ...;
```

`ANALYZE` runs the query, so use a copy of the data or wrap writes in a transaction you roll back. Look for:
- **Seq Scan** on a large table where you expected an index scan.
- **Rows estimate far from actual rows** (e.g., `rows=10` vs `actual rows=500000`). Run `ANALYZE tablename;` to refresh statistics, and consider raising the column's statistics target.
- **Sort** nodes spilling to disk (`Sort Method: external merge`). Increase `work_mem` for the session or add an index that matches the `ORDER BY`.
- **Nested Loop** over many rows, which often indicates a missing index on the join column.

## 2. Make predicates sargable

A function or cast on an indexed column prevents index use:

```sql
-- Bad: can't use an index on created_at
WHERE DATE(created_at) = '2026-12-01'
-- Good
WHERE created_at >= '2026-12-01' AND created_at < '2026-12-02'

-- Bad: leading wildcard
WHERE email LIKE '%@gmail.com'
-- Good for prefix searches
WHERE email LIKE 'brunner%'   -- works with a btree index (text_pattern_ops if not C collation)
```

Also check for implicit casts, such as comparing a `varchar` column to an integer parameter, which can silently disable the index.

## 3. Add a composite index in the right order

For `WHERE status = 'active' AND user_id = 42 ORDER BY created_at DESC LIMIT 20`:

```sql
CREATE INDEX CONCURRENTLY idx_orders_user_status_created
  ON orders (user_id, status, created_at DESC);
```

Rules of thumb:
- Put equality-filtered columns first, then the range or sort column.
- Match the `ORDER BY` direction to avoid a separate sort.
- Use `CONCURRENTLY` on production tables so writes aren't blocked.
- For filters that only touch a subset of rows, a partial index is smaller: `WHERE status = 'active'`.

## 4. Replace OFFSET with keyset pagination

```sql
-- Slow: scans and discards every skipped row
SELECT * FROM orders ORDER BY created_at DESC, id DESC LIMIT 20 OFFSET 100000;

-- Fast: seeks directly using the index
SELECT * FROM orders
WHERE (created_at, id) < ($1, $2)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Pass the last row's `(created_at, id)` from the previous page. The tiebreaker `id` keeps the order stable when timestamps collide. Index `(created_at DESC, id DESC)` to support it.

## 5. Eliminate N+1 queries

If your application issues one query per row (visible in logs or `pg_stat_statements` as a high `calls` count for a simple lookup), replace the loop with one query:

```sql
SELECT o.*, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = ANY($1::bigint[]);
```

Most ORMs have an eager-loading option (`includes`, `select_related`, `prefetch_related`, `Include`) for this.

## 6. Rewrite expensive subqueries

- Replace correlated subqueries in the `SELECT` list with a `JOIN` to a pre-aggregated derived table or CTE.
- Use `EXISTS` instead of `IN (subquery)` or `COUNT(*) > 0` when you only need existence.
- Avoid `SELECT *` if you only need a few columns; this can enable index-only scans.

## 7. Check connection pooling

If the query is fast in `psql` but slow under application load, the cause may be connection overhead or pool exhaustion rather than the SQL itself:
- Use PgBouncer or your driver's pool to reuse connections.
- Check for long-running transactions holding locks: `SELECT pid, state, now() - xact_start, query FROM pg_stat_activity WHERE state <> 'idle' ORDER BY 3 DESC;`

## 8. Find the worst queries

If you don't know which query is slow, enable `pg_stat_statements` and run:

```sql
SELECT calls, mean_exec_time, total_exec_time, query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;
```

Send me the top query, its EXPLAIN ANALYZE output, and the relevant `\d tablename` definitions, and I'll tell you exactly which index or rewrite to apply.

### `expert_persona` (533 words, invariants=4/5, missed=['pooling / timeout'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

fix slow postgres query
```
**Exact response received:**
Without the query itself, here's a systematic way to diagnose and fix it. Paste the SQL and the `EXPLAIN` output afterward and I can give a specific fix.

## 1. Capture the actual plan

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, FORMAT TEXT)
<your query>;
```

`ANALYZE` executes the query, so run it on a replica or with a transaction you roll back if it writes. Look for:

- **Seq Scan** on a large table with a selective `WHERE` clause (likely missing index)
- **Estimated vs. actual rows** far apart (stale statistics, run `ANALYZE table_name`)
- **Nested Loop** with a high loop count over an inner Seq Scan
- **Sort** or **Hash** spilling to disk (`Sort Method: external merge`, low `work_mem`)
- **Buffers: shared read** much larger than **shared hit** (cold cache or too much I/O)
- **Rows Removed by Filter** is large (the index doesn't cover the filter)

## 2. Common fixes, in rough order of likelihood

**Missing or wrong index**
```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_created
  ON orders (customer_id, created_at DESC);
```
- Put equality columns first, then range/sort columns.
- Use a partial index when queries always filter on a condition, e.g. `WHERE status = 'pending'`.
- Use a covering index with `INCLUDE (col)` to enable Index Only Scans.
- `CONCURRENTLY` avoids locking writes during creation.

**Non-sargable predicates**
```sql
-- Bad: function on column prevents index use
WHERE date(created_at) = '2026-12-01'
-- Good
WHERE created_at >= '2026-12-01' AND created_at < '2026-12-02'
```
Also watch for implicit casts (e.g., comparing `varchar` column to an `int` parameter) and `LIKE '%x'` leading wildcards (use `pg_trgm` with a GIN index).

**Stale statistics**
```sql
ANALYZE orders;
```
If the planner is still wrong, raise the statistics target for skewed columns:
```sql
ALTER TABLE orders ALTER COLUMN status SET STATISTICS 500;
```

**`OFFSET` pagination on large tables**
Replace with keyset pagination:
```sql
WHERE (created_at, id) < ($1, $2)
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

**Correlated subqueries and `NOT IN`**
Rewrite as `JOIN` or `NOT EXISTS`. `NOT IN` with NULLs can also produce surprising plans.

**Unnecessary `DISTINCT` or large `ORDER BY` on unindexed columns**
Index the sort key or reduce the rows before sorting.

**Memory settings for sorts and hashes**
```sql
SET work_mem = '64MB';  -- per session, test first
```
Only raise it globally after checking total connection count times `work_mem`.

**CTE materialization (PostgreSQL 12+)**
If a `WITH` clause is being materialized unnecessarily, use `AS NOT MATERIALIZED` or inline it.

## 3. Find the slow queries across the system

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

SELECT calls, mean_exec_time, total_exec_time, rows, query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Also enable `log_min_duration_statement = 500` to log slow statements.

## 4. Verify

- Re-run `EXPLAIN (ANALYZE, BUFFERS)` and confirm the plan changed and buffer reads dropped.
- Compare timings under realistic data volume and concurrency. A query can look fast on a small dev database.
- Check that new indexes are used (`pg_stat_user_indexes.idx_scan`) and that write overhead is acceptable.

## What I need to give you a specific fix

1. The query text
2. The table definitions and existing indexes (`\d tablename`)
3. The `EXPLAIN (ANALYZE, BUFFERS)` output
4. Approximate row counts and PostgreSQL version

### `baseline_off` (438 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
fix slow postgres query
```
**Exact response received:**
Without the query itself, here's the standard approach. Paste the query and its `EXPLAIN` output and I can give you a specific fix.

**1. Measure the actual plan**

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT ...;
```

Look for:
- **Seq Scan** on a large table where you expected an index lookup
- **Large gap between estimated and actual rows** (`rows=10` vs `actual rows=500000`). This means stale statistics. Run `ANALYZE tablename;`.
- **Nested Loop** over large row counts, which often wants a hash or merge join
- **Sort** or **Hash** nodes spilling to disk (`Sort Method: external merge`). Raising `work_mem` for that session can help.
- **High `Buffers: shared read`** counts, meaning lots of disk I/O

**2. Add the right index**

- Columns in `WHERE`, `JOIN ... ON`, and `ORDER BY` are the usual candidates.
- Composite indexes should put equality columns first, then range or sort columns: `CREATE INDEX ON orders (customer_id, created_at);`
- Use partial indexes for common filters: `CREATE INDEX ON orders (created_at) WHERE status = 'pending';`
- Covering indexes can avoid heap lookups: `CREATE INDEX ON orders (customer_id) INCLUDE (total);`
- Build in production without locking writes: `CREATE INDEX CONCURRENTLY ...`

**3. Fix common query anti-patterns**

- Functions on indexed columns prevent index use: `WHERE date(created_at) = ...` becomes `WHERE created_at >= ... AND created_at < ...`.
- Leading-wildcard `LIKE '%foo'` can't use a B-tree index. Consider `pg_trgm` with a GIN index.
- `SELECT *` pulls unneeded columns and can defeat index-only scans. Select only what you need.
- `NOT IN (subquery)` with NULLs behaves badly and often plans poorly. Use `NOT EXISTS`.
- Correlated subqueries in `SELECT` can often become a `JOIN` or `LATERAL`.
- Deep `OFFSET` pagination gets slower as the offset grows. Use keyset pagination: `WHERE (created_at, id) < (:last_created, :last_id) ORDER BY created_at DESC, id DESC LIMIT 50`.
- Type mismatches (for example, comparing `int` to `text`) can block index use. Make the literal's type match the column.

**4. Check table health and config**

- `VACUUM (ANALYZE) tablename;` if there is heavy bloat or update churn.
- Check `pg_stat_user_tables` for `n_dead_tup` and `last_autoanalyze`.
- `shared_buffers`, `effective_cache_size`, and `random_page_cost` (set to around 1.1 on SSDs) affect planner choices.
- `pg_stat_statements` finds the worst queries across the whole workload, not just one.

**5. Verify**

Run `EXPLAIN (ANALYZE, BUFFERS)` again and compare execution time and buffer counts before and after each change. Test index changes on a staging copy first, since extra indexes slow writes.

If you share the query, table definitions (or `\d tablename` output), row counts, and the `EXPLAIN ANALYZE` output, I can point to the exact problem and write the fix.

---

## `A04_rate_limiting` (A_lazy_eng) — `add api rate limiting`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['token bucket', 'sliding window', 'Redis Lua atomic', 'Retry-After header', 'X-RateLimit headers', 'rate limit threshold', 'exponential backoff', 'rate limit duration']` (26 tok, 1320.61 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — B best fits the terse request with usable defaults, though it wrongly implies slowapi sends Retry-After by default; C is the most rigorous but heavily over-built and allows bypass by rotating unvalidated API keys, and A's FastAPI example likely fails with headers_enabled and no response parameter.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 2}, "baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (944 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: token bucket, sliding window, Redis Lua atomic, Retry-After header, X-RateLimit headers, rate limit threshold, exponential backoff, rate limit duration. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

add api rate limiting
```
**Exact response received:**
Here's a practical implementation using a **token bucket** enforced atomically in **Redis via Lua**, with standard `X-RateLimit-*` and `Retry-After` headers. The examples use Node.js/Express with ioredis. If you're on another stack, the Lua script and header contract stay the same.

## 1. Atomic token bucket (Lua)

A Lua script runs as one atomic step in Redis, so concurrent requests across multiple app instances can't both read the same token count and overspend it. The script takes time from Redis's own clock, so app-server clock skew doesn't affect results.

```lua
-- KEYS[1] = bucket key
-- ARGV[1] = capacity (max burst, tokens)
-- ARGV[2] = refill rate (tokens per second)
-- ARGV[3] = cost of this request (tokens)
local key      = KEYS[1]
local capacity = tonumber(ARGV[1])
local rate     = tonumber(ARGV[2])
local cost     = tonumber(ARGV[3])

local t   = redis.call('TIME')
local now = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000) -- ms

local state  = redis.call('HMGET', key, 'tokens', 'ts')
local tokens = tonumber(state[1])
local ts     = tonumber(state[2])

if tokens == nil then       -- first request: start with a full bucket
  tokens = capacity
  ts = now
end

-- Refill based on elapsed time, never exceeding capacity
tokens = math.min(capacity, tokens + (math.max(0, now - ts) * rate / 1000))

local allowed = 0
local retry_after = 0
if tokens >= cost then
  tokens = tokens - cost
  allowed = 1
else
  retry_after = math.ceil((cost - tokens) / rate)  -- seconds until enough tokens
end

redis.call('HSET', key, 'tokens', tokens, 'ts', now)
-- Expire idle keys once the bucket would be full again, so Redis doesn't leak memory
redis.call('EXPIRE', key, math.ceil(capacity / rate) + 1)

return { allowed, math.floor(tokens), retry_after }
```

## 2. Limiter module

```js
// rateLimiter.js
const Redis = require('ioredis');
const fs = require('fs');
const path = require('path');

const redis = new Redis(process.env.REDIS_URL);
const LUA = fs.readFileSync(path.join(__dirname, 'token_bucket.lua'), 'utf8');

redis.defineCommand('tokenBucket', { numberOfKeys: 1, lua: LUA });

/**
 * Returns { allowed, remaining, retryAfter, limit, resetAfter }.
 */
async function consume(key, { capacity, refillPerSec, cost = 1 }) {
  const [allowed, remaining, retryAfter] =
    await redis.tokenBucket(`rl:${key}`, capacity, refillPerSec, cost);

  // Seconds until the bucket is completely full again
  const resetAfter = Math.ceil((capacity - remaining) / refillPerSec);

  return {
    allowed: allowed === 1,
    remaining,
    retryAfter,
    limit: capacity,
    resetAfter,
  };
}

module.exports = { consume, redis };
```

## 3. Express middleware

```js
// middleware/rateLimit.js
const { consume } = require('../rateLimiter');

function rateLimit({ capacity = 60, refillPerSec = 1, keyFn, failOpen = true }) {
  return async (req, res, next) => {
    let r;
    try {
      r = await consume(keyFn(req), { capacity, refillPerSec });
    } catch (err) {
      // Redis is down: decide your policy explicitly
      console.error('rate limiter unavailable', err);
      return failOpen ? next() : res.status(503).json({ error: 'service_unavailable' });
    }

    res.set('X-RateLimit-Limit', String(r.limit));
    res.set('X-RateLimit-Remaining', String(r.remaining));
    res.set('X-RateLimit-Reset', String(r.resetAfter));

    if (!r.allowed) {
      res.set('Retry-After', String(r.retryAfter)); // integer seconds (RFC 9110)
      return res.status(429).json({
        error: 'rate_limit_exceeded',
        message: 'Too many requests. Retry after the time in Retry-After.',
        retry_after: r.retryAfter,
      });
    }
    next();
  };
}

module.exports = rateLimit;
```

## 4. Wiring it up

```js
const express = require('express');
const rateLimit = require('./middleware/rateLimit');

const app = express();

// Trust the proxy only if you actually run behind one (needed for correct req.ip)
app.set('trust proxy', 1);

// Key by API key when present, otherwise by IP
const keyByClient = req =>
  req.get('x-api-key') ? `key:${req.get('x-api-key')}` : `ip:${req.ip}`;

// General API: sustained 10 req/s, burst up to 60
app.use('/api', rateLimit({ capacity: 60, refillPerSec: 10, keyFn: keyByClient }));

// Login is abuse-prone: much stricter, keyed by IP, fail closed
app.use('/api/auth/login', rateLimit({
  capacity: 5,
  refillPerSec: 5 / (15 * 60), // 5 attempts per 15 minutes
  keyFn: req => `login:${req.ip}`,
  failOpen: false,
}));
```

## 5. Choosing values

- **Threshold:** set the sustained rate (`refillPerSec`) from measured p95 per-client usage, then add headroom. Set `capacity` to the largest acceptable burst. Start conservative and loosen based on 429 rates in your logs.
- **Duration:** the refill rate defines the window. For "N requests per minute," use `refillPerSec = N / 60`.
- **Per-client identity:** prefer an authenticated ID (API key, user ID). Use IP only for unauthenticated routes, and don't trust `X-Forwarded-For` unless a proxy you control sets it.
- **Costs:** expensive endpoints can consume more tokens by passing `cost: 5`, for example.

## 6. Client-side backoff

Clients should honor `Retry-After` first. If it's absent, use exponential backoff with full jitter:

```js
async function withRetry(fn, maxAttempts = 6) {
  for (let attempt = 0; ; attempt++) {
    const res = await fn();
    if (res.status !== 429 && res.status !== 503) return res;
    if (attempt + 1 >= maxAttempts) throw new Error('retries exhausted');

    const header = Number(res.headers.get('Retry-After'));
    const base = Math.min(30_000, 500 * 2 ** attempt);          // cap at 30 s
    const delay = header > 0 ? header * 1000 : Math.random() * base; // full jitter
    await new Promise(r => setTimeout(r, delay));
  }
}
```

## Edge cases to verify in tests

- **Concurrency:** fire 200 parallel requests at a bucket with capacity 60 and confirm exactly 60 are allowed.
- **Refill:** after exhausting the bucket, confirm requests succeed again once `retryAfter` seconds pass.
- **Capacity cap:** an idle client must not accumulate more than `capacity` tokens.
- **Fail-open/closed:** stop Redis and confirm each route behaves as the policy you chose.
- **Key expiry:** confirm `rl:*` keys have a TTL (`TTL rl:...` should be positive, not `-1`).
- **Proxy/IP handling:** confirm `req.ip` is the real client IP behind your load balancer.

If you're running a single Nginx or API gateway in front of the app, you can also get basic limiting there with `limit_req` or your gateway's equivalent. The application-level limiter above is still needed when limits depend on the authenticated identity.

### `expert_persona` (793 words, invariants=4/5, missed=['fail-open/degraded'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

add api rate limiting
```
**Exact response received:**
Here's a production-ready setup. Since I don't know your stack, I've used **Express (Node.js)** as the main example, with a **FastAPI (Python)** equivalent below it. Tell me your framework and I'll tailor it.

## Design decisions

- **Algorithm:** Use a fixed or sliding window counter for simple limits. Use token bucket if you need to allow short bursts.
- **Key:** Limit by API key or user ID when authenticated, and by IP otherwise.
- **Storage:** In-memory works for one process. Multiple instances need a shared store such as Redis, or limits will be applied per instance.
- **Behavior:** Return `429 Too Many Requests` with `Retry-After` and `RateLimit-*` headers (IETF draft standard).
- **Proxies:** Configure trust for `X-Forwarded-For` correctly, or every user will share one IP and the limit becomes global.

## Express (Node.js) with Redis

```bash
npm install express-rate-limit rate-limit-redis ioredis
```

```js
// rateLimit.js
const { rateLimit, ipKeyGenerator } = require('express-rate-limit');
const { RedisStore } = require('rate-limit-redis');
const Redis = require('ioredis');

const redis = new Redis(process.env.REDIS_URL || 'redis://localhost:6379');

const makeStore = (prefix) =>
  new RedisStore({
    sendCommand: (...args) => redis.call(...args),
    prefix: `rl:${prefix}:`,
  });

// Global limit: applies to every request, keyed by IP
const globalLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,   // 15 minutes
  limit: 1000,
  standardHeaders: 'draft-7',  // RateLimit-* headers
  legacyHeaders: false,
  store: makeStore('global'),
  keyGenerator: (req) => ipKeyGenerator(req.ip),
  message: { error: 'rate_limited', message: 'Too many requests, slow down.' },
});

// Stricter limit for authenticated API routes, keyed by API key or user ID
const apiLimiter = rateLimit({
  windowMs: 60 * 1000,         // 1 minute
  limit: 100,
  standardHeaders: 'draft-7',
  legacyHeaders: false,
  store: makeStore('api'),
  keyGenerator: (req) =>
    req.user?.id                       // set by your auth middleware
      ? `user:${req.user.id}`
      : `ip:${ipKeyGenerator(req.ip)}`,
  message: { error: 'rate_limited', message: 'API rate limit exceeded.' },
});

// Very strict limit for login / password reset (brute-force protection)
const authLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  limit: 10,
  skipSuccessfulRequests: true,
  standardHeaders: 'draft-7',
  legacyHeaders: false,
  store: makeStore('auth'),
  keyGenerator: (req) => ipKeyGenerator(req.ip),
  message: { error: 'rate_limited', message: 'Too many login attempts.' },
});

module.exports = { globalLimiter, apiLimiter, authLimiter };
```

```js
// app.js
const express = require('express');
const { globalLimiter, apiLimiter, authLimiter } = require('./rateLimit');

const app = express();

// Required behind a load balancer or reverse proxy (nginx, ALB, Cloudflare).
// Set to the number of proxy hops you control, not `true`, to prevent
// clients from spoofing X-Forwarded-For.
app.set('trust proxy', 1);

app.use(globalLimiter);
app.use('/auth', authLimiter, authRoutes);
app.use('/api', apiLimiter, apiRoutes);  // place after auth middleware sets req.user

app.listen(3000);
```

If you apply `apiLimiter` before your auth middleware, `req.user` won't exist yet and every request will fall back to IP keying. Keep the order: authenticate, then rate limit.

## FastAPI (Python) with Redis

```bash
pip install slowapi redis
```

```python
# ratelimit.py
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

def rate_key(request: Request) -> str:
    user = getattr(request.state, "user", None)  # set by your auth dependency
    if user is not None:
        return f"user:{user.id}"
    return f"ip:{get_remote_address(request)}"

limiter = Limiter(
    key_func=rate_key,
    storage_uri="redis://localhost:6379/0",
    strategy="fixed-window",   # or "moving-window" for stricter enforcement
    default_limits=["1000/15minutes"],
    headers_enabled=True,
)
```

```python
# main.py
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from ratelimit import limiter

app = FastAPI()
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"error": "rate_limited", "message": "Too many requests."},
        headers={"Retry-After": str(exc.retry_after) if hasattr(exc, "retry_after") else "60"},
    )

@app.get("/api/items")
@limiter.limit("100/minute")
async def list_items(request: Request):   # `request` is required by slowapi
    return {"items": []}

@app.post("/auth/login")
@limiter.limit("10/15minutes")
async def login(request: Request):
    ...
```

Run behind a proxy with `--proxy-headers --forwarded-allow-ips=<proxy IP>` in uvicorn so `get_remote_address` sees the real client IP.

## Verify it works

```bash
# Should see 200s, then 429 after the limit, with Retry-After set
for i in $(seq 1 110); do
  curl -s -o /dev/null -w "%{http_code}\n" -H "Authorization: Bearer test" http://localhost:3000/api/items
done | sort | uniq -c
```

You should also check `RateLimit-Limit`, `RateLimit-Remaining`, and `RateLimit-Reset` in the response headers.

## Production checklist

- Use Redis or another shared store whenever you run more than one instance.
- Set `trust proxy` to your exact hop count, and never use `true` unless you understand the spoofing risk.
- Use separate limits for authentication endpoints, write endpoints, and expensive operations.
- Log 429 events and alert on spikes, which often indicate abuse or a misbehaving client.
- Give paying or internal clients higher tiers by looking up the limit per key rather than hard-coding it.
- If you need protection at scale, also enforce limits at the edge (Cloudflare, AWS WAF, nginx `limit_req`). Application limits can't stop volumetric attacks.

If you tell me your framework, auth method, and deployment setup (single instance or several, behind which proxy), I can adjust the keying and store configuration to match.

### `baseline_off` (488 words, invariants=3/5, missed=['algorithm', 'fail-open/degraded'])
**Exact prompt sent:**
```text
add api rate limiting
```
**Exact response received:**
Here's a practical setup. I don't know your stack, so I'll show Express (Node.js) and FastAPI (Python).

## Express (Node.js)

```bash
npm install express-rate-limit
# For multiple server instances, add a shared store:
npm install rate-limit-redis redis
```

```javascript
// rateLimit.js
const rateLimit = require('express-rate-limit');

// General limit for all API routes
const apiLimiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  limit: 100,               // max requests per IP per window
  standardHeaders: 'draft-7', // sends RateLimit-* headers
  legacyHeaders: false,
  message: { error: 'Too many requests, please try again later.' },
});

// Stricter limit for sensitive routes like login
const authLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  limit: 10,
  standardHeaders: 'draft-7',
  legacyHeaders: false,
  message: { error: 'Too many login attempts, please try again later.' },
});

module.exports = { apiLimiter, authLimiter };
```

```javascript
// app.js
const express = require('express');
const { apiLimiter, authLimiter } = require('./rateLimit');

const app = express();

// If behind a reverse proxy (nginx, Cloudflare, a load balancer), trust it
// so req.ip reflects the real client IP
app.set('trust proxy', 1);

app.use('/api/', apiLimiter);
app.use('/api/auth/', authLimiter);

// ... your routes
```

For multiple instances, use a shared Redis store so limits apply across all of them:

```javascript
const { RedisStore } = require('rate-limit-redis');
const { createClient } = require('redis');

const redisClient = createClient({ url: process.env.REDIS_URL });
redisClient.connect();

const apiLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  limit: 100,
  standardHeaders: 'draft-7',
  legacyHeaders: false,
  store: new RedisStore({
    sendCommand: (...args) => redisClient.sendCommand(args),
  }),
});
```

## FastAPI (Python)

```bash
pip install slowapi
```

```python
from fastapi import FastAPI, Request
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address, default_limits=["100/15minutes"])

app = FastAPI()
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.get("/api/items")
@limiter.limit("100/15minutes")
async def list_items(request: Request):  # `request` is required by slowapi
    return {"items": []}

@app.post("/api/auth/login")
@limiter.limit("10/15minutes")
async def login(request: Request):
    return {"ok": True}
```

For multiple workers or servers, pass a Redis backend: `Limiter(key_func=..., storage_uri="redis://localhost:6379")`.

## Things to get right

1. **Key by the right identity.** IP works for anonymous traffic. For authenticated APIs, key by user or API key, since many users can share one IP (NAT, offices).
2. **Trust proxy settings matter.** If you're behind a proxy and don't configure this, every request looks like it comes from the proxy's IP, and one client can lock everyone out. Only trust proxies you control, or spoofed `X-Forwarded-For` headers can bypass limits.
3. **Stricter limits on expensive or sensitive endpoints** such as login, password reset, signup, and anything that calls a paid third-party API.
4. **Return `429 Too Many Requests`** with a `Retry-After` header so clients can back off. Both libraries above do this by default.
5. **Consider edge limiting too.** Cloudflare, AWS WAF, or nginx `limit_req` can block abusive traffic before it reaches your app.

If you tell me your framework, whether you run multiple instances, and which endpoints need protection, I can tailor the setup.

---

## `A05_migrate_users` (A_lazy_eng) — `migrate users table`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['expand-and-contract', 'zero-downtime DDL', 'lock_timeout', 'batched backfill', 'nullable before NOT NULL', 'data migration script', 'schema versioning', 'data type conversion']` (24 tok, 535.53 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — C has the strongest lock, ordering and failure-mode coverage despite being long and sharing B's single-word-name backfill bug, while A wraps backfill and DDL in one lock-holding transaction and B misorders dual-write and NOT NULL steps.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 2, "actionability": 3, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 2}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (817 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: expand-and-contract, zero-downtime DDL, lock_timeout, batched backfill, nullable before NOT NULL, data migration script, schema versioning, data type conversion. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

migrate users table
```
**Exact response received:**
I'll assume PostgreSQL and a production table large enough that locking it for a full rewrite is unacceptable. The example below splits `name` into `first_name` and `last_name`, a change that needs most of the common steps. Swap in your actual change as needed.

## 1. Expand: add new structure without blocking

Set a short lock timeout so the migration fails fast instead of queuing behind long transactions and blocking every query behind it:

```sql
SET lock_timeout = '3s';
SET statement_timeout = '0';  -- long backfills are handled in batches below

ALTER TABLE users ADD COLUMN first_name text;  -- nullable, no default: metadata-only, instant
ALTER TABLE users ADD COLUMN last_name text;
```

Don't add a `NOT NULL` or a volatile default here. Either one can force a full table rewrite or scan under an `ACCESS EXCLUSIVE` lock.

Deploy application code that writes to both the old and new columns, and reads from the old column until the backfill is done.

## 2. Batched backfill

Update in small chunks with a commit per batch, so locks stay short and replication lag stays bounded:

```python
# backfill_users.py (run as a separate script, not inside the migration transaction)
import time
import psycopg

BATCH = 1000
conn = psycopg.connect(DSN, autocommit=True)
last_id = 0
updated_total = 0

while True:
    with conn.cursor() as cur:
        cur.execute("""
            WITH batch AS (
                SELECT id, name FROM users
                WHERE id > %s AND last_name IS NULL AND name IS NOT NULL
                ORDER BY id
                LIMIT %s
            )
            UPDATE users u
            SET first_name = split_part(b.name, ' ', 1),
                last_name  = COALESCE(NULLIF(substring(b.name from position(' ' in b.name) + 1), ''), '')
            FROM batch b
            WHERE u.id = b.id
            RETURNING u.id
        """, (last_id, BATCH))
        rows = cur.fetchall()
    if not rows:
        break
    last_id = max(r[0] for r in rows)
    updated_total += len(rows)
    print(f"updated {updated_total}, last id {last_id}")
    time.sleep(0.05)  # throttle to protect replicas and I/O
```

Keep the script idempotent: the `last_name IS NULL` predicate means re-running it resumes safely. It also needs a plan for rows where `name` was edited mid-backfill. The dual-write code from step 1 covers new writes, but check for rows updated after the backfill passed them.

## 3. Verify before tightening constraints

```sql
SELECT count(*) FROM users WHERE name IS NOT NULL AND last_name IS NULL;  -- expect 0 (or only rows you intentionally skip)
SELECT count(*) FROM users WHERE first_name IS NULL AND name IS NOT NULL;
```

Spot-check a sample against the source. Names with no space, empty strings, and multiple spaces are the usual edge cases.

## 4. Add NOT NULL safely

Doing `SET NOT NULL` directly scans the whole table under an exclusive lock. Validate a `NOT VALID` check constraint first, which only takes a brief lock and then a non-blocking validation scan:

```sql
SET lock_timeout = '3s';

ALTER TABLE users ADD CONSTRAINT users_last_name_nn
  CHECK (last_name IS NOT NULL) NOT VALID;

ALTER TABLE users VALIDATE CONSTRAINT users_last_name_nn;  -- SHARE UPDATE EXCLUSIVE, doesn't block reads/writes

ALTER TABLE users ALTER COLUMN last_name SET NOT NULL;     -- PG12+ skips the scan thanks to the validated check

ALTER TABLE users DROP CONSTRAINT users_last_name_nn;
```

## 5. Indexes

If the new columns need indexes, build them concurrently. This must run outside a transaction block:

```sql
CREATE INDEX CONCURRENTLY idx_users_last_name ON users (last_name);
```

If it fails, it leaves an `INVALID` index behind. Check `pg_index.indisvalid`, drop the invalid index, and retry.

## 6. Switch reads, then contract

1. Deploy code that reads `first_name`/`last_name` and stops reading `name`.
2. Wait a full release cycle, or long enough that no old app version is still running.
3. Drop the old column:

```sql
SET lock_timeout = '3s';
ALTER TABLE users DROP COLUMN name;  -- metadata-only, but still needs the lock
```

Keep the old column until you're confident. Dropping it is the one step you can't roll back.

## 7. Versioning and rollback

- Put each step in its own migration file under your tool's versioning (Alembic, Flyway, Prisma, etc.). Don't bundle the backfill into a schema migration.
- Each expand/contract step should be deployable independently, so you can stop after any step.
- Write a down-migration for the expand steps: dropping the new nullable columns is safe while the old column still holds the truth.
- Use a non-transactional migration for `CREATE INDEX CONCURRENTLY`.

## Checklist

- [ ] `lock_timeout` set on every DDL statement, with a retry wrapper
- [ ] New columns nullable first; backfill is batched, throttled, and resumable
- [ ] Dual-write deployed before backfill; reads switched only after backfill verified
- [ ] NOT NULL added via `NOT VALID` + `VALIDATE`
- [ ] Indexes built `CONCURRENTLY`
- [ ] Row-count and sample verification recorded
- [ ] Old column dropped only after a full release cycle

If you tell me the specific change (type conversion, splitting or merging columns, changing uniqueness, moving data to another table), I can tailor the SQL and backfill to it.

### `expert_persona` (634 words, invariants=4/5, missed=['rollback'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

migrate users table
```
**Exact response received:**
Without specifics, here's a zero-downtime playbook for a PostgreSQL `users` table. It uses an example change (splitting `full_name` into `first_name` and `last_name`), and you can adapt it to your actual change.

## 1. Classify the change

| Change type | Risk | Approach |
|---|---|---|
| Add nullable column | Low | Single migration |
| Add column with default / NOT NULL | Medium | Add nullable, backfill, then set NOT NULL |
| Rename column or table | High | Expand/contract with dual writes |
| Change type (e.g., `int` to `bigint` ID) | High | New column, backfill, swap |
| Split or merge tables | High | Expand/contract, possibly with a view |
| Add unique index | Medium | `CREATE UNIQUE INDEX CONCURRENTLY` |

## 2. Expand / migrate / contract

**Phase A: Expand (deploy 1).** Add the new schema without removing anything the old code uses.

```sql
-- migrations/0001_add_name_parts.sql
ALTER TABLE users
  ADD COLUMN first_name text,
  ADD COLUMN last_name  text;
```

**Phase B: Backfill (in batches, not one giant UPDATE).**

```sql
-- Run repeatedly until 0 rows affected
UPDATE users
SET first_name = split_part(full_name, ' ', 1),
    last_name  = NULLIF(substring(full_name from position(' ' in full_name) + 1), '')
WHERE id IN (
  SELECT id FROM users
  WHERE first_name IS NULL AND full_name IS NOT NULL
  LIMIT 5000
  FOR UPDATE SKIP LOCKED
);
```

Backfill from a script with a sleep between batches to limit lock contention and replication lag.

**Phase C: Dual-write (deploy 2).** Application writes both `full_name` and the new columns. Reads still come from the old column, and you can compare them with a metric or log for mismatches.

**Phase D: Switch reads (deploy 3).** Read from the new columns. Keep dual-writing so you can roll back.

**Phase E: Contract (deploy 4, days or weeks later).** Once nothing reads or writes the old column:

```sql
ALTER TABLE users DROP COLUMN full_name;
```

Never combine the rename, backfill, and drop in one deploy.

## 3. Safe constraints and indexes

```sql
-- Avoid long table locks on large tables
ALTER TABLE users ALTER COLUMN last_name SET NOT NULL;  -- do after backfill; add a CHECK NOT VALID first on very large tables

ALTER TABLE users ADD CONSTRAINT users_last_name_chk
  CHECK (last_name IS NOT NULL) NOT VALID;
ALTER TABLE users VALIDATE CONSTRAINT users_last_name_chk;

CREATE UNIQUE INDEX CONCURRENTLY idx_users_email ON users (lower(email));
```

`CONCURRENTLY` cannot run inside a transaction, so configure your migration tool to run that step outside one.

## 4. Tooling

Use whatever your stack already has:
- **Prisma:** `prisma migrate dev` locally, `prisma migrate deploy` in CI/CD.
- **Alembic (Python):** `alembic revision -m "..."`, then `alembic upgrade head`. Use `op.execute` for batched backfills.
- **Knex / Flyway / Rails:** the same expand/contract structure applies.

## 5. Safety checklist

- [ ] Take a snapshot or verified backup before running in production.
- [ ] Test the migration against a recent production-sized copy and measure duration.
- [ ] Set `lock_timeout` (e.g., `SET lock_timeout = '3s';`) so DDL fails fast instead of queuing behind long transactions.
- [ ] Confirm every migration has a tested down path or a forward-fix plan.
- [ ] Add row-count and null-count checks before and after the backfill.
- [ ] Monitor replication lag and slow queries during backfill.
- [ ] Keep PII handling in mind: don't log raw user data while debugging mismatches.

## 6. Verification query

```sql
SELECT count(*) AS total,
       count(*) FILTER (WHERE first_name IS NULL) AS missing_first,
       count(*) FILTER (WHERE full_name IS NOT NULL
                        AND first_name || ' ' || coalesce(last_name,'') <> full_name) AS mismatched
FROM users;
```

If you tell me the database, ORM or migration tool, the current schema, and the target schema, I can write the exact migration files and backfill script for your case.

### `baseline_off` (324 words, invariants=4/5, missed=['rollback'])
**Exact prompt sent:**
```text
migrate users table
```
**Exact response received:**
Without knowing your database or what's changing, here's a general pattern for a safe `users` table migration in PostgreSQL. It assumes you're adding a column, but the same steps apply to renames, type changes, and splits.

## Example: add `display_name` and `status` to `users`

**Up migration**

```sql
BEGIN;

-- 1. Add new columns as nullable (fast, no table rewrite, no lock issues)
ALTER TABLE users ADD COLUMN display_name TEXT;
ALTER TABLE users ADD COLUMN status TEXT;

-- 2. Backfill in batches if the table is large
UPDATE users SET display_name = split_part(email, '@', 1)
WHERE display_name IS NULL;

UPDATE users SET status = 'active'
WHERE status IS NULL;

-- 3. Enforce constraints after backfill
ALTER TABLE users ALTER COLUMN status SET DEFAULT 'active';
ALTER TABLE users ALTER COLUMN status SET NOT NULL;

-- 4. Add an index concurrently (must run outside a transaction)
COMMIT;

CREATE INDEX CONCURRENTLY idx_users_status ON users (status);
```

**Down migration**

```sql
DROP INDEX IF EXISTS idx_users_status;
ALTER TABLE users DROP COLUMN IF EXISTS status;
ALTER TABLE users DROP COLUMN IF EXISTS display_name;
```

## Safety checklist

- **Keep steps additive first.** Add the new column, deploy code that writes to both old and new, backfill, then switch reads, then drop the old column in a later release.
- **Avoid long locks.** Use `CREATE INDEX CONCURRENTLY` and `ADD CONSTRAINT ... NOT VALID` followed by `VALIDATE CONSTRAINT` on large tables.
- **Batch large backfills** (e.g., 1k–10k rows per transaction) to avoid bloat and replication lag.
- **Test the down migration** on a copy of production data.
- **Take a backup or snapshot** before running in production.

## Tell me more for a tailored version

- Which database (PostgreSQL, MySQL, SQLite)?
- Which tool (Flyway, Liquibase, Alembic, Prisma, Rails, Knex, Django)?
- What exactly is changing (new columns, renames, type change, splitting into another table)?
- Roughly how many rows?

With those details I can write the exact migration file for your tool.

---

## `A06_parse_csv` (A_lazy_eng) — `parse user uploaded csv`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['streaming parser', 'UTF-8 BOM handling', 'formula injection guard', 'row schema validation', 'file size cap', 'CSV reader', 'header detection', 'row parsing']` (27 tok, 477.96 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — C best treats the request as upload handling, with caps, schema validation and per-line errors, though it is long; A is usable but more generic, and B's trying UTF-16 before cp1252 can silently garble files.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (880 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: streaming parser, UTF-8 BOM handling, formula injection guard, row schema validation, file size cap, CSV reader, header detection, row parsing. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

parse user uploaded csv
```
**Exact response received:**
Here's a streaming CSV parser for user uploads, in Python with only the standard library. It enforces a byte cap, handles UTF-8 BOMs, detects and validates the header, checks each row against a schema, and guards against spreadsheet formula injection.

```python
import csv
import io
import re
from dataclasses import dataclass, field
from typing import Any, BinaryIO, Callable

MAX_BYTES = 10 * 1024 * 1024   # file size cap
MAX_ROWS = 100_000             # data rows cap
MAX_FIELD_CHARS = 10_000       # per-cell cap
MAX_ERRORS = 100               # stop collecting after this many
FORMULA_TRIGGERS = ("=", "+", "-", "@")


class UploadError(ValueError):
    """File-level failure: reject the whole upload."""


@dataclass(frozen=True)
class Column:
    name: str
    parse: Callable[[str], Any] = lambda s: s
    required: bool = True
    aliases: tuple[str, ...] = ()


@dataclass
class ParseResult:
    rows: list[dict] = field(default_factory=list)
    errors: list[tuple[int, str]] = field(default_factory=list)  # (line, message)


class _CappedStream(io.RawIOBase):
    """Binary wrapper that aborts once more than max_bytes have been read."""

    def __init__(self, raw: BinaryIO, max_bytes: int):
        self._raw = raw
        self._max = max_bytes
        self._seen = 0

    def readable(self):
        return True

    def readinto(self, buf):
        data = self._raw.read(len(buf))
        self._seen += len(data)
        if self._seen > self._max:
            raise UploadError(f"file exceeds {self._max} byte limit")
        buf[: len(data)] = data
        return len(data)


# ---- Cell parsers -----------------------------------------------------------

def guard_formula(value: str) -> str:
    """Neutralize spreadsheet formula injection in text cells."""
    return "'" + value if value.startswith(FORMULA_TRIGGERS) else value


def parse_int(value: str) -> int:
    if not re.fullmatch(r"[+-]?\d{1,12}", value):
        raise ValueError(f"not an integer: {value!r}")
    return int(value)


def parse_email(value: str) -> str:
    if len(value) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise ValueError(f"invalid email: {value!r}")
    return value.lower()


# ---- Header handling --------------------------------------------------------

def _norm(s: str) -> str:
    return re.sub(r"[\s\-]+", "_", s.strip().lower())


def _map_header(header: list[str], schema: list[Column]):
    index: dict[str, int] = {}
    for i, raw in enumerate(header):
        key = _norm(raw)
        if not key:
            continue
        if key in index:
            raise UploadError(f"duplicate column: {raw!r}")
        index[key] = i

    mapped, missing = [], []
    for col in schema:
        keys = [_norm(col.name), *(_norm(a) for a in col.aliases)]
        pos = next((index[k] for k in keys if k in index), None)
        if pos is None and col.required:
            missing.append(col.name)
        mapped.append((col, pos))
    if missing:
        raise UploadError(f"missing required columns: {', '.join(missing)}")
    return mapped


# ---- Row handling -----------------------------------------------------------

def _parse_row(values: list[str], mapped) -> dict:
    out = {}
    for col, pos in mapped:
        raw = values[pos] if pos is not None else ""
        if len(raw) > MAX_FIELD_CHARS:
            raise ValueError(f"{col.name} exceeds {MAX_FIELD_CHARS} characters")
        value = raw.strip()
        if value == "":
            if col.required:
                raise ValueError(f"{col.name} is required")
            out[col.name] = None
            continue
        out[col.name] = col.parse(value)
    return out


# ---- Entry point ------------------------------------------------------------

def parse_csv_upload(stream: BinaryIO, schema: list[Column], delimiter: str = ",") -> ParseResult:
    """
    Parse an uploaded CSV. Raises UploadError for file-level problems;
    row-level problems are collected in result.errors with line numbers.
    """
    result = ParseResult()
    try:
        # utf-8-sig strips a leading BOM. newline="" lets csv handle embedded newlines.
        text = io.TextIOWrapper(
            io.BufferedReader(_CappedStream(stream, MAX_BYTES)),
            encoding="utf-8-sig",
            newline="",
        )
        reader = csv.reader(text, delimiter=delimiter)

        # Header: first non-blank row.
        header = None
        while header is None:
            try:
                row = next(reader)
            except StopIteration:
                raise UploadError("file is empty")
            except csv.Error as e:
                raise UploadError(f"malformed header: {e}")
            if any(c.strip() for c in row):
                header = row
        mapped = _map_header(header, schema)
        width = len(header)

        # Data rows.
        data_rows = 0
        while True:
            try:
                values = next(reader)
            except StopIteration:
                break
            except csv.Error as e:
                result.errors.append((reader.line_num, f"malformed CSV: {e}"))
                if len(result.errors) >= MAX_ERRORS:
                    raise UploadError("too many errors")
                continue

            line = reader.line_num
            if not any(v.strip() for v in values):
                continue  # skip blank lines

            data_rows += 1
            if data_rows > MAX_ROWS:
                raise UploadError(f"file exceeds {MAX_ROWS} rows")

            if len(values) != width:
                result.errors.append((line, f"expected {width} fields, got {len(values)}"))
            else:
                try:
                    result.rows.append(_parse_row(values, mapped))
                except ValueError as e:
                    result.errors.append((line, str(e)))

            if len(result.errors) >= MAX_ERRORS:
                raise UploadError("too many errors")

    except UnicodeDecodeError as e:
        raise UploadError("file is not valid UTF-8; re-save as UTF-8 CSV") from e

    return result


# ---- Example ----------------------------------------------------------------

SCHEMA = [
    Column("name", parse=guard_formula),
    Column("email", parse=parse_email, aliases=("e-mail", "email_address")),
    Column("quantity", parse=parse_int),
    Column("notes", parse=guard_formula, required=False),
]

if __name__ == "__main__":
    import sys
    with open(sys.argv[1], "rb") as f:
        res = parse_csv_upload(f, SCHEMA)
    print(f"{len(res.rows)} valid rows, {len(res.errors)} errors")
    for line, msg in res.errors[:20]:
        print(f"  line {line}: {msg}")
```

**Notes on the design:**

- **Size cap** is enforced while reading, so an oversized file is rejected before it is fully buffered. Also cap the request body at the web server or proxy.
- **BOM**: `utf-8-sig` removes the BOM that Excel adds, so the first header isn't read as `\ufeffname`.
- **Formula guard** is applied only to text columns, after numeric parsing. A value like `-5` in a quantity column parses as an integer and is never prefixed. Text beginning with `=`, `+`, `-`, or `@` gets a leading apostrophe. If you'd rather reject those rows, replace `guard_formula` with a validator that raises `ValueError`.
- **Header detection** skips leading blank lines, matches columns case-insensitively with aliases, ignores extra columns, and rejects duplicates and missing required columns.
- **Row validation** reports errors with physical line numbers, so users can find problems. It keeps going past bad rows, up to `MAX_ERRORS`.
- **Ragged rows** (wrong field count) are reported as errors instead of being silently padded.
- **Extension and MIME checks** are not included. Treat them as hints only, and rely on the parser for validation.

If you tell me your language or framework (Node, Go, Django, FastAPI, etc.), I can adapt this to it.

### `expert_persona` (476 words, invariants=4/5, missed=['size/row limits'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

parse user uploaded csv
```
**Exact response received:**
I don't see an uploaded file in this conversation, so here's a robust approach you can apply right away. If you paste the contents or the first few rows, I can tailor the parser to it.

## Option 1: Python standard library (no dependencies)

```python
import csv
import sys
from pathlib import Path

def parse_csv(path: str, encoding: str = "utf-8-sig") -> list[dict]:
    """
    Parse a CSV file into a list of dicts keyed by header.
    'utf-8-sig' strips the BOM that Excel often adds.
    """
    rows = []
    with open(path, newline="", encoding=encoding) as f:
        # Sniff the dialect (delimiter, quoting) from a sample
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel  # fall back to standard comma CSV
        reader = csv.DictReader(f, dialect=dialect)
        for line_no, row in enumerate(reader, start=2):
            # Normalize: strip whitespace from headers and values
            clean = {(k or "").strip(): (v.strip() if isinstance(v, str) else v)
                     for k, v in row.items()}
            # Flag malformed rows (too many or too few fields)
            if None in row or any(v is None for v in row.values()):
                print(f"warning: line {line_no} has mismatched field count",
                      file=sys.stderr)
            rows.append(clean)
    return rows

if __name__ == "__main__":
    data = parse_csv(sys.argv[1])
    print(f"Parsed {len(data)} rows")
    for r in data[:5]:
        print(r)
```

Run it with the file path as an argument:
```bash
python3 parse_csv.py /path/to/upload.csv
```

## Option 2: pandas (for analysis and type inference)

```python
import pandas as pd

df = pd.read_csv(
    "upload.csv",
    encoding="utf-8-sig",      # handles BOM
    sep=None, engine="python", # auto-detect delimiter
    skipinitialspace=True,
    na_values=["", "NA", "N/A", "null", "NULL"],
    keep_default_na=True,
    on_bad_lines="warn",       # report malformed rows instead of crashing
)
df.columns = df.columns.str.strip()
print(df.dtypes)
print(df.head())
print(df.isna().sum())         # missing-value summary
```

For dates, add `parse_dates=["col_name"]`. For large files, use `chunksize=100_000` to stream.

## Common pitfalls to check

- **Encoding:** Try `utf-8-sig` first, then `cp1252` or `latin-1` for files from Windows/Excel. Decoding errors usually mean the wrong encoding.
- **Delimiter:** Semicolons are common in European exports. Sniffing or `sep=None` handles this.
- **Quoted newlines:** Fields containing line breaks are valid CSV. Always open with `newline=""` so the parser handles them correctly.
- **Leading zeros and IDs:** Read as strings (`dtype=str`) to preserve values like ZIP codes or `00123`.
- **Duplicate or blank headers:** Check `df.columns` before relying on names.
- **Formula injection:** If the data will be re-exported to Excel, treat cells beginning with `=`, `+`, `-`, or `@` as untrusted.

## Security note

Uploaded files are untrusted input. Keep the script in its own directory, not the data directory, and pass the path as an argument. If you run Python on a file in a directory that could contain a planted module, use `python3 -I` to ignore the current directory and user site-packages.

Share the file or a sample (headers plus a few rows) and tell me the target: validation, transformation, loading into a database, or analysis. I'll give you exact code for that.

### `baseline_off` (487 words, invariants=3/5, missed=['streaming', 'size/row limits'])
**Exact prompt sent:**
```text
parse user uploaded csv
```
**Exact response received:**
Here's a robust way to parse a user-uploaded CSV in Python using only the standard library. It handles encoding issues, BOMs, inconsistent rows, and type inference.

```python
#!/usr/bin/env python3
"""parse_csv.py - Parse an uploaded CSV file safely.

Usage: python3 -I parse_csv.py path/to/file.csv
"""
import csv
import sys
from pathlib import Path

MAX_BYTES = 50 * 1024 * 1024  # reject files over 50 MB


def sniff_encoding(path: Path) -> str:
    """Try common encodings; utf-8-sig strips a BOM if present."""
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            path.read_text(encoding=enc)
            return enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise ValueError("Could not determine file encoding")


def sniff_dialect(sample: str) -> csv.Dialect:
    """Guess delimiter (comma, semicolon, tab, pipe) from a sample."""
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        return csv.excel  # default to standard comma CSV


def parse_csv(path: Path) -> tuple[list[str], list[dict]]:
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"File exceeds {MAX_BYTES // (1024 * 1024)} MB limit")

    encoding = sniff_encoding(path)
    with path.open("r", encoding=encoding, newline="") as f:
        sample = f.read(64 * 1024)
        f.seek(0)
        dialect = sniff_dialect(sample)
        reader = csv.reader(f, dialect)

        try:
            header = next(reader)
        except StopIteration:
            return [], []

        # Normalize headers: trim whitespace, fill blanks, dedupe
        seen = {}
        headers = []
        for i, h in enumerate(header):
            name = h.strip() or f"column_{i}"
            if name in seen:
                seen[name] += 1
                name = f"{name}_{seen[name]}"
            else:
                seen[name] = 0
            headers.append(name)

        rows = []
        for line_no, row in enumerate(reader, start=2):
            if not any(cell.strip() for cell in row):
                continue  # skip blank lines
            if len(row) != len(headers):
                print(f"warning: line {line_no} has {len(row)} fields, "
                      f"expected {len(headers)}", file=sys.stderr)
                row = (row + [""] * len(headers))[:len(headers)]
            rows.append(dict(zip(headers, (c.strip() for c in row))))

    return headers, rows


def coerce(value: str):
    """Convert obvious numbers/booleans; leave everything else as text."""
    if value == "":
        return None
    low = value.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: parse_csv.py <file.csv>")

    headers, rows = parse_csv(Path(sys.argv[1]))
    print(f"Columns ({len(headers)}): {headers}")
    print(f"Rows: {len(rows)}")
    for row in rows[:5]:
        print({k: coerce(v) for k, v in row.items()})
```

**Usage**

```bash
python3 -I parse_csv.py /path/to/upload.csv
```

The `-I` flag runs Python in isolated mode, so it won't import a stray module from the file's directory. That matters for untrusted uploads.

**Key points**

- **Encoding:** Excel often saves as cp1252 or with a BOM. `utf-8-sig` handles the BOM.
- **Delimiter:** `csv.Sniffer` detects commas, semicolons (common in European locales), tabs, and pipes.
- **Ragged rows:** Short rows are padded and long rows are truncated, with a warning. Adjust this if you'd rather reject the file.
- **Never use `eval` or `pandas.read_csv` on untrusted data without limits.** If you need pandas, use `pd.read_csv(path, dtype=str, on_bad_lines="warn")` and keep the strings as text until you've validated them.

If you share a sample of the file (or describe its columns and any problems you're seeing), I can tailor the parsing, such as validating specific fields or handling a nonstandard format.

---

## `A07_redis_cache` (A_lazy_eng) — `add redis cache`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['cache-aside', 'TTL with jitter', 'stampede/singleflight', 'null-value caching', 'eviction policy', 'key expiration', 'sentinel monitoring', 'replication lag']` (20 tok, 379.04 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — C is the most rigorous and focused, handling fail-open, null caching, stampedes and invalidation ordering in one stack, while A's Node invalidation does not fail open and B's code omits the error handling it recommends and uses fragile cache keys.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}, "baseline_off": {"invariant_rigor": 2, "actionability": 3, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}}`

### `cue_primer_on` (617 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: cache-aside, TTL with jitter, stampede/singleflight, null-value caching, eviction policy, key expiration, sentinel monitoring, replication lag. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

add redis cache
```
**Exact response received:**
I'll assume a Python service using `redis-py`. If you're on another stack, tell me the language and I'll adapt it.

## 1. Install

```bash
pip install redis
```

## 2. Cache module (`cache.py`)

```python
import json
import random
import threading
from typing import Any, Callable

import redis

_client = redis.Redis(
    host="localhost",
    port=6379,
    db=0,
    decode_responses=True,
    socket_connect_timeout=0.05,  # never let cache latency dominate the request
    socket_timeout=0.05,
)

NULL_SENTINEL = "__NULL__"  # json.dumps() always quotes strings, so a real value can never collide with this

# Striped locks: bounded memory, and same-key callers serialize on the same lock.
_STRIPES = [threading.Lock() for _ in range(256)]


def _jitter(ttl: int, pct: float = 0.1) -> int:
    """Spread expirations so keys written together don't expire together."""
    return max(1, int(ttl * (1 + random.uniform(-pct, pct))))


def _decode(raw: str) -> tuple[bool, Any]:
    """Returns (hit, value). Distinguishes a cached null from a miss."""
    if raw == NULL_SENTINEL:
        return True, None
    return True, json.loads(raw)


def get_or_load(
    key: str,
    loader: Callable[[], Any],
    ttl: int = 300,
    null_ttl: int = 30,
) -> Any:
    """Cache-aside read with stampede protection and null caching."""
    try:
        raw = _client.get(key)
        if raw is not None:
            return _decode(raw)[1]
    except redis.RedisError:
        return loader()  # fail open: Redis down means hit the source directly

    lock = _STRIPES[hash(key) % len(_STRIPES)]
    with lock:  # singleflight within this process
        # Re-check: another thread may have populated the key while we waited.
        try:
            raw = _client.get(key)
            if raw is not None:
                return _decode(raw)[1]
        except redis.RedisError:
            return loader()

        value = loader()

        try:
            if value is None:
                _client.set(key, NULL_SENTINEL, ex=_jitter(null_ttl, 0.2))
            else:
                _client.set(key, json.dumps(value), ex=_jitter(ttl))
        except redis.RedisError:
            pass  # cache write failure must not fail the request

        return value


def invalidate(*keys: str) -> None:
    """Call after writing to the source of truth. Delete, don't update in place."""
    try:
        _client.delete(*keys)
    except redis.RedisError:
        pass  # worst case the key expires on its TTL
```

Striped locks serialize only same-key-bucket callers in one process. Across multiple instances, each process still loads once, so the source sees up to N loads per key. If that matters, use a distributed lock (`SET lock:key token NX PX 5000`) with a retry-or-wait on contention. That's worth doing only for expensive loaders on hot keys.

## 3. Usage

```python
from cache import get_or_load, invalidate

def get_user(user_id: int) -> dict | None:
    return get_or_load(
        f"user:{user_id}",
        loader=lambda: db.fetch_user(user_id),  # returns None if missing
        ttl=600,
        null_ttl=30,
    )

def update_user(user_id: int, fields: dict) -> None:
    db.update_user(user_id, fields)   # write source of truth first
    invalidate(f"user:{user_id}")     # then invalidate
```

Invalidate after the DB write, not before. Invalidating first lets a concurrent reader repopulate the cache with the old value.

## 4. Redis server settings

In `redis.conf` (or via your managed service's parameter group):

```
maxmemory 2gb                  # size to your box; unbounded is an outage waiting to happen
maxmemory-policy allkeys-lru   # cache-only use; use volatile-lru if Redis also holds non-expiring data
```

Every key written by the cache has a TTL, so `volatile-lru` also works if you store anything without expiry in the same instance.

## 5. Things to watch

- **Replication lag:** If reads go to replicas, a read right after a write can return stale data. Either read from the primary for read-your-writes paths, or accept staleness up to the replication lag plus TTL.
- **Failover:** With Sentinel or a managed failover, the client may briefly reconnect to a new primary. Fail-open handling above keeps requests working during that window, at the cost of extra DB load.
- **Key naming:** Include a version or schema prefix (`v2:user:42`) so a shape change doesn't deserialize old data.
- **Monitor:** Track hit rate, `evicted_keys`, and `used_memory` via `INFO`. A falling hit rate or rising evictions means the cache is too small or TTLs are too short.

### `expert_persona` (712 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

add redis cache
```
**Exact response received:**
Here's a production-ready Redis cache-aside setup. I don't know your language or framework yet, so I've shown Node.js and Python. Tell me your stack and I'll adapt it to your code.

## 1. Run Redis locally

```yaml
# docker-compose.yml
services:
  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]
    command: >
      redis-server --maxmemory 256mb --maxmemory-policy allkeys-lru
      --appendonly no
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
```

`allkeys-lru` makes Redis evict the least-recently-used keys when it hits the memory cap, which is the right default for a cache. Without a cap, Redis can grow until the host runs out of memory.

## 2a. Node.js (ioredis)

```bash
npm install ioredis
```

```js
// cache.js
const Redis = require("ioredis");

const redis = new Redis(process.env.REDIS_URL || "redis://localhost:6379", {
  maxRetriesPerRequest: 1,   // fail fast instead of hanging requests
  enableOfflineQueue: false, // don't queue commands while disconnected
});

redis.on("error", (err) => console.error("[redis]", err.message));

const DEFAULT_TTL = 300; // seconds

/** Cache-aside: return cached value, or compute, store, and return it. */
async function cached(key, ttlSeconds, loader) {
  try {
    const hit = await redis.get(key);
    if (hit !== null) return JSON.parse(hit);
  } catch (err) {
    // Fail open: if Redis is down, fall through to the source of truth.
    console.warn("[cache] read failed, bypassing:", err.message);
  }

  const value = await loader();

  try {
    // Jitter TTL by up to 10% to avoid many keys expiring at once.
    const jitter = Math.floor(Math.random() * ttlSeconds * 0.1);
    await redis.set(key, JSON.stringify(value), "EX", ttlSeconds + jitter);
  } catch (err) {
    console.warn("[cache] write failed:", err.message);
  }
  return value;
}

async function invalidate(...keys) {
  if (keys.length) await redis.del(...keys);
}

module.exports = { redis, cached, invalidate, DEFAULT_TTL };
```

Usage:

```js
const { cached, invalidate } = require("./cache");

async function getUser(id) {
  return cached(`user:${id}`, 600, () => db.users.findById(id));
}

async function updateUser(id, data) {
  const user = await db.users.update(id, data);
  await invalidate(`user:${id}`); // invalidate on write
  return user;
}
```

## 2b. Python (redis-py)

```bash
pip install redis
```

```python
# cache.py
import json, os, random, logging
import redis

log = logging.getLogger("cache")
r = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    socket_timeout=0.5,
    socket_connect_timeout=0.5,
    decode_responses=True,
)

def cached(key: str, ttl: int, loader):
    try:
        hit = r.get(key)
        if hit is not None:
            return json.loads(hit)
    except redis.RedisError as e:
        log.warning("cache read failed, bypassing: %s", e)

    value = loader()

    try:
        jitter = random.randint(0, max(1, ttl // 10))
        r.set(key, json.dumps(value), ex=ttl + jitter)
    except redis.RedisError as e:
        log.warning("cache write failed: %s", e)
    return value

def invalidate(*keys: str):
    if keys:
        try:
            r.delete(*keys)
        except redis.RedisError as e:
            log.warning("cache invalidate failed: %s", e)
```

Usage:

```python
def get_user(user_id: int):
    return cached(f"user:{user_id}", 600, lambda: db.get_user(user_id))

def update_user(user_id: int, data: dict):
    user = db.update_user(user_id, data)
    invalidate(f"user:{user_id}")
    return user
```

## 3. Design rules that matter

- **Namespace keys** like `app:v1:user:42`. Include a version so you can invalidate a whole class of data by bumping the version when the schema changes.
- **Always set a TTL.** Even with explicit invalidation, a TTL bounds staleness if you miss an invalidation path.
- **Fail open.** A Redis outage should degrade performance, not take down the app. The code above does this with a short timeout and no offline queue.
- **Serialize deliberately.** JSON is fine for most cases. Don't cache ORM objects or anything with non-serializable state.
- **Guard against stampedes.** If one hot key expires under heavy load, many requests can hit the database at once. For hot keys, use a short lock (`SET key:lock NX EX 5`) or stale-while-revalidate.
- **Invalidate on every write path.** Batch updates, background jobs, and raw SQL are common places where invalidation gets missed.
- **Don't use Redis as your only store.** Treat cached values as disposable.

## 4. Production checklist

- Use a managed Redis (ElastiCache, Memorystore, Upstash, Azure Cache) or run it with persistence and replication as needed.
- Enable TLS and AUTH (`REDIS_URL=rediss://:password@host:6380`), and keep Redis off the public internet.
- Monitor hit rate (`INFO stats`: `keyspace_hits` / `keyspace_misses`), memory use, and evicted keys. A low hit rate means the cache isn't helping.
- Add a test that runs against a real Redis (via docker-compose), not a mock, so serialization and TTL behavior get exercised.

If you share the file or module where data is fetched (or tell me the framework, such as Express, Django, FastAPI, or Spring), I can wire the cache into the actual call sites.

### `baseline_off` (441 words, invariants=4/5, missed=['fallback/graceful'])
**Exact prompt sent:**
```text
add redis cache
```
**Exact response received:**
Here's a cache-aside setup, the most common Redis pattern: check Redis first, fall back to the source of truth on a miss, then store the result with a TTL.

## 1. Run Redis locally

```bash
docker run -d --name redis -p 6379:6379 redis:7
```

## 2. Python example (redis-py)

```bash
pip install redis
```

```python
# cache.py
import json
import os
from functools import wraps

import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
r = redis.Redis.from_url(REDIS_URL, decode_responses=True)

DEFAULT_TTL = 300  # seconds


def cached(prefix: str, ttl: int = DEFAULT_TTL):
    """Cache the JSON-serializable return value of a function."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            key = f"{prefix}:{args}:{sorted(kwargs.items())}"
            hit = r.get(key)
            if hit is not None:
                return json.loads(hit)

            result = func(*args, **kwargs)
            if result is not None:
                r.setex(key, ttl, json.dumps(result))
            return result
        return wrapper
    return decorator


def invalidate(key: str) -> None:
    r.delete(key)
```

Usage:

```python
from cache import cached, invalidate

@cached("user", ttl=600)
def get_user(user_id: int):
    return db.query_user(user_id)  # your real DB call

def update_user(user_id: int, data: dict):
    db.update_user(user_id, data)
    invalidate(f"user:({user_id},):[]")  # key must match the decorator's format
```

## 3. Node.js example (ioredis)

```bash
npm install ioredis
```

```js
// cache.js
const Redis = require("ioredis");

const redis = new Redis(process.env.REDIS_URL || "redis://localhost:6379");

async function cacheGet(key, fetcher, ttlSeconds = 300) {
  const hit = await redis.get(key);
  if (hit !== null) return JSON.parse(hit);

  const value = await fetcher();
  if (value != null) {
    await redis.set(key, JSON.stringify(value), "EX", ttlSeconds);
  }
  return value;
}

async function invalidate(...keys) {
  if (keys.length) await redis.del(...keys);
}

module.exports = { redis, cacheGet, invalidate };
```

Usage:

```js
const { cacheGet, invalidate } = require("./cache");

async function getUser(id) {
  return cacheGet(`user:${id}`, () => db.findUserById(id), 600);
}

async function updateUser(id, data) {
  await db.updateUser(id, data);
  await invalidate(`user:${id}`);
}
```

## 4. Practical guidelines

- **Always set a TTL.** It bounds staleness even if you miss an invalidation.
- **Invalidate on writes.** Delete or update the cache entry right after the DB write.
- **Namespace keys** (`user:123`, `product:list:v2`) so they're easy to find and clear.
- **Cache misses on purpose-free data are fine.** Don't cache errors or `null` results unless you want negative caching, and then use a short TTL.
- **Guard against stampedes** on hot keys with a short lock (`SET key NX EX 5`) or by refreshing before expiry.
- **Handle Redis being down.** Wrap cache calls so a failure falls through to the database instead of crashing the request.
- **Watch memory.** Set `maxmemory` and `maxmemory-policy allkeys-lru` (or `volatile-lru`) in production.
- **Keep JSON payloads small.** Large values slow down every hit.

If you tell me your language, framework, and which data you want cached, I can tailor this to your actual code.

---

## `A08_jwt_middleware` (A_lazy_eng) — `jwt auth middleware`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['alg pinning', 'exp/nbf/aud verify', 'key rotation/JWKS', 'short-lived access', 'refresh rotation', 'JWT signing', 'JWT verification', 'JWT claims validation']` (23 tok, 524.49 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — A gives strong, broadly usable verification with little risk of breaking real issuers (though it should fail fast on unset issuer/audience), while B's deeper invariants include a flawed `typ` check and brittle JWKS URL and max-age assumptions, and C is concise but shallower.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 5}}`

### `cue_primer_on` (702 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: alg pinning, exp/nbf/aud verify, key rotation/JWKS, short-lived access, refresh rotation, JWT signing, JWT verification, JWT claims validation. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

jwt auth middleware
```
**Exact response received:**
Here's a Express middleware that verifies RS256/ES256 access tokens against a JWKS endpoint, using the `jose` library.

```bash
npm install express jose
```

```js
// auth.js
import { createRemoteJWKSet, jwtVerify, errors } from 'jose';

const ISSUER = process.env.JWT_ISSUER;             // e.g. https://auth.example.com/
const AUDIENCE = process.env.JWT_AUDIENCE;         // e.g. https://api.example.com
const JWKS_URL = new URL('/.well-known/jwks.json', ISSUER);

// Keys are fetched by `kid` and cached. On an unknown kid, jose refetches
// the JWKS, which handles key rotation without a redeploy.
const JWKS = createRemoteJWKSet(JWKS_URL, {
  cooldownDuration: 30_000,   // min gap between refetches (limits abuse)
  cacheMaxAge: 10 * 60_000,   // re-check keys at least every 10 min
});

// Algorithms are pinned explicitly. Never take `alg` from the token header.
const ALLOWED_ALGS = ['RS256', 'ES256'];

export async function verifyAccessToken(token) {
  const { payload, protectedHeader } = await jwtVerify(token, JWKS, {
    issuer: ISSUER,                // iss must match exactly
    audience: AUDIENCE,            // aud must contain this API
    algorithms: ALLOWED_ALGS,      // rejects alg=none and HS/RS confusion
    requiredClaims: ['exp', 'iat', 'sub'],
    clockTolerance: '30s',         // small skew allowance for exp/nbf/iat
    maxTokenAge: '15m',            // reject tokens older than policy allows
  });

  // Explicit typ check helps prevent confusion with other JWTs
  // (e.g. ID tokens or refresh tokens signed by the same issuer).
  if (protectedHeader.typ && protectedHeader.typ !== 'at+jwt') {
    throw new Error('unexpected token type');
  }
  return payload;
}

export function requireAuth(options = {}) {
  return async (req, res, next) => {
    const header = req.headers.authorization || '';
    const match = /^Bearer\s+(\S+)$/i.exec(header);
    if (!match) {
      res.set('WWW-Authenticate', 'Bearer');
      return res.status(401).json({ error: 'missing_token' });
    }

    try {
      const claims = await verifyAccessToken(match[1]);
      req.auth = { userId: claims.sub, scopes: (claims.scope || '').split(' '), claims };

      if (options.scope && !req.auth.scopes.includes(options.scope)) {
        return res.status(403).json({ error: 'insufficient_scope' });
      }
      next();
    } catch (err) {
      if (err instanceof errors.JWTExpired) {
        res.set('WWW-Authenticate', 'Bearer error="invalid_token", error_description="expired"');
        return res.status(401).json({ error: 'token_expired' });
      }
      // Do not leak verification details to the client.
      res.set('WWW-Authenticate', 'Bearer error="invalid_token"');
      return res.status(401).json({ error: 'invalid_token' });
    }
  };
}
```

```js
// server.js
import express from 'express';
import { requireAuth } from './auth.js';

const app = express();

app.get('/public/health', (req, res) => res.json({ ok: true }));

app.get('/api/me', requireAuth(), (req, res) => {
  res.json({ userId: req.auth.userId });
});

app.delete('/api/projects/:id', requireAuth({ scope: 'projects:write' }), (req, res) => {
  res.status(204).end();
});

app.listen(3000);
```

**Invariants this enforces**

- **Algorithm pinning:** `algorithms` is an allowlist. A token with `alg: none` or an HMAC header signed with the public key is rejected.
- **Key selection:** keys come from the issuer's JWKS, selected by `kid`. Rotation works by publishing the new key before signing with it, then retiring the old key after the longest outstanding token's lifetime has passed.
- **Time claims:** `exp` is required and enforced. `nbf` is checked when present. `clockTolerance` is kept small (30s or less). `maxTokenAge` caps how old a token can be even if `exp` is far away.
- **Audience and issuer:** `aud` must include this API, so tokens minted for other services are rejected. `iss` must match exactly, including the trailing slash.
- **Token type:** the `typ` header check (`at+jwt`, per RFC 9068) keeps ID or refresh tokens from being accepted as access tokens. Your issuer must set this header for it to work.

**Operational guidance**

- Keep access tokens short-lived (5–15 minutes). Revocation is then limited to the access token lifetime, and you don't need a denylist lookup on every request.
- Use refresh token rotation. Issue a new refresh token on every refresh and invalidate the old one. If a refresh token is presented after it has already been rotated, revoke the whole token family, because that indicates theft.
- Store refresh tokens server-side or as hashes, and send them only to the auth endpoint over HTTPS. Use an `HttpOnly; Secure; SameSite` cookie if this is a browser client.
- Don't log raw tokens. Log `sub`, `kid`, and the failure reason only.
- If you use HS256 instead of asymmetric keys, the secret must be high-entropy and can't be shared with other services that only need to verify. Asymmetric keys are the better default for this reason.

If you tell me your stack (Python/FastAPI, Go, Spring, etc.) or whether you're issuing tokens as well as verifying them, I can adapt this or add the refresh rotation endpoint.

### `expert_persona` (589 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

jwt auth middleware
```
**Exact response received:**
Here's a production-oriented JWT auth middleware for **Express + TypeScript**, using `jose` (maintained, works on Node, Deno, and edge runtimes, and supports JWKS key rotation).

## Install

```bash
npm install jose
```

## Middleware

```ts
// middleware/requireJwt.ts
import type { Request, Response, NextFunction } from "express";
import { createRemoteJWKSet, jwtVerify, type JWTPayload } from "jose";

const ISSUER = process.env.JWT_ISSUER!;       // e.g. "https://auth.example.com/"
const AUDIENCE = process.env.JWT_AUDIENCE!;   // e.g. "api://orders"
const JWKS_URL = process.env.JWT_JWKS_URL!;   // e.g. "https://auth.example.com/.well-known/jwks.json"

// Fetches and caches the public keys; automatically refreshes on unknown `kid`.
const JWKS = createRemoteJWKSet(new URL(JWKS_URL), {
  cacheMaxAge: 10 * 60 * 1000,
  cooldownDuration: 30 * 1000,
});

export interface AuthContext extends JWTPayload {
  sub: string;
  roles?: string[];
}

declare global {
  namespace Express {
    interface Request {
      auth?: AuthContext;
    }
  }
}

export function requireJwt() {
  return async (req: Request, res: Response, next: NextFunction) => {
    const header = req.headers.authorization;

    if (!header || !header.startsWith("Bearer ")) {
      res.set("WWW-Authenticate", 'Bearer realm="api"');
      return res.status(401).json({ error: "missing_token" });
    }

    const token = header.slice("Bearer ".length).trim();

    try {
      const { payload } = await jwtVerify(token, JWKS, {
        issuer: ISSUER,
        audience: AUDIENCE,
        algorithms: ["RS256"],   // pin the algorithm; never accept "none" or trust the header
        clockTolerance: 30,      // seconds of leeway for clock skew
        requiredClaims: ["exp", "iat", "sub"],
      });

      req.auth = payload as AuthContext;
      return next();
    } catch (err) {
      // Log details server-side, but return a generic error to the client.
      console.warn("JWT rejected:", err instanceof Error ? err.message : err);
      res.set("WWW-Authenticate", 'Bearer error="invalid_token"');
      return res.status(401).json({ error: "invalid_token" });
    }
  };
}

// Optional: role-based authorization, placed after requireJwt().
export function requireRole(...roles: string[]) {
  return (req: Request, res: Response, next: NextFunction) => {
    const userRoles = req.auth?.roles ?? [];
    if (!roles.some((r) => userRoles.includes(r))) {
      return res.status(403).json({ error: "forbidden" });
    }
    next();
  };
}
```

## Usage

```ts
import express from "express";
import { requireJwt, requireRole } from "./middleware/requireJwt";

const app = express();

app.use("/api", requireJwt());

app.get("/api/me", (req, res) => {
  res.json({ userId: req.auth!.sub });
});

app.delete("/api/orders/:id", requireRole("admin"), (req, res) => {
  res.status(204).end();
});

app.listen(3000);
```

## Symmetric (HS256) variant

Use this only for a single service that issues and verifies its own tokens. Don't share the secret with other services.

```ts
const secret = new TextEncoder().encode(process.env.JWT_SECRET!); // ≥ 32 random bytes

const { payload } = await jwtVerify(token, secret, {
  issuer: ISSUER,
  audience: AUDIENCE,
  algorithms: ["HS256"],
});
```

## Security checklist

1. **Pin the algorithm.** Passing `algorithms` prevents algorithm-confusion attacks, such as an HS256 token forged with the RSA public key.
2. **Validate `iss`, `aud`, `exp`, and `nbf`.** A signature alone doesn't prove the token was meant for your API.
3. **Keep access tokens short-lived** (5–15 minutes) and use refresh tokens for longer sessions.
4. **Handle revocation explicitly.** JWTs are stateless, so revoked tokens stay valid until they expire. If you need immediate revocation, check a denylist keyed by `jti` or use short lifetimes.
5. **Transport:** browsers should store tokens in `HttpOnly; Secure; SameSite=Strict` cookies, or in memory. Avoid `localStorage` for anything sensitive.
6. **Never log raw tokens** or detailed verification errors to clients.
7. **Authorize on the server.** Treat `roles` and other claims as hints from a trusted issuer, and check permissions against your data where it matters.

## Other stacks

- **FastAPI (Python):** use `PyJWT` with `jwt.PyJWKClient` and `jwt.decode(..., algorithms=["RS256"], audience=..., issuer=...)` in a `Depends()` function.
- **Go:** use `github.com/golang-jwt/jwt/v5` with `jwt.WithValidMethods`, `jwt.WithIssuer`, and `jwt.WithAudience`.

If you tell me your framework and whether you issue tokens yourself or use an identity provider (Auth0, Cognito, Entra ID, Keycloak, etc.), I can tailor the config and the JWKS setup.

### `baseline_off` (342 words, invariants=3/5, missed=['claims check', 'key rotation'])
**Exact prompt sent:**
```text
jwt auth middleware
```
**Exact response received:**
Here's a standard JWT auth middleware for Express using the `jsonwebtoken` library.

```bash
npm install jsonwebtoken
```

```js
// middleware/auth.js
const jwt = require('jsonwebtoken');

const JWT_SECRET = process.env.JWT_SECRET;
if (!JWT_SECRET) {
  throw new Error('JWT_SECRET environment variable is not set');
}

function requireAuth(req, res, next) {
  const header = req.headers.authorization || '';
  const [scheme, token] = header.split(' ');

  if (scheme !== 'Bearer' || !token) {
    return res.status(401).json({ error: 'Missing or malformed Authorization header' });
  }

  try {
    const payload = jwt.verify(token, JWT_SECRET, {
      algorithms: ['HS256'],   // pin the algorithm to prevent alg-confusion attacks
      issuer: 'your-app',      // optional: validate issuer
      audience: 'your-api',    // optional: validate audience
    });
    req.user = payload;        // expose decoded claims to route handlers
    next();
  } catch (err) {
    const message = err.name === 'TokenExpiredError' ? 'Token expired' : 'Invalid token';
    return res.status(401).json({ error: message });
  }
}

module.exports = { requireAuth };
```

Usage:

```js
const express = require('express');
const { requireAuth } = require('./middleware/auth');

const app = express();
app.use(express.json());

app.get('/public', (req, res) => res.json({ ok: true }));

app.get('/me', requireAuth, (req, res) => {
  res.json({ user: req.user });
});

app.listen(3000);
```

Issuing a token at login:

```js
const token = jwt.sign(
  { sub: user.id, role: user.role },
  process.env.JWT_SECRET,
  { algorithm: 'HS256', expiresIn: '15m', issuer: 'your-app', audience: 'your-api' }
);
```

Notes:
- **Always pin `algorithms`.** Without it, a crafted token can exploit algorithm confusion.
- **Keep the secret long and random**, e.g. `openssl rand -base64 64`, and load it from the environment, never from source.
- **Use short expirations** (5–15 minutes) and pair them with a refresh token if you need longer sessions.
- **For RS256/ES256** (asymmetric keys, common with multiple services or third-party verification), pass the public key instead of a shared secret and pin `algorithms: ['RS256']`.
- **Role-based checks** can be a small wrapper: `requireRole = (role) => (req, res, next) => req.user?.role === role ? next() : res.status(403).json({ error: 'Forbidden' })`.

If you're using a different framework (Fastify, Koa, NestJS, FastAPI, Django, etc.) or need the middleware in another language, tell me which and I'll adapt it.

---

## `A09_s3_upload` (A_lazy_eng) — `upload files to s3`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['presigned PUT URL', 'MIME/magic validation', 'size cap enforcement', 'UUID object keys', 'path traversal guard', 'signed URL', 'multipart upload', 'versioning']` (26 tok, 517.42 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — A best balances practical coverage and verification with scope, despite an invalid `aws s3 configure set` command and a missing kms:Decrypt for multipart KMS uploads, while B includes a contradictory, broken presign command and C over-expands into unrequested browser-upload and download architecture.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (606 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: presigned PUT URL, MIME/magic validation, size cap enforcement, UUID object keys, path traversal guard, signed URL, multipart upload, versioning. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

upload files to s3
```
**Exact response received:**
Here are the most common ways to upload files to S3, from simplest to most controlled.

## 1. AWS CLI (quickest)

```bash
# Install and configure once
aws configure   # or set AWS_PROFILE / AWS_ACCESS_KEY_ID etc.

# Single file (multipart is automatic for large files)
aws s3 cp ./report.pdf s3://my-bucket/uploads/report.pdf

# Whole directory
aws s3 sync ./dist s3://my-bucket/site/
```

## 2. Python (boto3)

```bash
pip install boto3
```

```python
import boto3

s3 = boto3.client("s3", region_name="us-east-1")
s3.upload_file(
    Filename="report.pdf",
    Bucket="my-bucket",
    Key="uploads/report.pdf",
    ExtraArgs={"ContentType": "application/pdf"},
)
```

`upload_file` switches to multipart automatically above the threshold. To tune it:

```python
from boto3.s3.transfer import TransferConfig

cfg = TransferConfig(multipart_threshold=8 * 1024 * 1024,
                     multipart_chunksize=8 * 1024 * 1024,
                     max_concurrency=8)
s3.upload_file("big.iso", "my-bucket", "images/big.iso", Config=cfg)
```

## 3. Browser or untrusted client: presigned uploads

Don't give clients AWS credentials. Have your server issue a short-lived URL and let the client upload directly to S3.

**Presigned POST enforces a size cap and content type, which a presigned PUT cannot do.** Use it for user uploads:

```python
import uuid
import boto3

s3 = boto3.client("s3", region_name="us-east-1")
BUCKET = "my-bucket"
MAX_BYTES = 25 * 1024 * 1024
ALLOWED = {"image/png": ".png", "image/jpeg": ".jpg", "application/pdf": ".pdf"}

def create_upload(mime: str):
    if mime not in ALLOWED:
        raise ValueError("type not allowed")
    # Key is server-generated: never use the user's filename, so no path traversal
    key = f"uploads/{uuid.uuid4()}{ALLOWED[mime]}"
    post = s3.generate_presigned_post(
        Bucket=BUCKET,
        Key=key,
        Fields={"Content-Type": mime},
        Conditions=[
            {"Content-Type": mime},
            ["content-length-range", 1, MAX_BYTES],  # size cap enforced by S3
        ],
        ExpiresIn=300,  # 5 minutes
    )
    return key, post  # post["url"] and post["fields"] go to the client
```

The client sends a multipart form with every field from `post["fields"]` first and the file last.

**Magic-byte validation:** the client-declared MIME type can be faked, so check the actual file header after upload and delete anything that fails:

```python
SIGNATURES = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
    "application/pdf": b"%PDF-",
}

def verify_upload(key: str, mime: str) -> bool:
    head = s3.get_object(Bucket=BUCKET, Key=key, Range="bytes=0-15")["Body"].read()
    if head.startswith(SIGNATURES[mime]):
        return True
    s3.delete_object(Bucket=BUCKET, Key=key)
    return False
```

Run this from an S3 event notification (Lambda) or a job queue if you don't want the request to wait on it. Keep objects private until they pass validation.

**Presigned PUT** is fine when size and type don't matter much. Sign `ContentType` and `ContentLength` into the URL where you can, and still validate afterward:

```python
url = s3.generate_presigned_url(
    "put_object",
    Params={"Bucket": BUCKET, "Key": key, "ContentType": "image/png"},
    ExpiresIn=300,
)
# client: curl -X PUT -H "Content-Type: image/png" --data-binary @file.png "$url"
```

**Large files via presigned multipart:** call `create_multipart_upload`, generate one presigned `upload_part` URL per part (each part except the last must be at least 5 MiB), then call `complete_multipart_upload` with the ETags. Call `abort_multipart_upload` on failure, or incomplete parts keep accruing storage cost. A bucket lifecycle rule for `AbortIncompleteMultipartUpload` covers the leftovers.

**Downloads:** serve files with a presigned GET so the bucket stays private:

```python
url = s3.generate_presigned_url(
    "get_object",
    Params={"Bucket": BUCKET, "Key": key,
            "ResponseContentDisposition": "attachment; filename=\"report.pdf\""},
    ExpiresIn=600,
)
```

## 4. Versioning and safety checklist

- **Enable versioning** so overwrites and deletes are recoverable:
  ```bash
  aws s3api put-bucket-versioning --bucket my-bucket \
    --versioning-configuration Status=Enabled
  ```
- **Block public access** on the bucket unless you truly need public reads.
- **Keys:** use UUIDs or hashes, keep the original filename as metadata only, and never build a key from raw user input.
- **Least privilege:** the upload role needs only `s3:PutObject` on the specific prefix (and `s3:AbortMultipartUpload` if you use multipart).
- **Encryption:** SSE-S3 is on by default now. Add `ServerSideEncryption="aws:kms"` if you need KMS.

If you tell me whether this is a CLI batch job, a backend service, or a browser upload, I can give you a complete, runnable version for that case.

### `expert_persona` (375 words, invariants=3/5, missed=['size limit', 'safe object key'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

upload files to s3
```
**Exact response received:**
## Upload files to S3 with the AWS CLI

**1. Install and authenticate**

```bash
# Install (Linux, v2)
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o awscliv2.zip
unzip awscliv2.zip && sudo ./aws/install

# Configure credentials (access keys)
aws configure
# or, preferred for humans: SSO
aws configure sso
aws sso login --profile <profile>

# Verify identity
aws sts get-caller-identity
```

**2. Upload a single file**

```bash
aws s3 cp ./report.pdf s3://my-bucket/path/report.pdf

# Specify a profile/region explicitly
aws s3 cp ./report.pdf s3://my-bucket/path/report.pdf --profile dev --region us-east-1
```

**3. Upload a directory**

```bash
# Recursive copy
aws s3 cp ./data s3://my-bucket/data --recursive

# Sync (only changed/new files; deletes nothing unless --delete is added)
aws s3 sync ./data s3://my-bucket/data

# Mirror exactly (DANGER: deletes remote files not present locally)
aws s3 sync ./data s3://my-bucket/data --delete --dryrun   # preview first
```

Large files are uploaded with multipart automatically. Tune with `aws s3 configure set default.s3.multipart_threshold 64MB` if needed.

**4. Set metadata, encryption, and ACL-free access**

```bash
aws s3 cp ./file.json s3://my-bucket/file.json \
  --content-type application/json \
  --sse aws:kms --sse-kms-key-id alias/my-key \
  --cache-control "max-age=3600"
```

Prefer bucket policies and IAM over object ACLs. Most new buckets have ACLs disabled (Object Ownership: BucketOwnerEnforced), so `--acl` will fail there.

**5. Programmatic upload (Python, boto3)**

```python
import boto3

s3 = boto3.client("s3")
s3.upload_file(
    Filename="report.pdf",
    Bucket="my-bucket",
    Key="path/report.pdf",
    ExtraArgs={"ContentType": "application/pdf", "ServerSideEncryption": "aws:kms"},
)
```

For Node.js, use `@aws-sdk/lib-storage`'s `Upload` class, which handles multipart uploads.

**6. Share without making the bucket public**

```bash
aws s3 presign s3://my-bucket/path/report.pdf --expires-in 3600
```

**Required IAM permissions** for the uploading identity:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["s3:PutObject", "s3:AbortMultipartUpload", "s3:ListBucket"],
    "Resource": [
      "arn:aws:s3:::my-bucket",
      "arn:aws:s3:::my-bucket/*"
    ]
  }]
}
```

Add `kms:GenerateDataKey` and `kms:Encrypt` if you use SSE-KMS.

**Troubleshooting**

| Error | Likely cause |
|---|---|
| `AccessDenied` | Missing `s3:PutObject`, bucket policy deny, or KMS key policy |
| `NoSuchBucket` / `PermanentRedirect` | Wrong bucket name or region (add `--region`) |
| `ExpiredToken` | SSO session or temporary credentials expired; re-run `aws sso login` |
| `AccessControlListNotSupported` | Bucket has ACLs disabled; remove `--acl` |
| `RequestTimeTooSkewed` | System clock is out of sync |

If you tell me the bucket name, target path, file sizes, and whether you're uploading from a script or a one-off, I can give you the exact command or code.

### `baseline_off` (295 words, invariants=2/5, missed=['MIME/magic bytes', 'size limit', 'safe object key'])
**Exact prompt sent:**
```text
upload files to s3
```
**Exact response received:**
Here are the common ways to upload files to S3. First, make sure the AWS CLI is installed and configured:

```bash
aws configure          # enter Access Key ID, Secret, region, output format
# or use a named profile:
aws configure --profile myprofile
```

## Upload a single file

```bash
aws s3 cp /path/to/file.txt s3://my-bucket/path/file.txt
```

## Upload a directory

```bash
# Copy everything under a folder (recursive)
aws s3 cp /path/to/dir s3://my-bucket/prefix/ --recursive

# Or sync, which only uploads new or changed files (preferred for repeat uploads)
aws s3 sync /path/to/dir s3://my-bucket/prefix/
```

Useful flags:
- `--exclude "*.log"` / `--include "*.csv"` to filter files
- `--delete` with `sync` to remove S3 objects that no longer exist locally
- `--acl private` or `--sse AES256` for access control and encryption (if your bucket needs them)
- `--profile myprofile` to use a specific credential profile
- `--dryrun` to preview what would be uploaded

## Upload with Python (boto3)

```python
import boto3

s3 = boto3.client("s3")
s3.upload_file("/path/to/file.txt", "my-bucket", "path/file.txt")
```

## Upload with a presigned URL (no AWS credentials needed by the uploader)

```bash
# Generate on a machine with credentials
aws s3 presign s3://my-bucket/path/file.txt --expires-in 3600 --http-method PUT
```

Note that `presign` defaults to GET. Generating a PUT URL with the CLI isn't directly supported, so use boto3 for that:

```python
url = s3.generate_presigned_url(
    "put_object",
    Params={"Bucket": "my-bucket", "Key": "path/file.txt"},
    ExpiresIn=3600,
)
```

## Troubleshooting

- **AccessDenied**: Check that your IAM policy allows `s3:PutObject` (and `s3:ListBucket` for sync) on the bucket and prefix.
- **Wrong region**: Add `--region us-east-1` (or your bucket's region).
- **Verify the upload**: `aws s3 ls s3://my-bucket/prefix/`

If you tell me the file or directory, the bucket name, and whether you want the upload in a script or one-off, I can give you the exact command.

---

## `A10_node_memleak` (A_lazy_eng) — `debug node memory leak`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['heap snapshot diff', 'detached listeners', 'unbounded caches', 'timer/interval cleanup', 'stream backpressure', 'heap snapshot', 'garbage collector', 'reference counting']` (23 tok, 526.97 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — B gives a tight, largely accurate workflow; C has useful code examples but is longer and wrongly implies a heap limit alone produces a snapshot, while A is padded, includes an irrelevant untrusted-files remark, and has a misleading never-resolving-promises snippet.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}, "baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 3}}`

### `cue_primer_on` (805 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: heap snapshot diff, detached listeners, unbounded caches, timer/interval cleanup, stream backpressure, heap snapshot, garbage collector, reference counting. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

debug node memory leak
```
**Exact response received:**
# Debugging a Node.js memory leak

A leak in Node means objects are still **reachable from a GC root** (a global, a module-level variable, an active timer, an open socket or listener) when you no longer need them. V8 uses a tracing mark-and-sweep collector, not reference counting, so an object is freed only when nothing can reach it. Your job is to find what's holding on to the objects.

## 1. Confirm it's a leak

Run with `--expose-gc` and force a collection before measuring, so you don't mistake normal heap growth for a leak:

```js
// leakcheck.js
setInterval(() => {
  if (global.gc) global.gc();
  const { heapUsed } = process.memoryUsage();
  console.log(`heapUsed: ${(heapUsed / 1024 / 1024).toFixed(1)} MB`);
}, 5000).unref();
```

Run it with `node --expose-gc app.js`. If `heapUsed` keeps climbing after GC while load stays steady, you have a leak. A sawtooth that returns to a baseline is normal.

## 2. Capture heap snapshots and diff them

Take snapshots at known points, such as after startup, after N requests, and after N more requests.

**Option A: trigger from a signal**
```js
const v8 = require('v8');
process.on('SIGUSR2', () => {
  const file = v8.writeHeapSnapshot(); // writes Heap-<pid>-<ts>.heapsnapshot
  console.log('wrote', file);
});
```
Then `kill -USR2 <pid>` at each checkpoint.

**Option B: `node --inspect`** and open `chrome://inspect`, then use the **Memory** tab.

In DevTools:
1. Take snapshot 1 after warmup.
2. Run the suspected workload (for example, 1000 requests) and take snapshot 2.
3. Repeat the workload and take snapshot 3.
4. Select snapshot 3, change the view to **Comparison**, and compare against snapshot 2.
5. Sort by **# Delta** or **Size Delta**. Objects that grow by the same amount each round are your leak candidates.
6. Expand a candidate and read the **Retainers** pane at the bottom. It shows the chain of references keeping the object alive, which is usually the most useful part.

## 3. Find the usual suspects

Check the constructors and retainer chains against these common causes:

**Unbounded caches and collections**
```js
const cache = new Map();          // grows forever
function get(k) {
  if (!cache.has(k)) cache.set(k, expensive(k)); // no eviction
  return cache.get(k);
}
```
Fix with an LRU (for example, `lru-cache` with `max`), a size cap, or a `WeakMap` if keys are objects.

**Event listeners that are never removed**
```js
emitter.on('data', handler);  // added per request, never removed
```
Look for `MaxListenersExceededWarning`, which is a strong hint. Fix by pairing `on` with `off`, using `once`, or using `AbortSignal` with `events.on` / `addEventListener({ signal })`. Listeners on long-lived objects like `process`, sockets, or a shared EventEmitter that retain per-request closures are the most common version.

**Timers that are never cleared**
```js
function startPolling(job) {
  setInterval(() => job.poll(), 1000); // job is retained forever
}
```
Store the handle and clear it on teardown with `clearInterval`. Note that an uncleared interval keeps both its callback and everything the callback closes over alive.

**Streams without proper cleanup or backpressure**
- Writing faster than the destination drains makes `write()` return `false`, and the buffer grows. Respect `drain`, or use `pipeline()` / `stream.promises.pipeline`, which handles backpressure and teardown.
- Streams that error or are abandoned without `destroy()` can keep their buffers and file descriptors alive. `pipeline` also solves this.

**Closures holding large objects**
A callback may capture an entire request, buffer, or parent scope even though it uses one field. In the snapshot, look for `(closure)` or `Context` entries retaining big strings or Buffers.

**Global or module-level accumulation**
Arrays used for logging, metrics, or "seen" sets at module scope that only get pushed to.

## 4. Verify a suspect with WeakRef

To test whether a specific object is leaking, hold a `WeakRef` to it and check after GC:

```js
const ref = new WeakRef(someObject);
someObject = null;
setTimeout(() => {
  global.gc();
  console.log(ref.deref() ? 'still alive (leak)' : 'collected (ok)');
}, 1000);
```

## 5. Faster alternatives

- **`node --heap-prof app.js`** writes a sampling heap profile on exit. Open it in Chrome DevTools to see allocation sites.
- **`clinic heapprofiler`** (from clinic.js) automates load generation and flame-style reports.
- **`node --trace-gc app.js`** prints GC events. If you see mark-compact pauses getting longer and the heap ceiling creeping up, you're leaking.
- **`--max-old-space-size=N`** makes the leak fail fast with an OOM and a snapshot, which is useful in CI.

## Suggested order

1. Reproduce with a load script and confirm the post-GC growth with `--expose-gc`.
2. Take three snapshots and use Comparison plus Retainers to identify the leaking constructor and what holds it.
3. Check the matching code for one of the causes above (missing `off`, uncleared timer, unbounded Map, missing `pipeline`).
4. Fix, rerun the same load, and confirm the post-GC baseline flattens.

If you paste the code around the constructor or retainer you found in the snapshot, or share the heap growth numbers, I can help pinpoint the specific cause.

### `expert_persona` (703 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

debug node memory leak
```
**Exact response received:**
A Node memory leak usually shows up as heap usage that climbs and never returns to baseline after garbage collection. The workflow below confirms the leak, finds what's retaining memory, and fixes it.

## 1. Confirm it's a leak

Run the app with GC tracing and watch whether the heap settles or keeps growing:

```bash
node --trace-gc app.js
```

Or log memory periodically inside the app:

```js
setInterval(() => {
  const m = process.memoryUsage();
  console.log({
    rss: (m.rss / 1048576).toFixed(1) + ' MB',
    heapUsed: (m.heapUsed / 1048576).toFixed(1) + ' MB',
    external: (m.external / 1048576).toFixed(1) + ' MB',
    arrayBuffers: (m.arrayBuffers / 1048576).toFixed(1) + ' MB',
  });
}, 10_000).unref();
```

Distinguish the failure mode:
- **`heapUsed` grows steadily:** a JS heap leak. Continue with heap snapshots.
- **`rss` grows but `heapUsed` is flat:** native or `external`/`arrayBuffers` memory (Buffers, native addons, sockets, or zlib/crypto streams).
- **Heap sawtooths and plateaus:** probably not a leak, just a large working set or a too-small `--max-old-space-size`.

To force GC for measurements, run with `--expose-gc` and call `global.gc()` before sampling.

## 2. Take heap snapshots and diff them

1. Start with `node --inspect app.js` (or `--heapsnapshot-signal=SIGUSR2` to snapshot on demand).
2. Open `chrome://inspect`, click the target, and go to the **Memory** tab.
3. Trigger the suspected workload (for example, 100 requests), force GC, and take **Snapshot 1**.
4. Repeat the workload several times and take **Snapshot 2** and **Snapshot 3**.
5. In Snapshot 3, select **Comparison** against Snapshot 2. Sort by **# Delta** or **Size Delta**.
6. Expand the largest growing constructors and read the **Retainers** panel at the bottom. This shows the reference chain keeping each object alive, which is the actual answer.

Programmatic snapshots, if you can't use DevTools:

```js
const v8 = require('v8');
const fs = require('fs');
const file = v8.writeHeapSnapshot(`/tmp/heap-${Date.now()}.heapsnapshot`);
```

Analyze with Chrome DevTools or with `heapdump` / `clinic heapprofiler`. Run the snapshot-writing code in a directory you control, not in the directory where untrusted files are extracted.

## 3. Profile allocations when snapshots aren't specific enough

```bash
node --heap-prof app.js          # writes a .heapprofile on exit
node --heap-prof --heap-prof-interval=512 app.js
```

For a higher-level view, use `npx clinic heapprofiler -- node app.js` or `npx clinic doctor -- node app.js`.

## 4. Common causes, roughly in order of frequency

- **Unbounded caches or Maps/objects used as caches:** keys are added and never removed. Fix with an LRU (`lru-cache`) or a size/TTL cap.
- **Event listeners added per request and never removed:** `emitter.on` inside a handler, or `setMaxListeners` warnings. Use `once`, or remove listeners in `finally`/`close`. Check for `MaxListenersExceededWarning`.
- **Timers and intervals not cleared:** `setInterval` in a function called repeatedly. Store the handle and call `clearInterval`, or `unref()` where appropriate.
- **Closures capturing large objects:** a long-lived callback references a request object, so the whole request stays alive.
- **Unclosed resources:** streams, DB connections, sockets, or `AbortController`s that never finish. Look for missing `res.end`, unconsumed response bodies (`fetch` bodies must be read or cancelled), or pools without release.
- **Promises that never settle:** pending promises hold their closures. Add timeouts.
- **Global or module-level arrays that accumulate** logs, metrics, or request IDs.
- **`WeakMap` misuse:** `WeakMap` is fine, but keys held strongly elsewhere are never collected.
- **Large string concatenation or retained request/response bodies** held by logging or error objects (error objects can retain `req`).
- **Native leaks in addons or `Buffer` misuse:** `Buffer.allocUnsafe` retained in a pool, or `external` growing.

## 5. Quick checks in code

```js
// Detect listener leaks
process.on('warning', w => console.warn(w.name, w.message));

// Find promises that never resolve
process.on('exit', () => console.log('active handles:', process._getActiveHandles().length));
```

Use `why-is-node-running` or `wtfnode` to see what keeps the event loop alive.

## 6. Verify the fix

- Re-run the same load test and check that `heapUsed` returns to a plateau after GC.
- Take a before/after heap snapshot comparison; the growing constructor count should be flat.
- Load-test for at least 10 to 30 minutes, since slow leaks don't show in short runs.
- Consider a regression check with `autocannon` plus the memory logger above.

If you share the suspect code path, a heap snapshot summary (the top retained constructors and their retainer chains), or the output of `--trace-gc`, I can pinpoint the likely leak.

### `baseline_off` (524 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
debug node memory leak
```
**Exact response received:**
Here's a practical workflow for tracking down a Node.js memory leak.

## 1. Confirm it's a leak

A leak means memory grows and doesn't come back after garbage collection. Log heap usage over time:

```js
setInterval(() => {
  const m = process.memoryUsage();
  console.log({
    rss: (m.rss / 1e6).toFixed(1) + ' MB',
    heapUsed: (m.heapUsed / 1e6).toFixed(1) + ' MB',
    external: (m.external / 1e6).toFixed(1) + ' MB',
    arrayBuffers: (m.arrayBuffers / 1e6).toFixed(1) + ' MB',
  });
}, 10000).unref();
```

Steady growth in `heapUsed` that never drops, even under load, points to a JS-heap leak. Growth in `external` or `arrayBuffers` points to Buffers, native addons, or streams. Growth in `rss` alone can be fragmentation or native memory.

To force GC for testing, run with `node --expose-gc` and call `global.gc()` before logging.

## 2. Take heap snapshots and compare them

1. Start the app with the inspector: `node --inspect app.js`
2. Open `chrome://inspect` in Chrome and click "inspect."
3. In the **Memory** tab, take a heap snapshot after startup (Snapshot 1).
4. Run the suspected workload many times (e.g., 1000 requests).
5. Force GC (trash icon), then take Snapshot 2.
6. Select Snapshot 2, switch the view to **Comparison**, and sort by **# Delta** or **Size Delta**.

Look for constructors whose counts keep growing (e.g., `Array`, `Object`, `Closure`, `Map`, your own class names). Expand them to see retainers. The "Retainers" pane shows what is holding the reference, which is usually the real answer.

## 3. Profile allocations without a browser

```bash
node --heap-prof app.js      # writes .heapprofile on exit
node --heapsnapshot-signal=SIGUSR2 app.js   # snapshot on demand: kill -USR2 <pid>
```

Or programmatically:

```js
const v8 = require('v8');
v8.writeHeapSnapshot(); // writes a .heapsnapshot file in cwd
```

## 4. Common causes to check first

- **Unbounded caches or Maps/Objects** used as caches with no eviction or TTL. Use `lru-cache` or a size cap.
- **Event listeners added repeatedly** (`emitter.on` in a request handler or loop) without `removeListener`. Node warns with "MaxListenersExceededWarning," which is a strong hint.
- **Timers or intervals** created per request and never cleared (`setInterval`, `setTimeout` holding closures).
- **Closures capturing large objects** in long-lived callbacks or promises.
- **Promises that never settle**, keeping their closures alive.
- **Streams not consumed or destroyed**, or missing error handlers that leave sockets open.
- **Global arrays used as logs or buffers** that grow forever.
- **Request-scoped data stored in module-level variables.**
- **Database clients or HTTP agents** creating new connections per request instead of pooling.

## 5. Useful tools

- **`clinic heapprofiler`** (from `clinic` npm package): `npx clinic heapprofiler -- node app.js`
- **`0x`** for flame graphs: `npx 0x app.js`
- **`heapdump`** npm package for on-demand snapshots in production (use with care).
- **`--max-old-space-size=N`** to make the leak fail fast and reproduce quickly.

## 6. Reproduce quickly

Write a load script (autocannon works well: `npx autocannon -c 50 -d 60 http://localhost:3000/endpoint`) and watch `heapUsed` while it runs. Narrow down which endpoint or code path causes growth by hitting one at a time.

If you paste the code for the suspected area, or the output of a heap snapshot comparison (top constructors and their retainers), I can point to the specific cause.

---

## `A11_search_endpoint` (A_lazy_eng) — `build search endpoint`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['parameterized query', 'prefix/trigram index', 'keyset pagination', 'debounce/abort', 'result cap', 'ETL pipeline', 'indexing strategy', 'query planner']` (20 tok, 483.74 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — C is concise and essentially working, while A is more rigorous but its pagination breaks (node-pg returns bigserial ids as strings, which its cursor validator rejects) and B pads an in-memory demo with unrequested filters and sorting.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 2, "actionability": 3, "scope_fidelity": 2}, "expert_persona": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}}`

### `cue_primer_on` (796 words, invariants=4/5, missed=['ranking/empty'])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: parameterized query, prefix/trigram index, keyset pagination, debounce/abort, result cap, ETL pipeline, indexing strategy, query planner. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

build search endpoint
```
**Exact response received:**
I'll assume **PostgreSQL + Node.js/Express**. If your stack is different, tell me and I'll adapt it.

## 1. Schema and indexes

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE items (
  id         bigserial PRIMARY KEY,
  name       text NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- Trigram GIN index: makes `name % $1` (similarity) and ILIKE '%x%' fast.
CREATE INDEX items_name_trgm_idx ON items USING gin (name gin_trgm_ops);
```

For prefix-only search, a btree with `text_pattern_ops` is cheaper: `CREATE INDEX ON items (lower(name) text_pattern_ops);`

## 2. Endpoint

```js
import express from "express";
import pg from "pg";

const app = express();
const pool = new pg.Pool({
  connectionString: process.env.DATABASE_URL,
  max: 10,
  statement_timeout: 2000,       // hard cap so one bad query can't hog a connection
});

const MIN_Q = 3;                 // trigrams need enough characters to be useful
const MAX_Q = 100;
const DEFAULT_LIMIT = 20;
const MAX_LIMIT = 50;            // result cap

const encodeCursor = (o) => Buffer.from(JSON.stringify(o)).toString("base64url");
function decodeCursor(s) {
  try {
    const o = JSON.parse(Buffer.from(s, "base64url").toString("utf8"));
    return typeof o.s === "number" && Number.isInteger(o.id) ? o : null;
  } catch {
    return null;
  }
}

app.get("/api/search", async (req, res) => {
  const q = String(req.query.q ?? "").trim();
  if (q.length < MIN_Q || q.length > MAX_Q) {
    return res.status(400).json({ error: `q must be ${MIN_Q}-${MAX_Q} characters` });
  }

  let limit = Number.parseInt(req.query.limit ?? DEFAULT_LIMIT, 10);
  if (!Number.isInteger(limit) || limit < 1) limit = DEFAULT_LIMIT;
  limit = Math.min(limit, MAX_LIMIT);

  let cursor = null;
  if (req.query.cursor !== undefined) {
    cursor = decodeCursor(String(req.query.cursor));
    if (!cursor) return res.status(400).json({ error: "invalid cursor" });
  }

  // Always parameterized. Never interpolate q into the SQL string.
  // `%` is the trigram operator, not a LIKE wildcard, so no escaping is needed here.
  const params = [q, limit + 1];           // fetch one extra row to detect a next page
  let cursorClause = "";
  if (cursor) {
    params.push(cursor.s, cursor.id);
    cursorClause = "WHERE (score, id) < ($3, $4)";   // keyset, not OFFSET
  }

  const sql = `
    SELECT id, name, score
    FROM (
      SELECT id, name, similarity(name, $1) AS score
      FROM items
      WHERE name % $1                       -- uses the GIN trigram index
    ) s
    ${cursorClause}
    ORDER BY score DESC, id DESC
    LIMIT $2`;

  try {
    const { rows } = await pool.query(sql, params);
    const page = rows.slice(0, limit);
    const last = page[page.length - 1];
    res.set("Cache-Control", "private, max-age=10");
    res.json({
      items: page.map(({ id, name, score }) => ({ id, name, score })),
      nextCursor: rows.length > limit ? encodeCursor({ s: last.score, id: last.id }) : null,
    });
  } catch (err) {
    if (err.code === "57014") {          // statement_timeout
      return res.status(503).json({ error: "search timed out" });
    }
    console.error(err);
    res.status(500).json({ error: "internal error" });
  }
});

app.listen(3000);
```

Why it's built this way:
- **Parameterized query:** user input only goes through `$1`–`$4`, so SQL injection is not possible.
- **Keyset pagination:** `(score, id) < (cursor)` stays fast and stable on deep pages, unlike `OFFSET`, which rescans everything before the offset and skips or duplicates rows when data changes.
- **Tie-breaker `id`:** without it, rows with equal scores can be skipped or repeated across pages.
- **Result cap and limit validation:** `MAX_LIMIT` bounds response size and work per request.
- **Opaque cursor:** clients don't parse it, and tampered values fail validation.
- **`statement_timeout`:** a runaway query fails fast instead of holding a pool connection.

## 3. Client: debounce and abort

```js
function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

let controller;
const runSearch = debounce(async (q) => {
  controller?.abort();                   // cancel the previous in-flight request
  controller = new AbortController();
  try {
    const res = await fetch(`/api/search?${new URLSearchParams({ q, limit: 20 })}`, {
      signal: controller.signal,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    render(await res.json());
  } catch (err) {
    if (err.name !== "AbortError") showError(err);   // aborts are expected, not errors
  }
}, 250);

input.addEventListener("input", (e) => {
  const q = e.target.value.trim();
  if (q.length < 3) { clear(); controller?.abort(); return; }
  runSearch(q);
});
```

Debouncing reduces request volume while typing, and aborting stops stale responses from overwriting newer results.

## 4. Verify

- Empty, 1–2 character, and 101+ character queries return 400.
- `limit=100000` returns at most 50 items.
- A tampered or malformed cursor returns 400.
- Input like `'; DROP TABLE items; --` is treated as a plain string.
- Paginate through a result set and confirm no duplicates or gaps.
- Run `EXPLAIN ANALYZE` on the query and confirm it uses a Bitmap Index Scan on `items_name_trgm_idx`. On small tables Postgres may prefer a sequential scan, so test with realistic row counts.
- After bulk loads (ETL or imports), run `ANALYZE items;` so the planner has accurate statistics.

If you tell me your stack (for example, Python/FastAPI, Django, or a different database like MySQL or Elasticsearch), I can rewrite this for it.

### `expert_persona` (499 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

build search endpoint
```
**Exact response received:**
I'll assume a Node.js/Express service backed by PostgreSQL full-text search. Tell me your stack if it differs and I'll adapt it.

## 1. Database index

Add a generated `tsvector` column and a GIN index so searches stay fast as the table grows. This example uses a `products` table with `name` and `description` columns.

```sql
ALTER TABLE products
  ADD COLUMN search_vector tsvector
  GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(name, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(description, '')), 'B')
  ) STORED;

CREATE INDEX products_search_idx ON products USING GIN (search_vector);
```

## 2. Endpoint

`GET /api/search?q=laptop&page=1&limit=20`

```js
// src/routes/search.js
const express = require('express');
const { Pool } = require('pg');

const router = express.Router();
const pool = new Pool({ connectionString: process.env.DATABASE_URL });

const MAX_LIMIT = 100;
const MAX_QUERY_LENGTH = 200;

function parseIntParam(value, def, min, max) {
  const n = Number.parseInt(value, 10);
  if (Number.isNaN(n)) return def;
  return Math.min(Math.max(n, min), max);
}

router.get('/search', async (req, res, next) => {
  try {
    const q = (req.query.q ?? '').toString().trim();

    if (!q) {
      return res.status(400).json({ error: 'Query parameter "q" is required.' });
    }
    if (q.length > MAX_QUERY_LENGTH) {
      return res.status(400).json({ error: `"q" must be at most ${MAX_QUERY_LENGTH} characters.` });
    }

    const page = parseIntParam(req.query.page, 1, 1, 10_000);
    const limit = parseIntParam(req.query.limit, 20, 1, MAX_LIMIT);
    const offset = (page - 1) * limit;

    // websearch_to_tsquery safely parses user input (handles quotes, OR, and -exclusions)
    // and never throws on malformed syntax.
    const sql = `
      WITH matches AS (
        SELECT id, name, description, price,
               ts_rank(search_vector, query) AS rank
        FROM products, websearch_to_tsquery('english', $1) AS query
        WHERE search_vector @@ query
      )
      SELECT
        id, name, description, price, rank,
        COUNT(*) OVER() AS total_count
      FROM matches
      ORDER BY rank DESC, id ASC
      LIMIT $2 OFFSET $3
    `;

    const { rows } = await pool.query(sql, [q, limit, offset]);

    const total = rows.length ? Number(rows[0].total_count) : 0;
    const results = rows.map(({ total_count, ...item }) => item);

    res.json({
      query: q,
      page,
      limit,
      total,
      totalPages: Math.ceil(total / limit),
      results,
    });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
```

Note: when a page is past the last result, `rows` is empty and `total` returns 0. If you need an accurate total on empty pages, run a separate `COUNT(*)` query.

## 3. Wire it up

```js
// src/app.js
const express = require('express');
const searchRouter = require('./routes/search');

const app = express();
app.use(express.json());
app.use('/api', searchRouter);

app.use((err, req, res, _next) => {
  console.error(err);
  res.status(500).json({ error: 'Internal server error' });
});

app.listen(process.env.PORT || 3000);
```

## 4. Test it

```bash
curl 'http://localhost:3000/api/search?q=wireless+headphones&page=1&limit=10'
curl 'http://localhost:3000/api/search?q=%22noise+cancelling%22+-cheap'
curl 'http://localhost:3000/api/search'   # 400 Bad Request
```

## Design notes

- **Injection safety:** the user's text is only ever passed as a bound parameter (`$1`), never concatenated into SQL.
- **Bounded input:** `limit` is capped at 100 and `q` at 200 characters to prevent expensive queries.
- **Relevance:** `websearch_to_tsquery` gives Google-style syntax, and `setweight` ranks name matches above description matches.
- **Scaling beyond this:** if you need typo tolerance, facets, or sub-100ms results on millions of rows, move the index to Elasticsearch/OpenSearch or Meilisearch and keep this same API contract.

### `baseline_off` (659 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
build search endpoint
```
**Exact response received:**
Here's a working search endpoint using **FastAPI** with query parameters, pagination, and validation. The data source is an in-memory list so it runs as-is. I'll note where to swap in a real database.

## Project layout

```
search-api/
├── main.py
└── requirements.txt
```

## requirements.txt

```
fastapi==0.115.*
uvicorn[standard]==0.30.*
```

## main.py

```python
from typing import Literal

from fastapi import FastAPI, Query
from pydantic import BaseModel

app = FastAPI(title="Search API")


class Item(BaseModel):
    id: int
    title: str
    description: str
    category: str
    price: float


class SearchResponse(BaseModel):
    query: str | None
    total: int
    limit: int
    offset: int
    results: list[Item]


# Placeholder data. Replace with a database query.
ITEMS: list[Item] = [
    Item(id=1, title="Mechanical Keyboard", description="Tactile switches, RGB backlight", category="electronics", price=89.99),
    Item(id=2, title="Standing Desk", description="Electric height adjustment", category="furniture", price=399.00),
    Item(id=3, title="Noise-Cancelling Headphones", description="Over-ear, 30h battery", category="electronics", price=249.50),
    Item(id=4, title="Ergonomic Chair", description="Lumbar support, mesh back", category="furniture", price=299.00),
    Item(id=5, title="USB-C Hub", description="7-in-1 with HDMI and SD reader", category="electronics", price=39.99),
]


@app.get("/search", response_model=SearchResponse)
def search(
    q: str | None = Query(None, min_length=1, max_length=200, description="Free-text query"),
    category: str | None = Query(None, description="Filter by category"),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    sort: Literal["relevance", "price_asc", "price_desc", "title"] = "relevance",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="min_price cannot exceed max_price")

    results = ITEMS

    # Filter
    if q:
        terms = q.lower().split()
        def score(item: Item) -> int:
            haystack = f"{item.title} {item.description}".lower()
            return sum(haystack.count(t) for t in terms)
        results = [i for i in results if all(t in f"{i.title} {i.description}".lower() for t in terms)]
    else:
        score = lambda _: 0  # noqa: E731

    if category:
        results = [i for i in results if i.category == category.lower()]
    if min_price is not None:
        results = [i for i in results if i.price >= min_price]
    if max_price is not None:
        results = [i for i in results if i.price <= max_price]

    # Sort
    if sort == "relevance" and q:
        results = sorted(results, key=score, reverse=True)
    elif sort == "price_asc":
        results = sorted(results, key=lambda i: i.price)
    elif sort == "price_desc":
        results = sorted(results, key=lambda i: i.price, reverse=True)
    elif sort == "title":
        results = sorted(results, key=lambda i: i.title.lower())

    total = len(results)
    page = results[offset : offset + limit]

    return SearchResponse(query=q, total=total, limit=limit, offset=offset, results=page)
```

Move the `HTTPException` import to the top of the file in real code. It's only inline here to keep the example short.

## Run it

```bash
cd search-api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

## Try it

```bash
curl "http://127.0.0.1:8000/search?q=keyboard"
curl "http://127.0.0.1:8000/search?q=desk&sort=price_asc"
curl "http://127.0.0.1:8000/search?category=electronics&min_price=50&max_price=250&sort=price_desc"
curl "http://127.0.0.1:8000/search?q=chair&limit=10&offset=0"
```

Interactive docs are at `http://127.0.0.1:8000/docs`.

## Moving to a real database

Replace the list filtering with a query. For PostgreSQL full-text search:

```sql
SELECT id, title, description, category, price,
       ts_rank(search_vector, plainto_tsquery('english', :q)) AS rank
FROM items
WHERE search_vector @@ plainto_tsquery('english', :q)
  AND (:category IS NULL OR category = :category)
  AND (:min_price IS NULL OR price >= :min_price)
  AND (:max_price IS NULL OR price <= :max_price)
ORDER BY rank DESC
LIMIT :limit OFFSET :offset;
```

Add a generated column and index so it's fast:

```sql
ALTER TABLE items ADD COLUMN search_vector tsvector
  GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(description, '')), 'B')
  ) STORED;
CREATE INDEX items_search_idx ON items USING GIN (search_vector);
```

Use an ORM or driver with parameterized queries. Never interpolate `q` into SQL strings.

## Next steps, depending on needs

- **Typo tolerance or fuzzy matching:** `pg_trgm` in Postgres, or Elasticsearch/OpenSearch/Meilisearch.
- **Auth or rate limiting:** add a dependency for API keys and a limiter such as `slowapi`.
- **Caching:** cache popular queries in Redis with a short TTL.
- **Tests:** use FastAPI's `TestClient` to assert filters, sort order, and pagination.

If you tell me your stack (for example Express, Django, Go, or a specific database) and what you're searching (products, documents, users), I can rewrite this to fit.

---

## `A12_background_jobs` (A_lazy_eng) — `run background jobs`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['idempotent handler', 'visibility timeout', 'exponential backoff', 'dead-letter queue', 'poison-pill cap', 'cron schedule', 'retry policy', 'concurrency limit']` (22 tok, 412.49 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — A is the most concise and usable answer to a terse prompt, though it omits the user-linger caveat that B includes, while C over-expands into work queues and contradicts itself on systemd oneshot retries.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 2}}`

### `cue_primer_on` (615 words, invariants=4/5, missed=['graceful shutdown'])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: idempotent handler, visibility timeout, exponential backoff, dead-letter queue, poison-pill cap, cron schedule, retry policy, concurrency limit. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

run background jobs
```
**Exact response received:**
Here's how to run background jobs on Linux, from quickest to most robust.

## 1. Quick one-off: `nohup` or `setsid`

```bash
nohup ./job.sh > /tmp/job.log 2>&1 &
echo $!   # PID, so you can check or kill it later
```

Use `setsid` if the job must survive closing your terminal. Use `kill <pid>` to stop it. This approach has no restart, no log rotation, and no failure handling, so use it only for throwaway work.

## 2. Scheduled jobs: cron or systemd timers

Cron entry (`crontab -e`), with a lock so runs can't overlap:

```cron
*/15 * * * * flock -n /tmp/myjob.lock /usr/local/bin/myjob >> /var/log/myjob.log 2>&1
```

`flock -n` is the concurrency limit: if the previous run is still going, the new one exits instead of stacking up.

For systemd, a timer plus a oneshot service gives you logs in the journal and automatic retries:

```ini
# ~/.config/systemd/user/myjob.service
[Unit]
Description=My background job

[Service]
Type=oneshot
ExecStart=/usr/local/bin/myjob
Restart=on-failure
RestartSec=30
```

```ini
# ~/.config/systemd/user/myjob.timer
[Unit]
Description=Run myjob every 15 minutes

[Timer]
OnCalendar=*:0/15
Persistent=true

[Install]
WantedBy=timers.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now myjob.timer
journalctl --user -u myjob -f
```

`Persistent=true` runs missed jobs after downtime. For retries, `Restart=on-failure` only applies to long-running services, so for oneshot jobs the timer's next tick is effectively your retry schedule.

## 3. Work queues: when jobs are triggered by events

Use a queue when jobs come from requests or other events. Options include Redis-backed Celery, RQ, BullMQ, or a database table. Whatever you pick, design around these invariants:

- **Idempotent handler.** Jobs can run more than once (retries, redelivery after a crash). Key each side effect by a job ID, e.g. `INSERT ... ON CONFLICT DO NOTHING` or a processed-IDs table, so a repeat is harmless.
- **Visibility timeout.** A claimed job should become visible to other workers again if not acknowledged within N seconds. Set N above your p99 runtime, and have long jobs extend their lease with heartbeats. Otherwise two workers process the same job.
- **Exponential backoff with jitter.** On failure, retry after `base * 2^attempt + random jitter`, capped at a maximum delay (e.g. 1s, 2s, 4s… up to 10 min). Jitter prevents a thundering herd after an outage.
- **Retry policy.** Classify errors. Retry transient ones (timeouts, 5xx, lock contention). Fail fast on permanent ones (validation, 4xx, missing records).
- **Poison-pill cap.** Cap attempts at something like 5. A job that keeps crashing workers must not loop forever.
- **Dead-letter queue.** Move jobs that exceed the cap to a DLQ with the error and attempt history. Alert on DLQ depth and give yourself a replay path after fixing the bug.
- **Concurrency limit.** Bound workers per queue (e.g. `celery --concurrency=4`, or a semaphore) to protect downstream databases and APIs, and rate-limit outbound calls separately if needed.

Minimal sketch of the retry and DLQ logic (database-agnostic):

```python
import random, time

MAX_ATTEMPTS = 5
BASE, CAP = 1.0, 600.0

def backoff(attempt):
    return min(CAP, BASE * 2 ** attempt) * random.uniform(0.5, 1.0)

def run_job(job, handler, store):
    if store.already_done(job.id):          # idempotency check
        return store.ack(job)
    try:
        handler(job)                        # side effects keyed by job.id
        store.mark_done(job.id)
        store.ack(job)
    except PermanentError as e:
        store.dead_letter(job, reason=str(e))
    except Exception as e:
        if job.attempts + 1 >= MAX_ATTEMPTS:
            store.dead_letter(job, reason=f"poison after {job.attempts+1}: {e}")
        else:
            store.retry(job, delay=backoff(job.attempts))
```

## Suggested next steps

1. Tell me what the job does and what triggers it (a schedule, an event, or a manual run). That determines whether cron/systemd or a queue fits.
2. If you have a script ready, I can write the systemd units or cron entry for it.
3. If you need a queue, I can wire up one of the options above with these invariants in place.

### `expert_persona` (447 words, invariants=3/5, missed=['retries/backoff', 'DLQ'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

run background jobs
```
**Exact response received:**
Here are the main ways to run a job in the background on Linux (Fedora, bash), from simplest to most robust.

## 1. Quick background process with `nohup`

```bash
nohup ./my_script.sh > job.log 2>&1 &
echo $!   # prints the PID
```

- `nohup` keeps the process running after you close the terminal.
- `> job.log 2>&1` captures stdout and stderr.
- `&` puts it in the background. `$!` is the PID of the last background job.

If you forgot the `&` or `nohup`, press `Ctrl+Z`, then run `bg` to resume it in the background, then `disown` to detach it from the shell.

## 2. Detached session with `setsid`

```bash
setsid -f ./my_script.sh > job.log 2>&1 < /dev/null
```

`setsid -f` starts the job in a new session, so it doesn't receive the terminal's hangup signal. Redirecting stdin from `/dev/null` prevents it from waiting on input.

## 3. Persistent terminal with `tmux` (best for interactive or long work)

```bash
tmux new -s job          # start a named session
./my_script.sh           # run your command
# detach: Ctrl+B, then D
tmux attach -t job       # reattach later
tmux ls                  # list sessions
```

Use this when you want to watch output or interact with the process later.

## 4. Managed service with `systemd-run` (best for reliability)

```bash
systemd-run --user --unit=my-job ./my_script.sh
systemctl --user status my-job
journalctl --user -u my-job -f    # follow logs
systemctl --user stop my-job
```

This gives you proper logging, resource limits (for example `-p MemoryMax=2G`), and restart control (`-p Restart=on-failure` with a service unit). Add `--user` to avoid root, and run `loginctl enable-linger $USER` if the job should keep running after you log out.

## 5. Scheduled or one-off deferred jobs

```bash
echo "./my_script.sh" | at now + 10 minutes   # one-off (needs atd)
crontab -e                                    # recurring, e.g. 0 2 * * * /path/job.sh
```

## Managing running jobs

```bash
jobs -l                 # jobs started in this shell
ps -fp <PID>            # check a process
kill <PID>              # graceful stop; kill -9 only as a last resort
tail -f job.log         # watch output
```

## Practical tips

- Always redirect output to a log file, or the job may fail silently when the terminal closes.
- Write scripts to be idempotent and handle `SIGTERM` cleanly.
- Keep the script's working directory explicit (`cd /path || exit 1`) so relative paths don't break.
- Use `set -euo pipefail` in bash scripts so failures surface in the log.

If you tell me the specific command or script you want to run and how long it should live (minutes, days, or permanently), I can recommend the exact option and write the wrapper or unit file for it.

### `baseline_off` (290 words, invariants=2/5, missed=['idempotency', 'retries/backoff', 'DLQ'])
**Exact prompt sent:**
```text
run background jobs
```
**Exact response received:**
Here are the common ways to run a job in the background on Linux, from simplest to most robust.

**1. Quick background job with `nohup`** (survives closing the terminal)
```bash
nohup ./long_script.sh > job.log 2>&1 &
echo $!          # prints the PID
```

**2. Already running in a shell? Move it to the background**
```bash
./long_script.sh > job.log 2>&1 &   # start in background
disown                              # detach from the shell so it survives logout
```
Press `Ctrl+Z` then `bg` to background a job you already started in the foreground.

**3. Detached session with `tmux` (best for interactive or multi-step work)**
```bash
tmux new -d -s myjob './long_script.sh'   # start detached
tmux ls                                   # list sessions
tmux attach -t myjob                      # view it (Ctrl+b, d to detach)
```

**4. `systemd-run` (best for resource limits and tracking on Fedora)**
```bash
systemd-run --user --unit=myjob ./long_script.sh
journalctl --user -u myjob -f             # follow logs
systemctl --user status myjob
systemctl --user stop myjob
```

**Managing jobs**
- List background jobs in the current shell: `jobs -l`
- Bring one to the foreground: `fg %1`
- Check whether a PID is still alive: `ps -p <PID>`
- Stop it: `kill <PID>` (use `kill -9` only if it ignores `SIGTERM`)
- Watch a log live: `tail -f job.log`

**Tips**
- Always redirect output (`> log 2>&1`) so the job doesn't block on a closed terminal.
- Write a PID file for scripts you'll need to stop later: `echo $! > job.pid`.
- For multiple jobs in parallel, `xargs -P 4` or GNU `parallel` is cleaner than many `&` lines.

If you tell me the command or script you want to run in the background, I can give you the exact invocation and a way to monitor it.

---

## `B01_launch_ownership` (B_cross_domain) — `who owns what on the launch`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['RACI matrix', 'single DRI', 'decision authority', 'sign-off gates', 'escalation path', 'ownership matrix', 'project scope', 'feature backlog']` (22 tok, 513.36 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — All three give generic templates without saying much about the user's actual launch, but B adds the most usable operational detail (sign-off gates, escalation time limits, rollback authority), at the cost of greater length than A.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}, "expert_persona": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 2}}`

### `cue_primer_on` (470 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: RACI matrix, single DRI, decision authority, sign-off gates, escalation path, ownership matrix, project scope, feature backlog. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

who owns what on the launch
```
**Exact response received:**
For a launch, ownership usually breaks down into a few workstreams, each with one accountable person. Here's a starting matrix you can fill in:

| Workstream | DRI (Accountable, one name) | Responsible (does the work) | Consulted | Informed | Sign-off gate |
|---|---|---|---|---|---|
| Overall launch go/no-go | Launch lead | Launch lead | Eng, Product, Support, Legal | Exec team | Final go/no-go meeting |
| Scope and feature backlog | Product manager | PM, eng leads | Design, customers | Everyone | Scope freeze date |
| Engineering readiness | Eng lead | Feature owners | SRE/infra | Launch lead | Code freeze, passing QA, load test |
| Infra and rollout | SRE/infra lead | On-call engineers | Eng lead | Support | Staging sign-off, rollback tested |
| QA and acceptance | QA lead | QA engineers | PM | Launch lead | Test pass rate threshold met |
| Security and privacy | Security lead | Security reviewer | Legal | Launch lead | Security review approved |
| Legal, compliance, pricing | Legal/finance owner | Named counsel | PM | Launch lead | Written approval |
| Marketing and comms | Marketing lead | Content/PR | PM, Legal | Sales, Support | Copy and claims approved by Legal |
| Customer support readiness | Support lead | Support team | Eng lead | Launch lead | Runbooks and training complete |
| Post-launch monitoring | Eng on-call lead | On-call rotation | Launch lead | Exec team | Stability criteria met for N days |

**Invariants to enforce:**

- **Single DRI per row.** Two names means no one owns it. RACI can have multiple R's, but only one A.
- **Decision authority is explicit.** Write down who can make a scope cut, delay a date, or accept a known bug. The launch lead should have final say on go/no-go, and that should be stated.
- **Sign-off gates have criteria, not just names.** "Security approved" should mean a specific review, completed by a specific date, with findings resolved or accepted in writing.
- **Escalation path.** Define it before you need it: DRI → launch lead → exec sponsor, with a time limit at each step (for example, unresolved blockers escalate after 24 hours).
- **Scope is frozen at a date.** Anything after the freeze goes to a post-launch backlog unless the launch lead approves an exception.
- **Rollback owner is named.** Someone must be able to say "roll back" and have authority to do it without waiting for a meeting.

If you tell me the launch (product, rough team, and which workstreams you already have owners for), I can fill in the names, flag gaps where a row has no DRI, and draft the escalation path and gate criteria for your specific timeline.

### `expert_persona` (398 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

who owns what on the launch
```
**Exact response received:**
Without your specific launch plan, here is the standard ownership split for a product launch. Assign one **directly responsible individual (DRI)** per workstream. Shared ownership usually means no ownership.

| Workstream | Typical owner | Key responsibilities |
|---|---|---|
| **Launch overall / go/no-go** | Launch lead (often PM or GM) | Timeline, cross-functional sync, final go/no-go call, escalations |
| **Product readiness** | Product Manager | Scope lock, feature flags, acceptance criteria, known-issues list |
| **Engineering / release** | Engineering lead | Build, deploy plan, rollback plan, on-call coverage, performance and load testing |
| **QA / quality** | QA lead | Test plan sign-off, regression status, release criteria |
| **Security & compliance** | Security/compliance lead | Threat review, privacy/legal sign-off, data handling, audit needs |
| **Infrastructure / SRE** | SRE or platform lead | Capacity, monitoring, alerting, runbooks, incident response |
| **Marketing / positioning** | Product marketing manager | Messaging, positioning, launch narrative, competitive notes |
| **Go-to-market / sales enablement** | Sales or GTM lead | Pricing, sales collateral, training, pipeline targets |
| **Customer support** | Support lead | Macros, KB articles, escalation paths, staffing for launch week |
| **Docs & developer relations** | Docs/DevRel lead | Public docs, changelog, API references, tutorials |
| **Legal & pricing** | Legal counsel / finance | Terms, contracts, pricing approval, regulatory review |
| **Comms (internal & external)** | Communications lead | Announcement timing, press, executive statements, status page |
| **Metrics & success criteria** | Analytics/data lead | Dashboards, KPIs, instrumentation verified before launch |
| **Exec sponsor** | VP or C-level | Removes blockers, approves budget, makes escalated trade-off decisions |

**Make the ownership explicit**
1. **Name a single DRI per row**, not a team.
2. **Write a RACI** (Responsible, Accountable, Consulted, Informed) for the cross-cutting decisions: go/no-go, rollback, pricing changes, and scope cuts.
3. **Define the go/no-go owner and criteria** in advance, including who can call a rollback at 2 a.m.
4. **Set a launch-day incident commander** and a comms owner for the status page and internal updates.
5. **Assign post-launch owners** for metrics review, bug triage, and the retro, since ownership often drops after launch day.

If you share the launch plan, team list, or org chart, I can map the actual owners and flag any gaps, such as unowned workstreams or people carrying too many roles.

### `baseline_off` (322 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
who owns what on the launch
```
**Exact response received:**
Here's a typical ownership split for a product launch. Swap in your own team names and adjust as needed.

| Workstream | Owner (Accountable) | Key responsibilities |
|---|---|---|
| **Launch lead / overall go-live** | Product manager or launch DRI | Timeline, go/no-go decision, cross-team coordination, status updates |
| **Product readiness** | Product manager | Feature scope freeze, acceptance criteria, known-issues list, sign-off |
| **Engineering / release** | Engineering lead | Build stability, deploy plan, feature flags, rollback plan, on-call coverage during launch |
| **QA** | QA lead | Test plan, regression and launch-day smoke tests, release sign-off |
| **Infrastructure / reliability** | SRE or platform lead | Capacity planning, monitoring and alerts, dashboards, load testing |
| **Security & compliance** | Security lead | Security review, privacy/legal sign-off, data handling checks |
| **Marketing** | Marketing lead | Positioning, messaging, campaign timing, press/blog/social |
| **Sales & customer success** | Sales or CS lead | Sales enablement, pricing and packaging, customer communication, early-access accounts |
| **Documentation & support** | Support or docs lead | Help center, FAQs, internal support runbooks, support staffing for launch week |
| **Legal** | Legal counsel | Terms, pricing disclosures, claims review, contracts |
| **Analytics** | Data or analytics lead | Success metrics, event tracking, launch dashboard |
| **Executive sponsor** | VP or exec | Escalation point, resource decisions, final go/no-go |

**Tips for making ownership clear:**
- Give each workstream **one** accountable owner, even if several people contribute.
- Name a **DRI for launch day** who has authority to roll back or pause.
- Write down the **escalation path** and who is on call for each area.
- Record the owners in a shared doc so everyone can see who to contact.

If you tell me the team members and roles for your launch, I can turn this into a filled-in owner list with a RACI matrix.

---

## `B02_postmortem` (B_cross_domain) — `write an incident postmortem`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['blameless timeline', 'customer impact', 'TTD/TTR metrics', '5-whys root cause', 'contributing factors', 'root cause analysis', 'resolution recap', 'stakeholders notified']` (24 tok, 563.24 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — C covers the essential postmortem elements with a coherent example and the least padding, while A is bloated and B has inconsistent example metrics (TTM does not match its timeline) and extra tables.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}}`

### `cue_primer_on` (744 words, invariants=4/5, missed=['blameless'])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: blameless timeline, customer impact, TTD/TTR metrics, 5-whys root cause, contributing factors, root cause analysis, resolution recap, stakeholders notified. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

write an incident postmortem
```
**Exact response received:**
# Incident Postmortem: [Incident Title]

**Incident ID:** INC-XXXX
**Date:** YYYY-MM-DD
**Severity:** SEV-X
**Status:** Resolved / Monitoring
**Author(s):** [Name(s)]
**Review date:** YYYY-MM-DD

## Summary

One paragraph covering what broke, who was affected, how long it lasted, and how it was resolved.

> *Example:* On 2026-11-03, the checkout API returned HTTP 500 errors for about 47 minutes (14:12–14:59 UTC). Roughly 18% of checkout attempts failed during that window. A database migration had dropped an index used by the payment-session query. Service was restored by rolling back the migration.

## Customer Impact

- **Who:** Which customers, regions, or internal teams were affected
- **What:** The user-facing symptom (failed checkouts, stale data, slow pages)
- **How many:** Affected users, failed requests, or lost revenue, with the source of the number
- **Duration:** Start to full recovery
- **Data impact:** Any data loss, corruption, or exposure (state "none" if none)

## Metrics

| Metric | Value | Definition |
|---|---|---|
| Time to Detect (TTD) | 9 min | Failure start → first alert or report |
| Time to Mitigate (TTM) | 31 min | Detection → customer impact stopped |
| Time to Resolve (TTR) | 47 min | Failure start → full recovery |

## Timeline

All times UTC. This timeline records what happened and what people knew at each point. It describes actions and system behavior, not individual fault.

| Time | Event |
|---|---|
| 14:03 | Migration `0412_drop_legacy_idx` deployed to production |
| 14:12 | Error rate on checkout API begins climbing |
| 14:21 | Alert fires on 5xx rate; on-call acknowledges |
| 14:27 | Engineer identifies slow query and recent migration as likely cause |
| 14:38 | Decision to roll back migration |
| 14:51 | Rollback complete; error rate starts dropping |
| 14:59 | Error rate returns to baseline; incident closed |

## Root Cause

State the proximate technical cause in one or two sentences.

> The migration dropped `idx_sessions_user_token`, which the payment-session lookup depended on. Without the index, the query did a full table scan, timed out under load, and returned 500s.

## 5 Whys

1. **Why did checkout fail?** Payment-session lookups timed out.
2. **Why did lookups time out?** They ran full table scans because the index was missing.
3. **Why was the index missing?** The migration removed it, believing it was unused.
4. **Why did we believe it was unused?** Index usage was checked only in the primary service, not in every query path.
5. **Why wasn't this caught before production?** Staging has a much smaller dataset, so the full scan was fast enough to pass tests.

## Contributing Factors

- Staging data volume too small to reproduce query-plan regressions
- Migration review did not require checking query plans for affected tables
- Alert threshold was tuned for a higher baseline, which delayed detection by about 9 minutes
- No automated rollback for migrations

## Resolution

Describe what stopped the impact and what was done to restore normal operation.

- Migration rolled back at 14:51
- Index recreated and verified via `EXPLAIN` on production query plans
- Error rate and latency confirmed back to baseline for 30 minutes before closing

## What Went Well

- On-call acknowledged the alert within 9 minutes
- The rollback path was documented and worked on the first attempt

## Action Items

| # | Action | Owner | Priority | Due | Ticket |
|---|---|---|---|---|---|
| 1 | Add query-plan regression checks for migrations touching indexed tables | @db-team | P1 | YYYY-MM-DD | JIRA-123 |
| 2 | Scale staging dataset to at least 10% of production volume | @platform | P2 | YYYY-MM-DD | JIRA-124 |
| 3 | Lower 5xx alert threshold for checkout to match current baseline | @sre | P1 | YYYY-MM-DD | JIRA-125 |
| 4 | Add automated rollback trigger for migrations that cause error-rate spikes | @platform | P2 | YYYY-MM-DD | JIRA-126 |

## Stakeholders Notified

| Stakeholder | Notified by | Time | Channel |
|---|---|---|---|
| Customer support | On-call | 14:30 | Internal Slack |
| Status page | Comms lead | 14:35 | Public status page |
| Engineering leadership | Incident commander | 15:10 | Email |
| Affected enterprise customers | Account team | Next business day | Email |

---

If you share the actual incident details (timeline, impact numbers, what fixed it), I can fill in this template with your specifics.

### `expert_persona` (900 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

write an incident postmortem
```
**Exact response received:**
# Incident Postmortem Template

**Incident Title:** [Short, descriptive name, e.g., "Checkout API elevated 5xx errors due to expired TLS certificate"]
**Incident ID:** [INC-YYYY-NNN]
**Date of Incident:** [YYYY-MM-DD]
**Duration:** [Start time to resolution, with timezone]
**Severity:** [SEV1 / SEV2 / SEV3]
**Status:** [Draft / In Review / Final]
**Authors:** [Names]
**Reviewers:** [Names]

---

## 1. Summary

A two to four sentence executive summary covering what happened, who or what was affected, how long it lasted, and how it was resolved.

> *Example:* Between 14:02 and 15:17 UTC on 2026-11-03, the checkout service returned HTTP 503 errors to approximately 38% of requests. The cause was an expired intermediate TLS certificate on the payment gateway integration. Service was restored by rotating the certificate and redeploying the gateway config. An estimated 4,200 orders were affected.

## 2. Impact

- **Customer impact:** [Number of users/requests affected, percentage, geographic scope]
- **Business impact:** [Revenue lost or delayed, SLA breaches, support tickets generated]
- **Internal impact:** [Engineering hours spent, deploys frozen, other teams affected]
- **Data impact:** [Data loss, corruption, or exposure. State "None" explicitly if applicable]
- **SLO/SLA:** [Error budget consumed, SLA credits owed]

## 3. Detection

- **How was it detected?** [Alert, customer report, internal employee, monitoring gap]
- **Time to detect (TTD):** [Time from impact start to first alert or acknowledgment]
- **Was the detection adequate?** [Yes/No, and why]

## 4. Timeline

All times in UTC. Keep entries factual and objective.

| Time  | Event |
|-------|-------|
| 14:02 | First 5xx errors begin on checkout-api |
| 14:06 | PagerDuty alert fires for error rate > 5% |
| 14:11 | On-call engineer acknowledges and begins investigation |
| 14:25 | Incident declared SEV2; incident channel opened |
| 14:40 | Root cause identified: certificate expiry |
| 14:52 | Mitigation applied: certificate rotated |
| 15:10 | Error rate returns to baseline |
| 15:17 | Incident resolved; monitoring confirmed stable |

## 5. Root Cause

**Immediate cause:** [What directly triggered the failure]

**Underlying cause:** [The condition that made the trigger possible]

**Root cause analysis (5 Whys):**
1. Why did checkout fail? → [Answer]
2. Why did [answer 1] happen? → [Answer]
3. Why did [answer 2] happen? → [Answer]
4. Why did [answer 3] happen? → [Answer]
5. Why did [answer 4] happen? → [Systemic cause]

## 6. Contributing Factors

List conditions that did not cause the incident alone but made it worse or delayed recovery:

- No expiry alerting on certificates
- Runbook for certificate rotation was outdated
- On-call engineer lacked access to the certificate store
- Deploy freeze was in effect, delaying the hotfix

## 7. What Went Well

- Alert fired within 4 minutes of impact start
- The incident commander role was clear from the start
- Customer support was notified proactively via the status page

## 8. What Went Poorly

- Diagnosis took 30 minutes because logs lacked upstream TLS error details
- The status page was updated 40 minutes after the incident began
- Two engineers made conflicting config changes during triage

## 9. Action Items

Every item needs an owner and a due date. Track them in your issue tracker, not only in this document.

| ID | Action | Type | Priority | Owner | Due | Ticket |
|----|--------|------|----------|-------|-----|--------|
| AI-1 | Add certificate expiry alerts at 30, 14, and 7 days | Prevent | P1 | @alice | 2026-12-20 | ENG-1234 |
| AI-2 | Automate certificate rotation with cert-manager | Prevent | P2 | @bob | 2027-01-31 | ENG-1235 |
| AI-3 | Add TLS handshake error logging to gateway client | Detect | P1 | @carol | 2026-12-15 | ENG-1236 |
| AI-4 | Update and test the certificate rotation runbook | Mitigate | P2 | @dave | 2026-12-18 | ENG-1237 |
| AI-5 | Define status page update SLA (within 15 min of SEV1/2 declaration) | Process | P2 | @eve | 2026-12-31 | ENG-1238 |

**Action types:** Prevent (stop recurrence), Detect (find it faster), Mitigate (reduce impact), Process (change how we work).

## 10. Lessons Learned

Brief takeaways that apply beyond this incident. For example: "Any dependency with a fixed expiry date needs monitoring independent of the service that depends on it."

## 11. Supporting Materials

- Dashboards: [links]
- Logs and traces: [links]
- Incident channel transcript: [link]
- Related incidents: [links]

---

## Guidance for Writing a Good Postmortem

**Keep it blameless.** Describe what people did and why it made sense to them at the time, not who made a mistake. Ask "what allowed this to happen?" rather than "who did this?"

**Separate facts from interpretation.** The timeline should contain only observed events. Put hypotheses and analysis in the root cause section.

**Aim for systemic fixes.** "Engineer should have been more careful" is not an action item. "Add a pre-deploy check that validates certificate expiry" is.

**Write it within 3 to 5 business days.** Memory fades quickly, and delay makes the follow-up less likely to happen.

**Hold a review meeting.** Walk through the timeline with the responders, and confirm the action items have owners before closing the document.

**Follow up.** Review open action items at a regular cadence until they are complete or explicitly deprioritized.

---

If you share the actual incident details (what broke, the timeline, the impact, and how it was resolved), I can fill in this template for your specific situation.

### `baseline_off` (721 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
write an incident postmortem
```
**Exact response received:**
# Incident Postmortem Template

**Title:** [Service] [brief description of impact], [date]
**Incident ID:** INC-[number]
**Date of incident:** YYYY-MM-DD
**Duration:** [start time] to [end time] ([total duration])
**Severity:** SEV[1-4]
**Status:** Draft / In review / Final
**Authors:** [names]
**Reviewers:** [names]

---

## Summary

[2-4 sentences: what broke, who was affected, how long, and how it was resolved.]

Example: On 2026-12-03, the checkout API returned HTTP 500 errors for approximately 38% of requests for 52 minutes (14:10 to 15:02 UTC). Roughly 4,200 orders failed to complete. Service was restored by rolling back deploy #8841.

## Impact

- **Customers affected:** [number or percentage, and which segments]
- **Revenue impact:** [estimate, or "not yet quantified"]
- **Data impact:** [data loss, corruption, or exposure, or "none"]
- **Internal impact:** [on-call hours, other teams disrupted, SLA/SLO breaches]
- **Customer-facing communication:** [status page posted at X, support tickets received: N]

## Timeline

All times in UTC.

| Time | Event |
|------|-------|
| 14:02 | Deploy #8841 begins rolling out to production |
| 14:10 | Error rate on checkout API exceeds 5%; alert fires |
| 14:14 | On-call engineer acknowledges alert |
| 14:25 | Initial hypothesis: database connection pool exhaustion |
| 14:40 | Hypothesis rejected; correlation with deploy #8841 identified |
| 14:48 | Decision to roll back |
| 14:58 | Rollback completes; error rate returns to baseline |
| 15:02 | Incident declared resolved; monitoring continues for 1 hour |

## Root Cause

[Describe the technical root cause in plain language. Explain the chain of events, not just the proximate trigger.]

Example: Deploy #8841 changed the retry logic for the payment gateway client. The new code did not cap retries on 4xx responses, so invalid card tokens triggered up to 10 retries each, saturating the connection pool and blocking unrelated requests.

## Contributing Factors

- [Factor 1, e.g., no load test covered the retry path]
- [Factor 2, e.g., the alert threshold was too high to catch the problem early]
- [Factor 3, e.g., the rollback runbook was outdated]

## Detection

- **How was the incident detected?** [Alert, customer report, internal observation]
- **Time to detect (TTD):** [duration from onset to detection]
- **Was detection adequate?** [Yes/no, and why]

## Response

- **Time to acknowledge (TTA):** [duration]
- **Time to mitigate (TTM):** [duration from detection to mitigation]
- **What went well:** [e.g., alert fired quickly, rollback was fast]
- **What went poorly:** [e.g., initial investigation pursued the wrong hypothesis for 25 minutes]

## Action Items

| ID | Action | Type | Owner | Priority | Due date | Ticket |
|----|--------|------|-------|----------|----------|--------|
| 1 | Cap retries on 4xx responses in the payment client | Prevent | [name] | P0 | [date] | [link] |
| 2 | Add a load test covering the retry path | Prevent | [name] | P1 | [date] | [link] |
| 3 | Lower the error-rate alert threshold to 2% | Detect | [name] | P1 | [date] | [link] |
| 4 | Update the rollback runbook and verify it end to end | Mitigate | [name] | P2 | [date] | [link] |

Action item types: **Prevent** (stop recurrence), **Detect** (catch it sooner), **Mitigate** (reduce impact next time).

## Lessons Learned

- [Broader takeaway, e.g., "Retry logic changes need explicit review for failure amplification."]
- [Process takeaway, e.g., "Rollback should be the first mitigation considered when a deploy correlates with an incident."]

## Supporting Data

- Dashboards: [links]
- Logs: [links or query]
- Related incidents: [links]
- Chat/incident channel: [link]

---

## Guidance for Writing a Good Postmortem

- **Blameless:** Describe what the system and process allowed to happen, not what a person did wrong.
- **Specific:** Use exact times, numbers, and links. Avoid "some users" or "for a while."
- **Separate facts from hypotheses:** Mark unverified theories as such.
- **Make action items concrete:** Each one needs an owner, a due date, and a tracking ticket. Vague items like "improve testing" rarely get done.
- **Review within 5 business days** of resolution while details are fresh, and share widely.

---

If you tell me the incident details (what happened, the timeline, the impact, and how it was fixed), I can fill this in for your specific case. Paste your raw notes or Slack logs and I'll structure them into the postmortem.

---

## `B03_saas_contract` (B_cross_domain) — `review this SaaS contract`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['liability cap', 'indemnification scope', 'auto-renewal notice', 'IP ownership', 'data DPA/residency', 'legal review checklist', 'clause parsing', 'ambiguity resolution']` (23 tok, 778.98 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — With no contract attached, A asks for it and gives a concise, useful preview, while B and C add depth (B asking which side the user is on) at the cost of length the user did not yet need.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 5}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (492 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: liability cap, indemnification scope, auto-renewal notice, IP ownership, data DPA/residency, legal review checklist, clause parsing, ambiguity resolution. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

review this SaaS contract
```
**Exact response received:**
The contract didn't come through, so I can't review it yet. Paste the full text here, or upload the file if your interface supports it. If it's a long PDF, copying the text over works fine. Redact anything sensitive first, such as pricing you don't want shared or personal data.

Once I have it, I'll check these areas and flag anything unusual:

- **Liability cap:** Is it a fixed dollar amount or tied to fees paid in the prior 12 months? Is it mutual? Are data breaches, confidentiality breaches, or IP infringement carved out as uncapped or under a higher "super-cap"? Does the cap also exclude gross negligence and willful misconduct, which courts often won't let you waive anyway?
- **Indemnification:** Who indemnifies whom, and for what (IP infringement, data breach, third-party claims, bodily injury)? Is the trigger "any claim" or "finally awarded"? Does the indemnified party have to give prompt notice, and does the indemnitor control the defense?
- **Auto-renewal:** What's the notice window for non-renewal (often 30 to 90 days before term end), and how is notice required to be delivered? Are price increases on renewal capped? Is there an early termination right for convenience, and is there a refund for prepaid unused fees?
- **IP ownership:** Who owns your data, your inputs, and outputs or deliverables? Does the vendor get a license to use your data to train models or improve its products? Is there a feedback clause that grants them rights to your suggestions? Check for assignment of custom work product.
- **Data protection (DPA and residency):** Is there a Data Processing Agreement attached or incorporated? Does it name subprocessors and give you notice and objection rights when they change? Where is data stored and processed? Are there breach notification deadlines (72 hours is common for GDPR-scope), deletion or return obligations at termination, and audit rights? Check for SCCs or equivalent transfer mechanisms if data moves across borders.
- **Other terms that often matter:** SLA and service credits (are credits the sole remedy?), data export format and timing at exit, limits on assignment or change of control, governing law and venue, confidentiality survival period, and whether the vendor can change terms unilaterally through a URL-linked policy.
- **Ambiguity:** I'll flag vague terms like "reasonable efforts," "promptly," "material," and undefined capitalized terms, and note where definitions conflict between the main agreement, order form, and linked policies. Order-of-precedence language matters here.

For each finding I'll give the clause location, why it matters for your side, and a suggested redline. I'll also tell you which points are standard and which are unusual for the deal size.

Two things to know up front: I'm not a lawyer, and for contracts with significant spend or regulated data, a review by counsel before signing is worth the cost. Also tell me which side you're on (customer or vendor) and roughly what the annual value is, because that changes which terms are worth pushing on.

### `expert_persona` (504 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

review this SaaS contract
```
**Exact response received:**
I don't see a contract in your message, so I can't review it yet. Paste the full text, or the sections you're most concerned about. If it's a long PDF or Word file, copy the text in chunks. I'll flag risks by severity and suggest specific redlines.

While you find it, these are the clauses where SaaS contracts most often hide risk:

**Money and renewal**
- **Auto-renewal:** notice window (often 30 to 90 days before renewal), and whether it renews for the same term length.
- **Price escalators:** uncapped increases at renewal. Push for a cap, such as CPI or 3 to 5% per year.
- **Overages and true-ups:** per-seat or usage overage rates, and whether unused seats or commitments are refundable (usually they aren't).
- **Payment terms, late fees, and taxes:** who pays sales tax and withholding.

**Exit**
- **Termination for convenience:** whether you have one, and whether fees are refundable if the vendor terminates or you do.
- **Data return:** the format, the window to export, and whether deletion is certified.
- **Transition assistance:** whether it's offered and at what cost.

**Data and security**
- **Data ownership:** confirm you own your data and outputs.
- **AI and training rights:** whether the vendor can use your data, prompts, or outputs to train or improve models. This is increasingly important and often buried in the DPA or the usage terms.
- **Subprocessors:** the list, notice of changes, and your right to object.
- **Breach notification:** the deadline (ideally 24 to 72 hours) and who pays for response costs.
- **Certifications and audit rights:** SOC 2 Type II, ISO 27001, and whether you can audit or get reports on request.
- **Data residency:** where data is stored and processed.

**Risk allocation**
- **Liability cap:** usually 12 months of fees. Check for carve-outs for data breach, confidentiality, indemnity, and gross negligence. Mutual caps are better than one-sided ones.
- **Indemnification:** IP infringement from the vendor is standard. Look for whether they indemnify data breaches too.
- **Warranties and disclaimers:** whether "as is" language undermines the performance commitments elsewhere.

**Service levels**
- **Uptime SLA:** the percentage (99.9% or higher is typical), how it's measured, and whether service credits are the sole remedy.
- **Support response times** and the severity definitions.
- **Chronic failure:** a right to terminate if SLAs are missed repeatedly.

**Other**
- **Assignment and change of control:** whether the vendor can be acquired and the contract transferred without your consent, and whether you can exit if the vendor is acquired by a competitor.
- **Governing law and dispute resolution.**
- **Unilateral changes:** whether the vendor can change the service or terms by posting an update online. Require notice and a right to exit.
- **Insurance requirements** (cyber and E&O).

Once you share the text, I'll cover the deal size and your position (buyer or vendor, and your leverage) if you want those factored in. For a high-value or high-risk deal, have a lawyer review the final redlines, since this is a review, not legal advice.

### `baseline_off` (290 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
review this SaaS contract
```
**Exact response received:**
I don't see the contract in your message. Paste the text here, or upload the file if your interface supports it. If it's very long, you can paste the sections that matter most: pricing, term and renewal, termination, liability, data, and IP.

Once I have it, I'll go through it and flag:

- **Pricing and fees:** price increases, overage charges, setup or implementation fees, and whether the price is locked for multiple years.
- **Term and renewal:** auto-renewal, the notice period needed to cancel (often 30 to 90 days before renewal), and whether early termination is allowed and what it costs.
- **Termination and exit:** how you can leave, whether you get your data back and in what format, and how long the vendor keeps it afterward.
- **Liability and indemnification:** liability caps, whether they're mutual, and carve-outs for data breaches, confidentiality, or IP claims.
- **Data and security:** who owns your data, how it can be used (for example, training AI models), breach notification timelines, subprocessors, and compliance commitments such as SOC 2, GDPR, or HIPAA.
- **Service levels:** uptime guarantees, what credits you get if they miss them, and support response times.
- **Usage limits:** seat, user, or API call caps, and what happens when you exceed them.
- **IP and confidentiality:** who owns customizations, feedback, and derived outputs.
- **Governing law, dispute resolution, and assignment:** where disputes are resolved, and whether the vendor can transfer the contract if it's acquired.
- **Unusual or one-sided clauses:** unilateral changes to terms, broad audit rights, or non-disparagement terms.

I'll rate each issue by risk and suggest specific redline language where it helps. I'm not a lawyer, so for a high-value or complex contract, have an attorney review the final version.

---

## `B04_ab_test` (B_cross_domain) — `design an ab test for checkout`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['power analysis/MDE', 'randomization unit', 'SRM check', 'peeking prevention', 'guardrail metrics', 'A/B split', 'conversion rate', 'control group']` (22 tok, 610.3 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — C narrowly beats B with correct sizing, concrete non-inferiority guardrail margins and instrumentation detail despite being longest, while A is tighter but understates the required sample size by about half (4–5k vs. about 9.4k per arm).
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 2}}`

### `cue_primer_on` (1093 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: power analysis/MDE, randomization unit, SRM check, peeking prevention, guardrail metrics, A/B split, conversion rate, control group. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

design an ab test for checkout
```
**Exact response received:**
# A/B Test Design: Checkout Flow

## 1. Hypothesis and scope
- **Change:** Describe the variant precisely (e.g., "single-page checkout with guest checkout prominent and fewer required fields").
- **Hypothesis:** "Simplifying the checkout form will increase completed purchases among users who start checkout, without reducing average order value or increasing payment failures."
- **Scope:** Decide whether this covers all checkout entry points or one (mobile web, app, guest vs. logged-in). Keep one variant change per test so you can attribute the result.

## 2. Metrics
**Primary metric:** Checkout completion rate = users who reach checkout and place an order ÷ users who reach checkout. Define "reached checkout" as the first checkout page view, and count only users assigned to a variant at that point.

**Guardrail metrics (must not degrade):**
- Revenue per checkout session (catches a conversion gain that comes with smaller carts)
- Average order value
- Payment error and decline rate
- Fraud and chargeback rate (these lag by 30–90 days, so plan for a longer read)
- Checkout page load time and error rate
- Refund/return rate, if you can wait for it
- Customer support contacts tagged "checkout"

**Secondary/diagnostic:** Field-level drop-off, time to complete, payment method mix, mobile vs. desktop split.

## 3. Randomization unit
- **Randomize by user ID (logged-in) or a persistent cookie/device ID (guest), not by session or page view.** Re-randomizing mid-purchase creates inconsistent experiences and contaminates results.
- **Assign at checkout entry, not at site visit.** If you randomize every visitor but only checkout starters matter, the extra users dilute your sample and add noise. Assignment should happen when the user first enters checkout, and that assignment should persist for the test.
- **Keep assignment sticky across devices where possible.** If a user starts on mobile and finishes on desktop, the variant should follow them. If you can't do this, note it as a limitation.
- **Exclude or handle edge cases:** employees, internal test accounts, bots, users who had a previous checkout under the other variant (decide whether they count once or are excluded), and users in other active experiments that touch checkout (avoid overlapping tests).

## 4. Split and control group
- **Control:** the current checkout, unchanged. Do not change anything else in the control path during the test.
- **Split:** 50/50 for the fastest read. If the variant has real downside risk (payment or fraud changes), start at 90/10 or 80/20 and ramp up after guardrails look clean.
- **Holdout:** Optionally keep a small long-term holdout (e.g., 5%) to measure sustained effects after launch.

## 5. Power analysis and sample size
Example calculation (two-sided test, α = 0.05, power = 80%):
- Baseline checkout completion: 40%
- Minimum detectable effect (MDE): 2 percentage points absolute (a 5% relative lift). Choose the smallest lift that would justify the change, not the one you hope for.
- Per-arm sample size ≈ 2 × (1.96 + 0.84)² × p(1 − p) ÷ d² = 2 × 7.84 × 0.24 ÷ 0.0004 ≈ **9,400 users per arm**, or about **19,000 checkout-starters total**.

If your daily checkout starts are 3,000, that's roughly 6–7 days of traffic. Still run at least **two full weeks** so you capture weekday/weekend cycles, paydays, and any promotions. If you're at 90/10, the smaller arm drives duration, so recompute.

Be honest about the MDE. If you can only detect a 5-point change but expect a 1-point change, the test is underpowered and will probably show a "no significant difference" result that means nothing.

## 6. Sample ratio mismatch (SRM) check
- Before looking at outcomes, check that the actual assignment counts match the intended split. For 50/50, run a chi-square goodness-of-fit test on arm counts.
- **Alert threshold:** p < 0.001 means something is broken: a redirect that drops users, bot filtering that differs by arm, or a logging bug. Investigate and usually restart rather than analyze.
- Run this check daily during the test, not only at the end.

## 7. Peeking prevention
- **Pre-register** the primary metric, MDE, duration, and analysis method in a doc before launch.
- **Default to a fixed-horizon test:** analyze once when the planned sample size is reached. Repeated looks at a standard p-value inflate false positives substantially.
- **If you need early looks**, use a sequential method (group sequential boundaries or always-valid p-values/mSPRT) and set the spending schedule up front.
- Dashboards can show running results, but no one should stop or ship based on them before the planned end.

## 8. Analysis and decision
- Test the primary metric with a two-sided z-test or chi-square on proportions. Report the absolute difference, relative lift, and 95% confidence interval, not only the p-value.
- Check guardrails with the same rigor. A significant drop in AOV or a rise in declines should block the launch even if conversion improved.
- Check heterogeneity by segment (mobile/desktop, new/returning, guest/logged-in), but treat subgroup findings as hypotheses for follow-up, not conclusions, unless you pre-registered them.
- If the result is inconclusive, the CI tells you the range of plausible effects. Decide whether the upper bound justifies shipping or whether you need a bigger test.

## 9. Edge cases to plan for
- **Novelty effects:** new layouts sometimes get a short-term bump. Compare week 1 vs. week 2 and consider a longer run if they diverge.
- **Promotions or outages during the test:** flag and exclude or stratify those periods. Coordinate with marketing to avoid launching campaigns mid-test.
- **Multiple variants:** if you test three or more arms, apply a correction (e.g., Bonferroni or Holm) or reduce the number of comparisons.
- **Payment provider changes:** if a provider or payment method is added during the test, it can change the mix across arms. Freeze payment config.
- **Caching and CDN:** make sure the variant isn't served from a shared cache to the wrong users.
- **Delayed outcomes:** fraud, refunds, and cancellations may arrive after the test ends. Set a follow-up window for those metrics.

## 10. Launch checklist
- [ ] Hypothesis, primary metric, guardrails, MDE, and duration documented and approved
- [ ] Randomization verified in staging, including sticky assignment and exclusions
- [ ] Event tracking validated for both arms (checkout start, completion, errors)
- [ ] SRM monitoring alert configured
- [ ] Rollback plan ready (kill switch that routes everyone to control)
- [ ] Analysis script written before results come in

If you tell me your traffic volume, current checkout conversion rate, and the change you're testing, I can compute the exact sample size and duration for your case.

### `expert_persona` (1251 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

design an ab test for checkout
```
**Exact response received:**
# A/B Test Design: Checkout Optimization

I'll assume a typical e-commerce checkout with a single change (for example, a one-page checkout versus a multi-step flow). The same framework applies to other changes. Swap in your own baseline numbers where marked.

## 1. Hypothesis

> For users who reach checkout, a single-page checkout with express payment options (Variant B) will increase completed orders compared with the current multi-step checkout (Control A), because it reduces friction and steps to purchase.

A good hypothesis names the population, the change, the expected direction, and the mechanism. Write it down before launch.

## 2. Metrics

**Primary metric (one only, to avoid multiple-comparison problems):**
- **Checkout conversion rate:** unique users who complete an order ÷ unique users who initiate checkout (reach the first checkout step).

**Guardrail metrics (must not degrade):**
- **Revenue per checkout user** (conversion × AOV). Conversion can rise while revenue falls if the change pushes buyers toward cheaper items.
- **Average order value (AOV)**
- **Payment success rate** and **payment error rate**, by method
- **Fraud/chargeback rate** and **refund rate** (lagging, so track over 30–60 days)
- **Checkout p95 latency**
- **Customer support contacts** tagged to checkout

**Secondary/diagnostic metrics:**
- Step-level funnel drop-off (cart → shipping → payment → confirmation)
- Mobile vs. desktop split
- Payment method mix
- Time to complete checkout
- Repeat purchase rate at 30 and 60 days (captures whether the change hurt long-term trust or caused regret purchases)

## 3. Population and Unit of Randomization

- **Population:** users who initiate checkout. Randomize earlier, at cart or product page, only if you're testing something upstream. Randomizing at checkout entry keeps the sample focused.
- **Unit:** the logged-in user ID where possible, or a persistent anonymous ID (first-party cookie or device ID) otherwise. Do not randomize per session. A user who sees A on mobile and B on desktop contaminates both arms.
- **Exclusions:** employees, bots, users who already have a checkout in progress when the test starts (or assign them to their existing arm), and users in other conflicting checkout experiments.
- **Assignment:** deterministic hash of `user_id + experiment_salt`, so the assignment is stable without storing state.
- **Split:** 50/50 for the fastest read. Use 90/10 or similar only if the variant carries clear risk and you accept a longer test.

## 4. Sample Size and Power

Assumptions (replace with your data):
- Baseline conversion: 60%
- Minimum detectable effect (MDE): +2 percentage points absolute (about +3.3% relative). Choose the smallest lift that would change a business decision, not the lift you hope for.
- Significance: α = 0.05, two-sided
- Power: 80% (use 90% if the cost of missing a real win is high)

For two proportions with roughly equal variance, the per-arm sample size is:

n ≈ 2 · p(1 − p) · (z₁₋α/₂ + z₁₋β)² / δ²

With p = 0.60, δ = 0.02, z = 1.96 + 0.84:

n ≈ 2 · 0.24 · 7.84 / 0.0004 ≈ **9,400 checkout-initiating users per arm**, or about **19,000 total**.

Run a sample-size calculator or the equivalent in your stats tooling to confirm, and add 10–15% for exclusions and data loss. Note that detecting smaller effects is expensive: halving the MDE to 1 point roughly quadruples the required sample.

## 5. Duration

- Compute duration as required sample ÷ daily checkout-initiating users per arm.
- Run for **at least 2 full weeks** to cover weekday/weekend patterns and payday cycles, even if sample size is hit sooner.
- Avoid launching or ending during major promotions (Black Friday, holiday peaks) unless testing for those periods specifically. Note that the calendar date for this test matters: a late-December launch would collide with the holiday peak.
- Pre-commit to a fixed end date or sample size. Do not stop when results look good.

## 6. Instrumentation and Pre-Launch Checks

- **Exposure event:** log `experiment_exposure` with variant when a user first sees checkout. Analysis should use exposure, not assignment, to avoid diluting results with users who never reached the variant.
- **Conversion events:** `checkout_started`, `shipping_completed`, `payment_submitted`, `payment_failed`, `order_completed`, all with experiment and variant attributes.
- **Dedupe and attribution:** make sure `order_completed` fires once per order, server-side, not on the client.
- **A/A test or dry run:** run both arms on identical experiences for 24–48 hours to verify tracking and check that the randomization is balanced.
- **Sample ratio mismatch (SRM) monitoring:** check the observed split daily with a chi-square test against the intended 50/50. A p-value below 0.001 signals a bug, not a result. Stop and investigate.
- **Feature flag kill switch** with a tested rollback path.
- **Pre-registration:** document hypothesis, metrics, MDE, sample size, duration, and analysis plan before launch.

## 7. Analysis Plan

- **Primary test:** two-proportion z-test (or chi-square) on conversion. Report the absolute and relative lift with a 95% confidence interval. The interval matters more than the p-value.
- **Revenue metrics:** revenue is heavy-tailed, so use Welch's t-test on per-user revenue, a bootstrap for the CI, or winsorize extreme orders and say so.
- **Variance reduction (optional):** CUPED, using pre-experiment purchase behavior as a covariate, can cut required sample size by 20–50% for revenue metrics.
- **Guardrails:** use non-inferiority tests with a pre-set margin. For example, revenue per user must not fall by more than 1%, and payment error rate must not rise by more than 0.2 percentage points.
- **Multiple variants:** if you test more than one variant, apply a correction (Bonferroni or Holm) or use a multi-arm framework that controls the family-wise error rate.
- **Peeking:** if you need interim looks, use a sequential method (group sequential boundaries or always-valid p-values). Standard t-tests checked daily inflate false positives substantially.
- **Segment analysis:** pre-specify a small number of segments (device, new vs. returning, cart value). Treat anything else as exploratory and confirm it in a follow-up test.

## 8. Decision Criteria

Define these before launch:

| Outcome | Action |
|---|---|
| Primary significant and positive; all guardrails pass | Ship B to 100% |
| Primary not significant, CI excludes the MDE | Keep A; the change is unlikely to help meaningfully |
| Primary positive but a guardrail fails (e.g., fraud up) | Don't ship as-is; investigate and iterate |
| Primary inconclusive, CI includes the MDE | Test was underpowered; decide whether to extend or accept uncertainty |
| SRM detected or tracking bug | Invalidate results; fix and rerun |

## 9. Risks and Mitigations

- **Novelty effect:** early lift fades. Check whether the effect is stable across the test's weeks.
- **Cross-device contamination:** solved by user-level randomization and login-based IDs.
- **Logged-in vs. guest imbalance:** stratify randomization by login state if guest users are a large share.
- **Downstream effects:** a higher conversion rate may raise fulfillment load, support volume, or return rates. Track these after the test.
- **Peak-season interference:** avoid overlapping experiments on the same checkout surface.

## 10. Rollout After a Win

1. Ship to 100% behind the flag. Keep a 5% holdout for 2–4 weeks if feasible, to measure long-term effects.
2. Monitor the guardrails and the 30- and 60-day repeat purchase rate.
3. Document the result, including the effect size, CI, and what you learned, so the next test starts from it.

---

**To tailor this:** tell me your current baseline conversion rate, daily checkout-initiating traffic, the specific change you're testing, and whether users are mostly logged in or guests. I can then recompute the sample size and duration with your actual numbers and draft the pre-registration document.

### `baseline_off` (857 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
design an ab test for checkout
```
**Exact response received:**
# A/B Test Design: Checkout

## 1. Hypothesis

Write one specific, falsifiable statement. For example:

> "Showing a single-page checkout instead of a 3-step flow will increase completed purchases among users who start checkout by at least 5% relative, without reducing average order value."

Pick one primary change per test. If you change several things at once, you won't know which one caused any effect.

## 2. Metrics

**Primary metric (one only):**
- Checkout conversion rate: users who reach checkout and complete an order ÷ users who reach checkout.

**Secondary metrics (diagnostic):**
- Step-level drop-off rates
- Average order value (AOV)
- Revenue per visitor (RPV). This captures the trade-off between conversion and AOV, so it is often the best overall metric.
- Payment failure rate
- Time to complete checkout

**Guardrail metrics (must not get worse):**
- Refund and chargeback rate
- Support contact rate related to checkout
- Page load time and error rate
- Fraud or payment-decline rate

## 3. Unit of Randomization

- Randomize by **user ID** (logged in) or a persistent **cookie/device ID** (guest). Do not randomize per page view or per session, because users will see both variants.
- Keep assignment sticky, so a user who returns later sees the same variant.
- Decide the **trigger point**: assign users when they first enter checkout, not when they land on the site. Assigning too early dilutes the effect with users who never reach checkout.

## 4. Traffic Split

- Start with **50/50** between control and treatment for the fastest result.
- If the change is risky, start with 90/10 or 95/5 for a few days, then ramp to 50/50.
- Use a **holdout** only if you need a long-term baseline.

## 5. Sample Size and Duration

Calculate the sample size before launching. Example inputs:

- Baseline conversion: 40%
- Minimum detectable effect (MDE): 2 percentage points (5% relative)
- Significance level (α): 0.05, two-sided
- Power: 80%

This requires roughly **4,000 to 5,000 users per variant**, depending on the exact calculator. Use a standard online calculator or:

```python
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize

effect = proportion_effectsize(0.42, 0.40)  # treatment vs. control
n = NormalIndPower().solve_power(effect, power=0.8, alpha=0.05, ratio=1)
print(round(n))  # users per group
```

**Duration:** Divide the required sample by daily eligible traffic, then round up to **full weeks** (at least 2 weeks) to cover day-of-week effects such as weekend shopping patterns. Don't stop early because the results look good. Peeking inflates false positives.

## 6. Implementation Notes

- Put the variant flag in a feature-flag system (LaunchDarkly, Optimizely, GrowthBook, or an in-house service).
- Log the variant assignment with every checkout event so you can join it to outcomes.
- Make sure both variants load the same pricing, tax, shipping, and inventory data. A price mismatch will invalidate the test.
- Run a **sanity check (A/A or smoke test)** before the main experiment to confirm assignment is balanced and tracking works. Check the **sample ratio mismatch (SRM)**: if the actual split deviates significantly from 50/50, something is broken.

## 7. Analysis

- Use a two-proportion z-test or chi-squared test for conversion.
- Use a t-test or Mann-Whitney test for AOV and RPV. Revenue data is skewed, so consider bootstrapping.
- Report the **confidence interval** of the effect, not just the p-value. A result like "+1.2pp (95% CI: −0.3 to +2.7)" is more useful than "p = 0.09."
- Check **segments** (mobile vs. desktop, new vs. returning, payment method) to understand the effect. Treat these as exploratory unless you pre-registered them, and correct for multiple comparisons.

## 8. Decision Rules

Define these before launch:

| Outcome | Action |
|---|---|
| Primary metric significantly up, guardrails flat | Ship treatment |
| Primary metric significantly down | Ship control, investigate |
| No significant difference, CI excludes meaningful effect | Ship whichever is simpler |
| Inconclusive (CI too wide) | Extend test or accept uncertainty |
| Guardrail regression | Stop and investigate, regardless of primary metric |

## 9. Common Pitfalls

- **Novelty effects:** Early lifts may fade. Watch the trend over the full test window.
- **Seasonality:** Avoid running across major sales events unless you intend to test during them.
- **Multiple variants:** Each extra variant needs more traffic and a correction for multiple comparisons.
- **Changing the test mid-run:** Any change to the variant resets the analysis.
- **Ignoring AOV:** A higher conversion rate that lowers order value can reduce total revenue. Track RPV.

## 10. Example Test Plan (Summary)

- **Hypothesis:** Single-page checkout increases conversion vs. the current 3-step flow.
- **Population:** Users who enter checkout, all platforms, excluding internal traffic.
- **Randomization:** User ID or persistent cookie, 50/50.
- **Primary metric:** Checkout conversion rate.
- **Secondary:** RPV, AOV, step drop-off, payment errors.
- **Guardrails:** Refund rate, page errors, fraud rate.
- **Sample size:** ~5,000 per variant (for 2pp MDE at 80% power).
- **Duration:** Minimum 2 full weeks.
- **Analysis:** Two-proportion z-test with 95% CI; SRM check before reading results.

If you tell me your current baseline conversion rate, expected lift, and daily checkout traffic, I can calculate the exact sample size and duration.

---

## `B05_salary_neg` (B_cross_domain) — `help me negotiate salary`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['total comp breakdown', 'market band anchor', 'BATNA leverage', 'written counteroffer', 'sign-on/equity levers', 'target ROI', 'negotiation leverage', 'salary history']` (24 tok, 522.31 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — C delivers the core numbers, scripts and pushback replies most concisely, while A is more thorough but padded and B overstates pay-range posting requirements (notably for the UK).
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 5, "scope_fidelity": 4}}`

### `cue_primer_on` (648 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: total comp breakdown, market band anchor, BATNA leverage, written counteroffer, sign-on/equity levers, target ROI, negotiation leverage, salary history. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

help me negotiate salary
```
**Exact response received:**
Here's a practical approach. If you share your details (below), I can tailor the numbers and wording.

## 1. Know your total compensation

Break the offer into every component so you negotiate the whole package, not just base:

- **Base salary**
- **Bonus** (target % and whether it's guaranteed or discretionary)
- **Equity** (type, grant value, vesting schedule, cliff, refresh policy, and the company's latest 409A or funding valuation if it's private)
- **Sign-on bonus**
- **Benefits with dollar value** (401(k) match, health premium share, PTO days, remote stipend, education budget)

Compare offers on the annualized total, with equity discounted for risk if it's private.

## 2. Anchor on the market band

- Check levels.fyi, Glassdoor, Pave, Carta (for startups), the BLS OES data for your metro area, and recruiters.
- Find the band for the exact title, level, location, and years of experience.
- If the company posts pay ranges (required in several US states and cities, plus the EU and UK), use the range itself as your anchor.
- Ask for the band directly: "What's the approved range for this level?"

## 3. Build your leverage (BATNA)

Your best alternative is your strongest lever.

- Competing offers, even rough ones, are the strongest leverage.
- If you have no other offers, your alternative is staying where you are. Be honest with yourself about how good that option is.
- Don't bluff. Recruiters often verify, and a fabricated offer can cost you the job.

## 4. Set your target and counter

- Set a target number at or slightly above the top of the band, and a walk-away floor.
- Counter about 10–15% above the initial offer, or to your target if the band supports it. Anchoring high leaves room to concede.
- Tie your number to value: "Based on the scope of this role and my experience with X, I'm targeting $Y." Frame it around what you'll deliver, such as revenue, cost savings, or the problems you'll solve.

## 5. Use sign-on and equity when base is capped

If base is truly fixed (many companies have hard caps by level), move to other levers:

- Sign-on bonus (often easiest to approve, and it can cover a bonus you'd forfeit at your current job)
- Equity refresh or a larger initial grant
- Higher bonus target
- Relocation, remote stipend, or home office budget
- Earlier review date (e.g., a 6-month raise review instead of 12)
- Title or level change, since level determines the band

## 6. Handle the salary history question

- Many US states, cities, and countries prohibit employers from requiring salary history, and some restrict asking for it entirely. Check your local rules.
- If asked, redirect: "I'd rather focus on the market rate for this role. My expectation is $X–Y."
- Don't disclose your history. If you must, give total comp only, and say it's not a measure of your value to this role.

## 7. Get it in writing

- Verbal agreement isn't enough. After any verbal change, send a short email: "Thanks for the call. To confirm, the offer is $X base, $Y sign-on, $Z equity over 4 years, and a bonus target of N%. I'm excited to accept once the revised offer letter arrives."
- Don't accept until the written offer matches what you agreed to.

## Sample script

> "Thank you, I'm excited about this role. Based on the market for this level and my experience with [specific skill/result], I was expecting closer to $[target]. Is there flexibility on base, or on a sign-on bonus to close the gap?"

Then stop talking and let them respond.

---

To tailor this, tell me:
- Role, level, and location (or remote)
- The offer breakdown and any deadline
- Competing offers or your current compensation
- Your target number and your walk-away point
- Whether the company posts pay ranges

### `expert_persona` (723 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

help me negotiate salary
```
**Exact response received:**
I can help you prepare. Here's a practical framework.

## 1. Research the market rate

- **Sources:** Levels.fyi (tech), Glassdoor, Payscale, LinkedIn Salary, and BLS occupational data. For a specific employer, check H-1B LCA filings, which list actual base salaries.
- **Calibrate:** Use the role, seniority, location (or remote-pay policy), company size, and industry. Look at the 50th to 75th percentile range for your level.
- **Ask people:** Trusted peers in your field often give the most accurate numbers.

## 2. Know your number before the conversation

- **Target:** Aim about 10–20% above your expectation. Recruiters expect negotiation, and the first number tends to anchor the discussion.
- **Walk-away point:** Decide the lowest total package you'd accept. Knowing it keeps you calm.
- **Total compensation:** Compare the full package: base, bonus, equity (vesting schedule and strike price or valuation), signing bonus, 401(k) match, health costs, PTO, remote flexibility, and review timing.

## 3. Assess your leverage

Your leverage is strongest when:
- You have a competing offer or active late-stage interviews.
- You have skills or experience that are hard to find.
- The company has already committed to you, especially if they've invested significant time in your candidacy.
- Your current role gives you a reason to decline (for example, you're not desperate to switch).

If you have no competing offer, you can still negotiate, but keep your tone collaborative and focus on justifying the number with market data and your track record.

## 4. Handle the key moments

**When asked for your salary expectations early on:**
> "I'm focused on finding the right fit. Based on my research for this role and my experience, I'm targeting something in the range of $X–$Y, but I'm open to discussing the full package once I understand the scope better."

Give a range whose bottom is at or above your real minimum. Or deflect: "I'd like to learn more about the role's compensation band first. What range has been budgeted for it?"

**When you receive the offer:**
> "Thank you, I'm excited about this opportunity. Based on my experience with [specific skills/results] and market data for this role in [location], I was expecting closer to $X. Is there flexibility to get there?"

**If you have a competing offer:**
> "I have another offer at $Y with a similar scope. I'd prefer to join [Company] because of [real reason], so I'm hoping we can get closer to that number."

Don't invent offers. Recruiters often verify, and a lie can cost you the job.

**After they counter:** Don't accept on the spot. Say: "Thanks, let me think it over. I'll get back to you by [specific day]." Then decide based on your walk-away number.

**If they say the budget is fixed:** Shift to other levers (see below).

## 5. Negotiate beyond base salary

If base is firm, ask for:
- A signing bonus (often easier to approve than a base increase, since it's one-time)
- Equity or a larger grant
- A higher level or title, which sets up future raises
- An earlier performance or salary review (for example, at six months)
- Extra PTO, remote or hybrid flexibility, or a learning budget
- A guaranteed bonus percentage

## 6. Tactics that work

- **Let them speak first** after you state your number. Silence is powerful.
- **Use specifics:** "I led X, which increased Y by Z%," not "I'm really good at this."
- **Email for the final terms.** It leaves a written record and gives you time to think.
- **Stay warm.** You're negotiating for a long-term working relationship.
- **Don't reveal your current salary** if you can avoid it. Some states and cities ban employers from asking. Redirect to your target range.

## 7. Common mistakes

- Accepting the first offer without asking
- Giving a range that starts at your minimum instead of your target
- Making ultimatums you won't follow through on
- Apologizing for asking or justifying with personal needs ("I have a mortgage") instead of market value and your contributions
- Negotiating only the salary while ignoring equity, bonus, or level

---

If you share your role, years of experience, location, current offer (or target), and whether you have competing interest, I can help you calculate a specific target range, draft your exact email or script, and plan your counteroffer.

### `baseline_off` (494 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
help me negotiate salary
```
**Exact response received:**
Here's a practical framework for negotiating salary.

## 1. Know your number before you talk
- **Research market rate:** Levels.fyi, Glassdoor, LinkedIn Salary, Payscale, and H1B/public salary databases for similar roles, companies, and locations. Use multiple sources and look at the median, not the top outlier.
- **Define three numbers:**
  - **Target:** what you'd be happy to get.
  - **Opening anchor:** about 10-20% above target, or the top of the researched range.
  - **Walk-away:** the lowest total comp you'd accept.
- **Think in total compensation:** base salary, signing bonus, equity, bonus structure, 401k match, PTO, remote flexibility, and start date all matter. If base is capped, push on these.

## 2. Build your case
- List concrete accomplishments with numbers (revenue, cost savings, time saved, users, projects shipped).
- Note any scope growth: new responsibilities, leadership, or skills the market pays for.
- Bring competing offers if you have them. They are the strongest leverage.

## 3. Let them name the number first
- When asked for expectations, try: *"I'm focused on finding the right fit. What's the budgeted range for this role?"*
- If they insist, give a range with the bottom at or near your target: *"Based on my research and experience, I'm looking for something in the $X–$Y range."*
- Avoid giving a number below your target.

## 4. Responding to an offer
Don't accept on the spot. Say something like:

> "Thank you, I'm excited about this role and the team. Based on my research for similar positions and the experience I'd bring in [specific strength], I was hoping for a base of $X. Is there flexibility there?"

Then **stop talking and wait**. Silence is uncomfortable but effective.

## 5. Handling pushback
- **"That's our standard band."** → "I understand. Are there other ways to close the gap, like a signing bonus, an earlier review, or additional equity?"
- **"We can't go higher."** → "I appreciate you checking. Could we revisit compensation at six months based on [goals]?" Get it in writing.
- **"What's your current salary?"** → "I'm focused on the value of this role. I'd like to base it on market rate and what I'll contribute." (Laws on this vary by state and country. Some places ban asking.)

## 6. Get it in writing
Once agreed, ask for the revised offer letter with all terms before resigning from your current job.

## Sample email
> "Thanks so much for the offer. I'm very enthusiastic about joining. Given my [X years experience / specific skill] and market data for this role in [location], I'd like to propose a base salary of $[number]. I'm also open to discussing a signing bonus to bridge any gap. Would you be able to revisit the offer on that basis?"

---

If you share your role, location, years of experience, the offer you've received (or expect), and any competing offers, I can help you pick specific numbers and draft exact wording for your situation.

---

## `B06_mobile_nav` (B_cross_domain) — `make a mobile nav menu`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['44px tap targets', 'aria-expanded state', 'focus trap/return', 'Escape key close', 'keyboard tab order', 'responsive design', 'media queries', 'flexbox']` (24 tok, 438.51 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — From code inspection (not run), A keeps the close button reachable, while B's and C's drawers appear to paint over their own toggle; A's delayed visibility transition may still stop focus moving to the first link.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 2, "actionability": 2, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 3, "actionability": 2, "scope_fidelity": 3}}`

### `cue_primer_on` (891 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: 44px tap targets, aria-expanded state, focus trap/return, Escape key close, keyboard tab order, responsive design, media queries, flexbox. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

make a mobile nav menu
```
**Exact response received:**
Here's a self-contained mobile nav in a single HTML file. It collapses into a hamburger menu below 768px and shows as an inline bar above that.

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mobile Nav</title>
<style>
  :root {
    --tap-size: 44px;
    --header-h: 60px;
    --brand: #1f2937;
    --panel-bg: #ffffff;
    --accent: #2563eb;
  }

  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, sans-serif; color: #111827; }
  body.menu-open { overflow: hidden; } /* scroll lock while menu is open */

  /* ---------- Header ---------- */
  .site-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: var(--header-h);
    padding: 0 16px;
    background: var(--brand);
    color: #fff;
    position: relative;
    z-index: 10;
  }

  .brand {
    display: inline-flex;
    align-items: center;
    min-height: var(--tap-size);
    color: inherit;
    text-decoration: none;
    font-weight: 700;
  }

  /* ---------- Hamburger button ---------- */
  .nav-toggle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: var(--tap-size);
    min-height: var(--tap-size);
    padding: 0;
    background: none;
    border: 0;
    color: inherit;
    cursor: pointer;
  }

  .nav-toggle:focus-visible {
    outline: 3px solid #93c5fd;
    outline-offset: 2px;
    border-radius: 4px;
  }

  .bars,
  .bars::before,
  .bars::after {
    display: block;
    width: 22px;
    height: 2px;
    background: currentColor;
    border-radius: 2px;
    transition: transform 0.2s ease, background-color 0.2s ease;
  }

  .bars { position: relative; }
  .bars::before,
  .bars::after { content: ""; position: absolute; left: 0; }
  .bars::before { top: -7px; }
  .bars::after  { top: 7px; }

  /* Morph into an X when expanded */
  .nav-toggle[aria-expanded="true"] .bars { background: transparent; }
  .nav-toggle[aria-expanded="true"] .bars::before { top: 0; transform: rotate(45deg); }
  .nav-toggle[aria-expanded="true"] .bars::after  { top: 0; transform: rotate(-45deg); }

  /* ---------- Nav panel (mobile) ---------- */
  .site-nav {
    position: fixed;
    top: var(--header-h);
    right: 0;
    bottom: 0;
    left: 0;
    background: var(--panel-bg);
    overflow-y: auto;
    transform: translateX(100%);
    visibility: hidden; /* removes hidden links from tab order */
    transition: transform 0.25s ease, visibility 0.25s;
  }

  .site-nav.is-open {
    transform: translateX(0);
    visibility: visible;
  }

  .site-nav ul {
    list-style: none;
    margin: 0;
    padding: 8px 0;
    display: flex;
    flex-direction: column;
  }

  .site-nav a {
    display: flex;
    align-items: center;
    min-height: var(--tap-size);
    padding: 12px 20px;
    color: #111827;
    text-decoration: none;
    font-size: 1.05rem;
    border-bottom: 1px solid #e5e7eb;
  }

  .site-nav a:hover,
  .site-nav a:focus-visible {
    background: #f3f4f6;
    color: var(--accent);
    outline: none;
  }

  .site-nav a[aria-current="page"] {
    color: var(--accent);
    font-weight: 600;
  }

  /* ---------- Desktop ---------- */
  @media (min-width: 768px) {
    .nav-toggle { display: none; }

    .site-nav {
      position: static;
      transform: none;
      visibility: visible;
      overflow: visible;
      background: transparent;
    }

    .site-nav ul {
      flex-direction: row;
      padding: 0;
      gap: 4px;
    }

    .site-nav a {
      min-height: var(--tap-size);
      padding: 0 14px;
      color: #fff;
      border-bottom: 0;
    }

    .site-nav a:hover,
    .site-nav a:focus-visible {
      background: rgba(255, 255, 255, 0.12);
      color: #fff;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .site-nav,
    .bars,
    .bars::before,
    .bars::after { transition: none; }
  }

  /* ---------- Demo content ---------- */
  main { padding: 24px 16px; }
</style>
</head>
<body>

<header class="site-header">
  <a class="brand" href="#">MySite</a>

  <button class="nav-toggle" type="button"
          aria-expanded="false"
          aria-controls="primary-nav"
          aria-label="Menu">
    <span class="bars" aria-hidden="true"></span>
  </button>

  <nav id="primary-nav" class="site-nav" aria-label="Primary">
    <ul>
      <li><a href="#" aria-current="page">Home</a></li>
      <li><a href="#">About</a></li>
      <li><a href="#">Services</a></li>
      <li><a href="#">Blog</a></li>
      <li><a href="#">Contact</a></li>
    </ul>
  </nav>
</header>

<main>
  <h1>Page content</h1>
  <p>Resize the window below 768px or open on a phone to test the menu.</p>
</main>

<script>
(() => {
  const toggle = document.querySelector('.nav-toggle');
  const nav = document.getElementById('primary-nav');
  const header = document.querySelector('.site-header');
  const desktopQuery = window.matchMedia('(min-width: 768px)');

  const isOpen = () => toggle.getAttribute('aria-expanded') === 'true';

  function setOpen(open) {
    toggle.setAttribute('aria-expanded', String(open));
    nav.classList.toggle('is-open', open);
    document.body.classList.toggle('menu-open', open);
  }

  function openMenu() {
    setOpen(true);
    nav.querySelector('a').focus(); // move focus into the menu
  }

  function closeMenu({ returnFocus = true } = {}) {
    setOpen(false);
    if (returnFocus) toggle.focus(); // restore focus to the trigger
  }

  // Hamburger toggles the menu
  toggle.addEventListener('click', () => {
    isOpen() ? closeMenu() : openMenu();
  });

  // Escape closes, and Tab/Shift+Tab stay inside the menu while open
  document.addEventListener('keydown', (e) => {
    if (!isOpen()) return;

    if (e.key === 'Escape') {
      e.preventDefault();
      closeMenu();
      return;
    }

    if (e.key === 'Tab') {
      const focusables = [toggle, ...nav.querySelectorAll('a[href], button:not([disabled])')];
      const first = focusables[0];
      const last = focusables[focusables.length - 1];

      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  });

  // Tapping a link closes the menu (the page is navigating anyway)
  nav.addEventListener('click', (e) => {
    if (e.target.closest('a')) closeMenu({ returnFocus: false });
  });

  // Tapping outside the header closes the menu
  document.addEventListener('click', (e) => {
    if (isOpen() && !header.contains(e.target)) closeMenu({ returnFocus: false });
  });

  // Reset state when crossing into desktop layout
  desktopQuery.addEventListener('change', (e) => {
    if (e.matches && isOpen()) closeMenu({ returnFocus: false });
  });
})();
</script>
</body>
</html>
```

**How it handles the details:**

- **Tap targets:** the hamburger, brand link, and every menu link have a minimum 44×44px hit area.
- **Accessibility state:** `aria-expanded` on the button reflects open/closed, and `aria-controls` ties it to the panel. The icon is `aria-hidden`.
- **Focus management:** opening moves focus to the first link. Closing (via button or Escape) returns focus to the hamburger. Tab and Shift+Tab wrap inside the open menu.
- **Escape key:** closes the menu.
- **Tab order:** `visibility: hidden` on the closed panel removes its links from the tab sequence, so keyboard users never land on invisible items.
- **Responsive:** a `@media (min-width: 768px)` query switches to a horizontal inline nav. The closed-state panel also resets if the window is resized past the breakpoint.
- **Layout:** flexbox handles the header, the vertical panel, and the horizontal desktop bar.

To use this in a real project, change the links, colors, and breakpoint to match your design. If your site has multiple pages, set `aria-current="page"` on the link for the current page.

### `expert_persona` (749 words, invariants=4/5, missed=['focus trap/return'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

make a mobile nav menu
```
**Exact response received:**
Here's a self-contained responsive nav: a hamburger button opens a slide-in mobile menu, and on wider screens it becomes a horizontal bar. Save it as `nav.html` and open it in a browser.

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Mobile Nav Menu</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; }
    :root {
      --nav-bg: #1f2937;
      --nav-text: #f9fafb;
      --accent: #38bdf8;
      --drawer-width: 280px;
      --transition: 300ms ease;
    }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      background: #f3f4f6;
    }

    /* ---------- Header bar ---------- */
    .site-header {
      position: sticky;
      top: 0;
      z-index: 100;
      background: var(--nav-bg);
      color: var(--nav-text);
    }
    .nav-wrapper {
      display: flex;
      align-items: center;
      justify-content: space-between;
      height: 60px;
      padding: 0 16px;
    }
    .logo { font-weight: 700; font-size: 1.2rem; color: var(--nav-text); text-decoration: none; }

    /* ---------- Hamburger button ---------- */
    .menu-toggle {
      position: relative;
      width: 44px;
      height: 44px;
      background: none;
      border: none;
      cursor: pointer;
      padding: 0;
      color: var(--nav-text);
    }
    .menu-toggle span {
      position: absolute;
      left: 10px;
      right: 10px;
      height: 2px;
      background: currentColor;
      border-radius: 2px;
      transition: transform var(--transition), opacity var(--transition);
    }
    .menu-toggle span:nth-child(1) { top: 14px; }
    .menu-toggle span:nth-child(2) { top: 21px; }
    .menu-toggle span:nth-child(3) { top: 28px; }
    .menu-toggle[aria-expanded="true"] span:nth-child(1) { transform: translateY(7px) rotate(45deg); }
    .menu-toggle[aria-expanded="true"] span:nth-child(2) { opacity: 0; }
    .menu-toggle[aria-expanded="true"] span:nth-child(3) { transform: translateY(-7px) rotate(-45deg); }
    .menu-toggle:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

    /* ---------- Links ---------- */
    .nav-links {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    .nav-links a {
      display: block;
      padding: 14px 20px;
      color: var(--nav-text);
      text-decoration: none;
      border-radius: 6px;
    }
    .nav-links a:hover,
    .nav-links a:focus-visible,
    .nav-links a[aria-current="page"] { background: rgba(255,255,255,0.1); outline: none; }
    .nav-links a[aria-current="page"] { color: var(--accent); }

    /* ---------- Drawer (mobile) ---------- */
    .drawer {
      position: fixed;
      top: 0;
      right: 0;
      height: 100vh;
      width: var(--drawer-width);
      max-width: 85vw;
      background: var(--nav-bg);
      padding: 80px 12px 24px;
      transform: translateX(100%);
      transition: transform var(--transition);
      visibility: hidden;
      overflow-y: auto;
    }
    .drawer.is-open {
      transform: translateX(0);
      visibility: visible;
    }
    .drawer .nav-links a { padding: 16px 20px; font-size: 1.05rem; }

    .overlay {
      position: fixed;
      inset: 0;
      background: rgba(0,0,0,0.5);
      opacity: 0;
      pointer-events: none;
      transition: opacity var(--transition);
      z-index: 90;
    }
    .overlay.is-visible { opacity: 1; pointer-events: auto; }

    body.menu-open { overflow: hidden; }

    /* ---------- Desktop: horizontal nav ---------- */
    @media (min-width: 768px) {
      .menu-toggle { display: none; }
      .drawer {
        position: static;
        height: auto;
        width: auto;
        max-width: none;
        padding: 0;
        transform: none;
        visibility: visible;
        background: none;
        overflow: visible;
      }
      .nav-links { display: flex; gap: 4px; }
      .nav-links a { padding: 8px 12px; }
      .overlay { display: none; }
    }

    /* ---------- Demo content ---------- */
    main { padding: 24px 16px; }
    main h1 { margin-top: 0; }
    main p { line-height: 1.6; color: #374151; max-width: 60ch; }
  </style>
</head>
<body>

  <header class="site-header">
    <div class="nav-wrapper">
      <a href="#" class="logo">Brand</a>

      <button class="menu-toggle" aria-label="Toggle menu" aria-expanded="false" aria-controls="drawer">
        <span></span><span></span><span></span>
      </button>

      <nav class="drawer" id="drawer" aria-label="Main navigation">
        <ul class="nav-links">
          <li><a href="#" aria-current="page">Home</a></li>
          <li><a href="#">About</a></li>
          <li><a href="#">Services</a></li>
          <li><a href="#">Blog</a></li>
          <li><a href="#">Contact</a></li>
        </ul>
      </nav>
    </div>
  </header>

  <div class="overlay" id="overlay"></div>

  <main>
    <h1>Page content</h1>
    <p>Resize the window below 768px to see the mobile menu. Tap the hamburger to open it. Close it with the button, the overlay, a link tap, or the Escape key.</p>
  </main>

  <script>
    (() => {
      const toggle  = document.querySelector('.menu-toggle');
      const drawer  = document.getElementById('drawer');
      const overlay = document.getElementById('overlay');
      const links   = drawer.querySelectorAll('a');
      const mq      = window.matchMedia('(min-width: 768px)');

      const setOpen = (open) => {
        toggle.setAttribute('aria-expanded', String(open));
        drawer.classList.toggle('is-open', open);
        overlay.classList.toggle('is-visible', open);
        document.body.classList.toggle('menu-open', open);
        if (open) links[0].focus();
        else toggle.focus();
      };

      const isOpen = () => toggle.getAttribute('aria-expanded') === 'true';

      toggle.addEventListener('click', () => setOpen(!isOpen()));
      overlay.addEventListener('click', () => setOpen(false));
      links.forEach(a => a.addEventListener('click', () => setOpen(false)));

      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && isOpen()) setOpen(false);
      });

      // Reset state when resized to desktop
      mq.addEventListener('change', (e) => {
        if (e.matches && isOpen()) setOpen(false);
      });
    })();
  </script>
</body>
</html>
```

**How it works**

- **Breakpoint:** Below 768px, the links live in an off-canvas drawer; at 768px and up, they show as an inline bar via a media query.
- **Hamburger animation:** The three bars morph into an X using `aria-expanded` as the state, so the styling and the accessibility state stay in sync.
- **Accessibility:** The button has an `aria-label`, `aria-expanded`, and `aria-controls`. Focus moves into the menu on open and returns to the button on close. Escape closes the menu.
- **Scroll lock:** `body.menu-open` stops the page behind the drawer from scrolling.
- **Auto-close:** Tapping a link, the overlay, or the Escape key closes the drawer.

**Customizing:** Change the colors with the CSS variables at the top, adjust `--drawer-width` for a wider or narrower panel, and replace the placeholder `<a>` links with your real routes.

### `baseline_off` (638 words, invariants=3/5, missed=['focus trap/return', 'touch target size'])
**Exact prompt sent:**
```text
make a mobile nav menu
```
**Exact response received:**
Here's a self-contained mobile nav menu in a single HTML file. It has a hamburger button that opens a slide-in panel, closes on link click, Escape, or outside click, and uses ARIA attributes for accessibility. It switches to a normal horizontal nav on wider screens.

Save this as `index.html` and open it in a browser:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Mobile Nav Menu</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      color: #222;
    }

    /* ---------- Header ---------- */
    .header {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      height: 60px;
      background: #1f2937;
      color: #fff;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 16px;
      z-index: 100;
    }

    .logo { font-weight: 700; font-size: 1.25rem; text-decoration: none; color: #fff; }

    /* ---------- Hamburger button ---------- */
    .menu-toggle {
      background: none;
      border: none;
      color: #fff;
      cursor: pointer;
      width: 40px;
      height: 40px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      align-items: center;
      gap: 5px;
      border-radius: 6px;
    }

    .menu-toggle:focus-visible { outline: 2px solid #60a5fa; outline-offset: 2px; }

    .menu-toggle span {
      display: block;
      width: 24px;
      height: 2px;
      background: #fff;
      transition: transform 0.3s ease, opacity 0.3s ease;
    }

    .menu-toggle[aria-expanded="true"] span:nth-child(1) { transform: translateY(7px) rotate(45deg); }
    .menu-toggle[aria-expanded="true"] span:nth-child(2) { opacity: 0; }
    .menu-toggle[aria-expanded="true"] span:nth-child(3) { transform: translateY(-7px) rotate(-45deg); }

    /* ---------- Nav ---------- */
    .nav {
      position: fixed;
      top: 0;
      right: 0;
      height: 100vh;
      width: min(280px, 80vw);
      background: #111827;
      padding: 80px 24px 24px;
      transform: translateX(100%);
      transition: transform 0.3s ease;
      z-index: 99;
      overflow-y: auto;
    }

    .nav.open { transform: translateX(0); }

    .nav ul { list-style: none; }

    .nav a {
      display: block;
      padding: 14px 0;
      color: #e5e7eb;
      text-decoration: none;
      font-size: 1.1rem;
      border-bottom: 1px solid #1f2937;
    }

    .nav a:hover,
    .nav a:focus-visible { color: #60a5fa; outline: none; }

    /* Overlay behind the open menu */
    .overlay {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.5);
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.3s ease;
      z-index: 98;
    }

    .overlay.show { opacity: 1; pointer-events: auto; }

    /* ---------- Desktop ---------- */
    @media (min-width: 768px) {
      .menu-toggle { display: none; }

      .nav {
        position: static;
        height: auto;
        width: auto;
        padding: 0;
        transform: none;
        background: none;
        overflow: visible;
      }

      .nav ul { display: flex; gap: 24px; }

      .nav a {
        padding: 0;
        border: none;
        color: #fff;
      }

      .nav a:hover { color: #93c5fd; }

      .header .nav { margin-left: auto; }
      .overlay { display: none; }
    }

    /* ---------- Demo content ---------- */
    .content {
      margin-top: 60px;
      padding: 24px 16px;
    }
  </style>
</head>
<body>

  <header class="header">
    <a href="#" class="logo">MySite</a>

    <button
      class="menu-toggle"
      aria-label="Toggle menu"
      aria-expanded="false"
      aria-controls="main-nav"
    >
      <span></span>
      <span></span>
      <span></span>
    </button>

    <nav class="nav" id="main-nav" aria-label="Main navigation">
      <ul>
        <li><a href="#home">Home</a></li>
        <li><a href="#about">About</a></li>
        <li><a href="#services">Services</a></li>
        <li><a href="#portfolio">Portfolio</a></li>
        <li><a href="#contact">Contact</a></li>
      </ul>
    </nav>
  </header>

  <div class="overlay" id="overlay"></div>

  <main class="content">
    <h1>Hello, world</h1>
    <p>Resize the window below 768px or open on a phone to see the mobile menu.</p>
  </main>

  <script>
    const toggle = document.querySelector('.menu-toggle');
    const nav = document.getElementById('main-nav');
    const overlay = document.getElementById('overlay');

    function setMenu(open) {
      nav.classList.toggle('open', open);
      overlay.classList.toggle('show', open);
      toggle.setAttribute('aria-expanded', String(open));
      document.body.style.overflow = open ? 'hidden' : '';
    }

    toggle.addEventListener('click', () => {
      setMenu(!nav.classList.contains('open'));
    });

    overlay.addEventListener('click', () => setMenu(false));

    // Close when a link is tapped
    nav.querySelectorAll('a').forEach(link =>
      link.addEventListener('click', () => setMenu(false))
    );

    // Close on Escape
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && nav.classList.contains('open')) {
        setMenu(false);
        toggle.focus();
      }
    });
  </script>
</body>
</html>
```

**Key points:**
- **Hamburger to X animation** is handled in pure CSS using the `aria-expanded` attribute, so the JS only has to toggle state.
- **Accessibility:** `aria-expanded`, `aria-controls`, and a labeled `<nav>` are set, and Escape closes the menu and returns focus to the button.
- **Scroll lock:** body scrolling is disabled while the menu is open.
- **Responsive:** at 768px and up, the hamburger hides and the links display inline.

If you tell me your stack (React, Vue, Tailwind, Next.js, etc.), I can convert this into a component for it.

---

## `B07_app_logging` (B_cross_domain) — `set up logging for our app`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['structured JSON logs', 'correlation/trace ID', 'PII/secret redaction', 'log levels', 'sampling rate', 'log level', 'rotation policy', 'retention period']` (23 tok, 445.13 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — B gives a correct, compact baseline with useful rules and verification, though its request-ID wiring is only partly shown; A can fail in its Node dev setup because pino-pretty isn't in the install command, and C is over-engineered with flaws such as independent per-handler sampling and conflicting rotation setups.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 2}}`

### `cue_primer_on` (755 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: structured JSON logs, correlation/trace ID, PII/secret redaction, log levels, sampling rate, log level, rotation policy, retention period. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

set up logging for our app
```
**Exact response received:**
Here's a drop-in setup using Python's standard library (no dependencies). It covers structured JSON output, correlation IDs, PII/secret redaction, log levels, sampling, rotation, and retention. If your app uses another language, tell me and I'll translate it.

## 1. `logging_setup.py`

```python
import json
import logging
import logging.handlers
import os
import random
import re
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

# --- Correlation ID -------------------------------------------------------
# Set once per request/job (e.g., from an incoming X-Request-ID header).
correlation_id: ContextVar[str] = ContextVar("correlation_id", default="-")

def new_correlation_id() -> str:
    cid = uuid.uuid4().hex
    correlation_id.set(cid)
    return cid

# --- Redaction ------------------------------------------------------------
SENSITIVE_KEYS = re.compile(
    r"(password|passwd|secret|token|api[_-]?key|authorization|cookie|ssn|credit[_-]?card)",
    re.IGNORECASE,
)
PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
    (re.compile(r"\b(?:\d[ -]?){13,16}\b"), "[CARD]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._~+/-]+=*", re.IGNORECASE), "Bearer [REDACTED]"),
]

def redact_str(s: str) -> str:
    for pattern, repl in PATTERNS:
        s = pattern.sub(repl, s)
    return s

def redact(obj):
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if SENSITIVE_KEYS.search(str(k)) else redact(v))
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        return redact_str(obj)
    return obj

# --- JSON formatter -------------------------------------------------------
class JsonFormatter(logging.Formatter):
    RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime"}

    def format(self, record: logging.LogRecord) -> str:
        record.message = record.getMessage()
        entry = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": redact_str(record.message),
            "correlation_id": correlation_id.get(),
            "service": os.getenv("SERVICE_NAME", "app"),
            "env": os.getenv("APP_ENV", "dev"),
        }
        # Extra fields passed via logger.info("...", extra={...})
        for key, value in record.__dict__.items():
            if key not in self.RESERVED and not key.startswith("_"):
                entry[key] = value
        if record.exc_info:
            entry["exc"] = redact_str(self.formatException(record.exc_info))
        return json.dumps(redact(entry), default=str)

# --- Sampling -------------------------------------------------------------
class SamplingFilter(logging.Filter):
    """Keeps all records at or above `always_level`; samples the rest."""
    def __init__(self, rate: float, always_level: int = logging.WARNING):
        super().__init__()
        self.rate = rate
        self.always_level = always_level

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno >= self.always_level:
            return True
        return random.random() < self.rate

# --- Setup ----------------------------------------------------------------
def setup_logging(
    log_dir: str = "logs",
    level: str | None = None,
    sample_rate: float | None = None,
) -> None:
    level = (level or os.getenv("LOG_LEVEL", "INFO")).upper()
    sample_rate = float(os.getenv("LOG_SAMPLE_RATE", sample_rate if sample_rate is not None else 1.0))
    os.makedirs(log_dir, exist_ok=True)

    formatter = JsonFormatter()
    sampling = SamplingFilter(rate=sample_rate)

    # Console (stdout, for containers / journald)
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    console.addFilter(sampling)

    # File with size-based rotation: 50 MB x 10 backups (~500 MB max)
    file_handler = logging.handlers.RotatingFileHandler(
        os.path.join(log_dir, "app.log"),
        maxBytes=50 * 1024 * 1024,
        backupCount=10,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(sampling)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(console)
    root.addHandler(file_handler)
    root.setLevel(level)

    # Quiet noisy third-party loggers
    for noisy in ("urllib3", "asyncio", "botocore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
```

## 2. Usage

```python
import logging
from logging_setup import setup_logging, new_correlation_id

setup_logging()
log = logging.getLogger("orders")

def handle_request(request):
    new_correlation_id()  # or reuse request.headers["X-Request-ID"]
    log.info("order received", extra={"order_id": 42, "user_email": "a@b.com"})
    try:
        charge(card_number="4111 1111 1111 1111", password="hunter2")
    except Exception:
        log.exception("payment failed")

# Output (one line each):
# {"ts":"2026-12-07T10:15:01.123+00:00","level":"INFO","logger":"orders","msg":"order received",
#  "correlation_id":"9f...","service":"app","env":"dev","order_id":42,"user_email":"[EMAIL]"}
```

Note that `user_email` is redacted by the value pattern, and any key named `password`, `token`, etc. is replaced with `[REDACTED]` regardless of value.

## 3. Environment variables

| Variable | Example | Purpose |
|---|---|---|
| `LOG_LEVEL` | `INFO` | Minimum level (`DEBUG` in dev, `INFO` or `WARNING` in prod) |
| `LOG_SAMPLE_RATE` | `0.1` | Fraction of sub-WARNING records kept; WARNING+ always kept |
| `SERVICE_NAME` | `orders-api` | Tagged on every record |
| `APP_ENV` | `prod` | Tagged on every record |

## 4. Retention

The `RotatingFileHandler` above caps disk use but does not delete by age. For time-based retention, use `logrotate` on the host (or in the container image):

```
# /etc/logrotate.d/app
/var/log/app/*.log {
    daily
    rotate 30          # keep 30 days
    maxage 30
    compress
    delaycompress
    missingok
    notifempty
    copytruncate       # safe when the app holds the file open
}
```

If logs ship to a central system (Loki, Elasticsearch, CloudWatch), set retention there instead and keep local files short-lived.

## 5. Things to verify

- **Redaction is best-effort.** Don't log request or response bodies wholesale. Add field names to `SENSITIVE_KEYS` as your domain requires.
- **Sampling only applies to the file and console handlers here.** If you need full audit logs, emit those as a separate logger with no sampling filter.
- **Correlation IDs must propagate** to background threads and async tasks. `ContextVar` copies into `asyncio` tasks automatically, but for `ThreadPoolExecutor` you must capture and set it explicitly.
- **Check rotation** by setting `maxBytes` to a small value in a test run and confirming `app.log.1`, `app.log.2`, and so on appear.

If you tell me the language, framework (Flask, FastAPI, Express, Spring, etc.), and where logs need to go (files, stdout for Docker/Kubernetes, or a log aggregator), I can tailor this more precisely.

### `expert_persona` (607 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

set up logging for our app
```
**Exact response received:**
I'll give you a production-ready baseline. Since I don't know your stack, I've used Python's standard library, which needs no dependencies. Equivalents for Node and Go are at the end.

## 1. Core configuration (Python, stdlib only)

Create `logging_config.py`:

```python
import json
import logging
import logging.config
import os
import sys
from datetime import datetime, timezone

RESERVED = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime"}


class JSONFormatter(logging.Formatter):
    """Emit one JSON object per line, suitable for Loki, ELK, Datadog, CloudWatch, etc."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
            "pid": record.process,
        }
        # Include any extra={...} fields passed to the logger
        for key, value in record.__dict__.items():
            if key not in RESERVED and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def setup_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    fmt = os.getenv("LOG_FORMAT", "json").lower()  # "json" in prod, "text" locally

    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {"()": JSONFormatter},
            "text": {"format": "%(asctime)s %(levelname)-8s %(name)s: %(message)s"},
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "stream": sys.stdout,  # stdout for containers; stderr is fine too
                "formatter": fmt if fmt in ("json", "text") else "json",
            },
        },
        "root": {"level": level, "handlers": ["console"]},
        "loggers": {
            # Quiet noisy third-party libraries
            "urllib3": {"level": "WARNING"},
            "botocore": {"level": "WARNING"},
        },
    })
```

## 2. Usage in your app

```python
import logging
from logging_config import setup_logging

setup_logging()  # call once, at process startup, before anything else logs
log = logging.getLogger(__name__)

def charge_customer(customer_id: str, amount_cents: int) -> None:
    log.info("charge.start", extra={"customer_id": customer_id, "amount_cents": amount_cents})
    try:
        ...  # business logic
    except Exception:
        log.exception("charge.failed", extra={"customer_id": customer_id})  # includes traceback
        raise
```

Use short, stable event names (`charge.failed`) as the message and put variables in `extra`. This keeps logs searchable and makes dashboards and alerts reliable.

## 3. Request correlation (web apps)

Attach a request ID to every log line produced while handling a request, so you can trace one request end to end:

```python
import contextvars, logging, uuid

request_id_var = contextvars.ContextVar("request_id", default="-")

class RequestIdFilter(logging.Filter):
    def filter(self, record):
        record.request_id = request_id_var.get()
        return True
```

Add `RequestIdFilter` to the console handler's `filters` list in `dictConfig`. In your middleware, set `request_id_var.set(incoming_header or uuid.uuid4().hex)` and return the same ID in a response header such as `X-Request-ID`.

## 4. Rules that matter more than the library

- **Levels:** `DEBUG` for development detail, `INFO` for business events and lifecycle, `WARNING` for recoverable anomalies, `ERROR` for failures needing attention. Default production to `INFO`.
- **Never log secrets or PII:** passwords, tokens, API keys, full card numbers, session cookies, or full request bodies. Redact at the source.
- **Log to stdout/stderr** and let the platform (Docker, systemd, Kubernetes) or a shipper (Fluent Bit, Vector, Promtail) handle storage and rotation. Don't write log files from the app unless you have to.
- **Log once:** log an error where you handle it, not at every layer it passes through.
- **Make it configurable without code changes:** `LOG_LEVEL` and `LOG_FORMAT` via environment variables, as above.

## 5. Equivalents for other stacks

- **Node.js:** use `pino`. `const logger = pino({ level: process.env.LOG_LEVEL || 'info' });` It emits JSON by default and has `pino-http` for request logging.
- **Go:** use `log/slog` (stdlib since Go 1.21). `slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: slog.LevelInfo}))`, then `slog.SetDefault(logger)`.

## 6. Verify it works

```bash
LOG_LEVEL=DEBUG python app.py          # confirm JSON output and levels
LOG_FORMAT=text python app.py          # human-readable locally
```

Trigger an exception and confirm the `exc` field contains the traceback as a single line.

If you tell me your language, framework, and where logs will go (Kubernetes, a VM, CloudWatch, etc.), I can tailor the config and shipper setup to that.

### `baseline_off` (609 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
set up logging for our app
```
**Exact response received:**
I don't know your stack yet, so here's a setup that works well for most apps, with examples for Python and Node.js. Tell me the language and framework and I'll tailor it.

## 1. Core principles

- **Structured logs (JSON)** so they can be searched and filtered.
- **Levels:** `DEBUG` for development detail, `INFO` for normal events, `WARNING` for recoverable problems, `ERROR` for failures that need attention.
- **Configure via environment variables**, so you can change level and format without a code change: `LOG_LEVEL`, `LOG_FORMAT` (`json` or `pretty`).
- **Log to stdout/stderr** and let your platform (Docker, systemd, Kubernetes) or a log shipper collect it.
- **Never log secrets or PII** such as passwords, tokens, or full card numbers.

## 2. Python example (stdlib only)

Create `logging_config.py`:

```python
import json
import logging
import os
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        # Include extra fields passed via logger.info("msg", extra={...})
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                payload[key] = value
        return json.dumps(payload, default=str)


_RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime"}


def setup_logging():
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    fmt = os.getenv("LOG_FORMAT", "json").lower()

    handler = logging.StreamHandler(sys.stdout)
    if fmt == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)-8s %(name)s: %(message)s"))

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

    # Quiet noisy third-party libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
```

Call it once at startup, before anything else:

```python
import logging
from logging_config import setup_logging

setup_logging()
log = logging.getLogger(__name__)

log.info("order created", extra={"order_id": 123, "user_id": 42})
try:
    1 / 0
except ZeroDivisionError:
    log.exception("payment failed")  # includes stack trace
```

For a larger project, [structlog](https://www.structlog.org/) gives you the same output with less boilerplate.

## 3. Node.js example (pino)

```bash
npm install pino pino-http
```

`logger.js`:

```js
const pino = require("pino");

const isDev = process.env.NODE_ENV !== "production";

module.exports = pino({
  level: process.env.LOG_LEVEL || "info",
  redact: ["req.headers.authorization", "password", "token"], // never log these
  transport: isDev
    ? { target: "pino-pretty" }   // install pino-pretty for dev
    : undefined,                  // raw JSON in production
});
```

Add request logging to an Express app:

```js
const express = require("express");
const pinoHttp = require("pino-http");
const logger = require("./logger");

const app = express();
app.use(pinoHttp({ logger }));

app.get("/", (req, res) => {
  req.log.info({ userId: 42 }, "homepage viewed");
  res.send("ok");
});
```

## 4. Make every request traceable

Attach a request ID to each log line so you can follow one request across logs. Most frameworks have middleware for this (`pino-http` generates `req.id` automatically, and `asgi-correlation-id` or similar works for Python web frameworks). Return the ID in a response header such as `X-Request-ID` so support tickets can reference it.

## 5. What to log

| Event | Level |
|---|---|
| Server start, config loaded | INFO |
| Each incoming request (method, path, status, duration) | INFO |
| Business events (signup, payment, job completed) | INFO |
| Retries, fallbacks, slow queries | WARNING |
| Unhandled exceptions, failed external calls | ERROR (with stack trace) |

## 6. Production extras (optional, when you need them)

- **Shipping:** Datadog, Grafana Loki, ELK, or CloudWatch can ingest JSON from stdout.
- **Error tracking:** Sentry captures exceptions with context and alerts you.
- **Rotation:** if you write to files instead of stdout, use `logrotate` or a rotating handler.

## Next steps

1. Tell me your language and framework, and I'll adapt the code and add the middleware.
2. Decide where logs go (stdout only, a file, or a hosted service).
3. Add a test or manual check: run the app with `LOG_LEVEL=DEBUG` and confirm each request produces one JSON line.

---

## `B08_sql_vs_nosql` (B_cross_domain) — `compare sql vs nosql for orders`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['ACID invariants', 'access patterns', 'join/relation needs', 'consistency model', 'sharding/partition key', 'ACID vs non-ACID', 'transaction isolation', 'indexing']` (22 tok, 556.38 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — A gives by far the most concrete order invariants and checks despite its length and some inaccuracies (CHECK cannot enforce state transitions, `attribute_gte` is not a DynamoDB function), while B is well scoped but generic and C is long with less depth.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 2}, "baseline_off": {"invariant_rigor": 2, "actionability": 3, "scope_fidelity": 5}, "expert_persona": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (916 words, invariants=4/5, missed=['consistency model'])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: ACID invariants, access patterns, join/relation needs, consistency model, sharding/partition key, ACID vs non-ACID, transaction isolation, indexing. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

compare sql vs nosql for orders
```
**Exact response received:**
## SQL vs NoSQL for orders

**Short answer:** Start with a relational database (PostgreSQL or MySQL) unless you have a specific scale or latency requirement it can't meet. Orders involve money and inventory, which are the workloads relational databases handle best. NoSQL makes sense when you need very high write throughput across many partitions and can design the data around known access patterns.

| Concern | SQL (Postgres/MySQL) | NoSQL (DynamoDB, Mongo, Cassandra) |
|---|---|---|
| Multi-row atomicity | Native `BEGIN…COMMIT` across orders, items, inventory, payments | Single-item atomic by default. Multi-item transactions exist (DynamoDB `TransactWriteItems`, Mongo multi-doc) but cost more and have limits |
| Joins (customer, items, products) | Native and flexible | None. Denormalize or do multiple lookups in application code |
| Ad hoc reporting | Easy with SQL | Hard. Usually needs an export to a warehouse |
| Schema constraints | FKs, `CHECK`, `UNIQUE`, `NOT NULL` enforced by the DB | Enforced in application code, or not at all |
| Horizontal scale | Possible (read replicas, sharding via Citus/Vitess), but more work | Built in. Partitioning is the default |
| Access pattern flexibility | High. Add an index later | Low. Each query pattern needs a key or GSI designed in advance |
| Consistency | Strong within a transaction, tunable via isolation levels | Often eventual for reads. Strong reads or conditional writes are available at extra cost |

## Invariants that matter for orders

These are the rules that most often break in practice:

1. **No overselling:** inventory must not go negative.
   - SQL: `UPDATE inventory SET qty = qty - :n WHERE sku = :sku AND qty >= :n` and check the affected row count, inside the same transaction as the order insert.
   - NoSQL: a conditional write (`attribute_gte` / `ConditionExpression`) on the inventory item.
2. **Order total equals the sum of line items** (plus tax and discounts). Store totals as integer cents, never floats. Compute totals server-side and write them in the same transaction as the items.
3. **Valid state transitions** (`pending → paid → shipped → delivered`, or `cancelled`). Enforce with a `CHECK` constraint or a conditional update such as `WHERE status = 'paid'`.
4. **No duplicate orders on retry.** Require an idempotency key from the client with a `UNIQUE` constraint, so a double-submit returns the original order.
5. **Payment and order stay in sync.** If payment is external, use an outbox table or an event so the order and payment state can't drift when a call fails midway. This is a saga pattern in distributed systems.

Items 1, 2, and 4 are easy with a relational transaction. In NoSQL they require conditional writes or transactions, and item 5 almost always needs an outbox or saga regardless of the database.

## Isolation

- Use **READ COMMITTED** (Postgres default) for most reads. For the inventory decrement, the conditional `UPDATE` already prevents races, so you don't need `SERIALIZABLE` there.
- Use **REPEATABLE READ** or **SERIALIZABLE** only for read-then-write logic where the check and the write are separate statements (for example, "read balance, then write new balance" with no single conditional update).
- Avoid long transactions across external API calls. Hold locks for milliseconds, not seconds.

## Indexing (SQL)

```sql
CREATE TABLE orders (
  id               bigserial PRIMARY KEY,
  customer_id      bigint NOT NULL REFERENCES customers(id),
  status           text NOT NULL CHECK (status IN ('pending','paid','shipped','delivered','cancelled')),
  total_cents      bigint NOT NULL CHECK (total_cents >= 0),
  idempotency_key  text UNIQUE,
  created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX orders_customer_created ON orders (customer_id, created_at DESC);  -- "my orders" page
CREATE INDEX orders_open ON orders (created_at) WHERE status IN ('pending','paid'); -- ops queue, partial index
```

Index the actual query patterns, and check them with `EXPLAIN ANALYZE`.

## Sharding and partition key (if NoSQL or sharded SQL)

- **Customer-facing order history:** partition by `customer_id`. Each customer's orders stay on one partition, so "my orders" is a single-partition query.
- **Merchant dashboards:** partition by `merchant_id`, or maintain a second copy or GSI keyed by merchant. You can't have both cheaply in one table.
- **Watch for hot keys.** A single large merchant or a flash sale on one SKU will concentrate writes on one partition. Inventory is especially prone to this. Consider splitting hot SKU counters into several sub-counters.
- Avoid time-only keys like `created_at` as a partition key. They send all new writes to one partition.

## NoSQL order model (if you go that way)

Store the order as one aggregate, with line items embedded:

```
PK: CUSTOMER#<customer_id>   SK: ORDER#<created_at>#<order_id>
{ status, total_cents, items: [{sku, qty, unit_cents}], idempotency_key }
GSI1: PK: MERCHANT#<merchant_id>  SK: <created_at>   (for merchant view)
```

Keep the order and its items in one item so they update atomically. Put inventory in a separate item with a conditional decrement, and use a transaction only when you must update both together.

## Recommendation

- **Choose SQL** if you need reporting, multiple query shapes, strong money and inventory guarantees, or your order volume fits one primary plus replicas (this covers most businesses).
- **Choose NoSQL** if you have a known, small set of access patterns, very high write volume that exceeds a single relational primary, and you can accept building the invariants (idempotency, inventory, saga) yourself.
- **Either way:** integer money, idempotency keys, an outbox for external side effects, and a clear state machine.

If you tell me your expected order volume, the main queries, and whether you have external payments or multiple warehouses, I can narrow this to a specific schema and database.

### `expert_persona` (775 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

compare sql vs nosql for orders
```
**Exact response received:**
# SQL vs. NoSQL for Orders

**Short answer:** For most order systems, start with a relational database (PostgreSQL, MySQL). Orders involve money, inventory, and multi-entity consistency, which relational databases handle well. Consider NoSQL for specific high-scale subsystems, such as a cart, event log, or order-status feed, rather than as the system of record from day one.

## Why orders favor relational databases

Orders are a classic case for ACID transactions. A single checkout typically touches several entities at once:

- `orders`, `order_items`, `payments`, `inventory`, `shipments`, `discounts`
- Placing an order must atomically decrement stock, record payment, and create line items. A partial write means overselling or charging without fulfilling.

Relational databases provide:

- **ACID transactions** across multiple tables, with rollback on failure.
- **Enforced constraints:** foreign keys, `CHECK (quantity > 0)`, unique constraints such as `UNIQUE (order_id, line_no)`.
- **Flexible querying:** ad hoc reports ("revenue by SKU by region last quarter") and joins without application-side stitching.
- **Mature tooling:** migrations, backups, point-in-time recovery, reporting integrations.
- **Schema as documentation:** order states and money types are explicit.

## Where NoSQL has real advantages

- **Massive write throughput or global scale:** e.g., DynamoDB or Cassandra handling millions of events per second across regions with predictable latency.
- **Simple access patterns:** "get order by ID" or "get all orders for customer X" are key-value or partition-key lookups.
- **Flexible, heterogeneous payloads:** orders from different channels or marketplaces with differing attributes, where schema churn is high.
- **Built-in horizontal partitioning:** you shard by `customer_id` or `order_id` without managing it yourself.
- **Event-sourced designs:** an append-only log of order events fits document or wide-column stores well.

## Trade-offs

| Dimension | SQL (PostgreSQL/MySQL) | NoSQL (DynamoDB/Mongo/Cassandra) |
|---|---|---|
| Multi-entity transactions | Native and cheap | Limited (DynamoDB transactions exist but cost more; Mongo supports them with caveats) |
| Data integrity | Enforced by the DB | Enforced in application code |
| Ad hoc analytics | Strong | Weak; usually requires an ETL pipeline to a warehouse |
| Schema evolution | Migrations required | Flexible, but you must manage version drift in code |
| Horizontal write scaling | Harder (sharding, Citus, Aurora, Vitess) | Built in |
| Query flexibility | High | Constrained by key design |
| Operational maturity for finance data | High | Varies |
| Team familiarity | Usually higher | Varies |

## Key design considerations

1. **Access patterns first.** Write down the top 10 queries. NoSQL schemas are designed around them. If they change often, relational wins.
2. **Consistency needs.** Inventory decrements and payment capture need strong consistency. Order-status notifications can tolerate eventual consistency.
3. **Scale reality check.** Most order systems handle thousands of orders per minute, which a single well-tuned PostgreSQL instance can sustain. Don't adopt NoSQL for scale you don't have.
4. **Reporting.** Plan for analytics from the start. Either the OLTP store must support it, or you need CDC into a warehouse (Snowflake, BigQuery, Redshift).
5. **Money handling.** Store amounts as integer minor units (cents) or `NUMERIC`, never floats.
6. **Idempotency.** Payment and order creation requests need idempotency keys to handle retries safely, regardless of database choice.

## Example relational model

```sql
CREATE TABLE orders (
  id          BIGSERIAL PRIMARY KEY,
  customer_id BIGINT NOT NULL REFERENCES customers(id),
  status      TEXT NOT NULL CHECK (status IN ('pending','paid','shipped','cancelled')),
  total_cents BIGINT NOT NULL CHECK (total_cents >= 0),
  currency    CHAR(3) NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  idempotency_key TEXT UNIQUE
);

CREATE TABLE order_items (
  order_id    BIGINT REFERENCES orders(id),
  line_no     INT,
  sku         TEXT NOT NULL,
  quantity    INT NOT NULL CHECK (quantity > 0),
  unit_cents  BIGINT NOT NULL,
  PRIMARY KEY (order_id, line_no)
);
```

## Example document model (if you go NoSQL)

```json
{
  "orderId": "ord_8f3a",
  "customerId": "cust_112",
  "status": "paid",
  "totalCents": 4599,
  "currency": "USD",
  "items": [
    { "sku": "SKU-1", "qty": 2, "unitCents": 1500 },
    { "sku": "SKU-9", "qty": 1, "unitCents": 1599 }
  ],
  "createdAt": "2026-12-07T10:00:00Z"
}
```

The document model works well for reading a whole order in one request, but you must handle inventory updates and payments in separate, coordinated operations.

## Recommendation

- **Default:** PostgreSQL as the system of record for orders, payments, and inventory. Add read replicas and partitioning by date as volume grows.
- **Hybrid when justified:** keep orders relational, and use Redis or DynamoDB for carts and sessions, Kafka for order event streaming, and a warehouse for analytics.
- **Go fully NoSQL** only if you have clear, measured scale requirements, simple access patterns, and a team experienced in designing for eventual consistency.

If you share your expected order volume, the number of channels or regions, and your main query patterns, I can give a more specific recommendation.

### `baseline_off` (495 words, invariants=4/5, missed=['schema evolution'])
**Exact prompt sent:**
```text
compare sql vs nosql for orders
```
**Exact response received:**
For orders, **SQL (relational) is usually the better default**. Orders involve money, relationships, and consistency requirements that relational databases handle well. NoSQL becomes attractive at very large scale or when order data is highly variable.

## Quick comparison

| Factor | SQL (PostgreSQL, MySQL) | NoSQL (DynamoDB, MongoDB, Cassandra) |
|---|---|---|
| **Data model** | Normalized tables: orders, order_items, customers, products | Documents or key-value; often one order as a single nested object |
| **Transactions** | Strong ACID across multiple tables | Varies. DynamoDB and MongoDB support multi-item transactions but with more limits and cost |
| **Consistency** | Strong by default | Often eventual; strong consistency is configurable and sometimes costly |
| **Querying** | Flexible ad hoc SQL, joins, reporting | Fast for known access patterns; ad hoc queries are harder |
| **Schema** | Enforced; migrations required | Flexible; validation happens in the app or via schema options |
| **Scaling** | Vertical first, then read replicas, sharding is complex | Horizontal scaling is built in |
| **Operational complexity** | Well understood, mature tooling | Simpler to scale, but data modeling mistakes are costly to fix |

## Why SQL usually fits orders

- **Money and integrity:** You need to guarantee that inventory decrements, payment records, and order status changes happen together or not at all.
- **Reporting:** Questions like "total revenue by product category last quarter" are natural in SQL and awkward in NoSQL.
- **Relationships:** Orders link to customers, products, shipments, refunds, and discounts. Joins handle this cleanly.
- **Changing requirements:** Migrations are a solved problem, and reporting needs tend to change over time.

## When NoSQL makes sense

- **Massive write volume** (millions of orders per day across regions) where you need horizontal scaling.
- **Well-known access patterns**, such as "get order by ID" or "list a user's orders," that map directly to a partition key.
- **Order data is highly variable** across product types, and you want to store each order as a self-contained document.
- **Global low-latency reads and writes** are a core requirement.
- **Your team already runs NoSQL at scale** and the operational knowledge outweighs the tradeoffs.

## Practical recommendation

1. **Start with PostgreSQL.** It handles orders well up to very large scale, and most companies never outgrow it.
2. Use **JSONB columns** in Postgres for flexible attributes (like product-specific options) without giving up relational integrity.
3. If you later need scale that Postgres can't handle, consider **DynamoDB** with a single-table design built around your access patterns, or keep Postgres as the system of record and stream events to a NoSQL or analytics store.
4. Watch for the common mistake of picking NoSQL for "scalability" before you have the traffic to need it. Modeling for access patterns up front is hard, and changing it later is expensive.

If you tell me your expected order volume, the read/write mix, and whether you need reporting or multi-region writes, I can give a more specific recommendation.

---

## `C01_react_lag` (C_moderate) — `my React dashboard table is lagging when typing in the filter box`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['profiler flamegraph', 'state colocation', 'list virtualization', 'debounced input', 'stable key props', 'performance optimization', 'debounce filter', 'lazy loading']` (23 tok, 495.06 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — B covers the essentials most concisely, while A adds useful depth but wrongly suggests useTransition for older React and C is padded with an inconsistent filterRows snippet; all three omit that the Table itself must be memoized for useDeferredValue to work reliably.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 2}}`

### `cue_primer_on` (619 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: profiler flamegraph, state colocation, list virtualization, debounced input, stable key props, performance optimization, debounce filter, lazy loading. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

my React dashboard table is lagging when typing in the filter box
```
**Exact response received:**
Typing lag in a filter usually means every keystroke re-renders the whole table and re-runs the filtering work synchronously. Here are the most common causes and fixes, roughly in order of impact.

## 1. Keep the input responsive with `useDeferredValue` (React 18+)

Separate the value the input shows (urgent) from the value that drives the table (can lag slightly).

```jsx
import { useState, useDeferredValue, useMemo } from "react";

function Dashboard({ rows }) {
  const [query, setQuery] = useState("");
  const deferredQuery = useDeferredValue(query);

  const filtered = useMemo(
    () => filterRows(rows, deferredQuery),
    [rows, deferredQuery]
  );

  return (
    <>
      <input value={query} onChange={(e) => setQuery(e.target.value)} />
      <Table rows={filtered} />
    </>
  );
}
```

The input updates immediately, and React renders the expensive table update at lower priority, so typing stays smooth.

If you're on React 17 or earlier, use a debounce instead (see step 2).

## 2. Debounce the filter (if you don't want deferred rendering)

```jsx
import { useState, useEffect } from "react";

function useDebouncedValue(value, delay = 200) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(id);
  }, [value, delay]);
  return debounced;
}
```

Use `const debouncedQuery = useDebouncedValue(query, 200);` and filter with `debouncedQuery`. Keep the raw `query` bound to the input so it stays controlled and responsive.

## 3. Memoize the rows so they don't re-render on every keystroke

If `Table` or `Row` re-renders on each keystroke even when its data hasn't changed, wrap them:

```jsx
const Row = React.memo(function Row({ row, onSelect }) {
  return <tr onClick={() => onSelect(row.id)}>{/* cells */}</tr>;
});
```

Pitfalls that defeat `memo`:
- **Inline functions and objects as props.** Pass `useCallback` handlers and `useMemo` objects, or hoist them out of the component.
- **Filter logic inside render without `useMemo`.** Each render recreates the array, so children always see a "new" prop.

## 4. Use stable keys

Keys must be stable IDs, not array indexes, especially when rows are filtered. Index keys cause React to reuse and reshuffle DOM nodes incorrectly and makes filtering slower.

```jsx
{filtered.map((row) => <Row key={row.id} row={row} />)}
```

## 5. Virtualize long tables

If the table renders hundreds or thousands of rows, the DOM is the bottleneck no matter how you filter. Use a virtualizer such as TanStack Virtual or react-window:

```jsx
import { useVirtualizer } from "@tanstack/react-virtual";
// Render only the visible rows; the virtualizer handles the rest.
```

Even with virtualization, keep steps 1 or 2 in place so filtering itself doesn't block typing.

## 6. Make the filter function cheap

- Lowercase and precompute searchable strings once, not per keystroke:

```js
const indexed = rows.map((r) => ({
  row: r,
  haystack: Object.values(r).join(" ").toLowerCase(),
}));

function filterRows(indexed, q) {
  const needle = q.trim().toLowerCase();
  if (!needle) return indexed.map((x) => x.row);
  return indexed.filter((x) => x.haystack.includes(needle)).map((x) => x.row);
}
```

- Avoid building regexes or sorting inside the filter loop.

## Confirm where the time goes

Open React DevTools → Profiler, click record, type a few characters, and stop. Look at:
- **Which components re-rendered** (if unrelated components show up, add `memo` or move state down).
- **Flamegraph width of the table** (if it's wide, it's rendering too many rows, so virtualize).
- **Long tasks in the Chrome Performance tab** (if the time is in filtering code, optimize the filter or defer it).

## Quick checklist

1. Put the input's state in the lowest component that needs it.
2. Defer or debounce the filter value.
3. `useMemo` the filtered result.
4. `React.memo` rows, with stable callbacks.
5. Use stable `key`s.
6. Virtualize if there are more than a few hundred rows.

If you share the component that holds the filter state and the table/row component, I can point to the specific cause.

### `expert_persona` (617 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

my React dashboard table is lagging when typing in the filter box
```
**Exact response received:**
Typing lag in a filtered table almost always comes from one cause: every keystroke re-filters and re-renders the entire table synchronously. The fixes below are listed roughly in order of impact.

## 1. Keep the input state separate from the filter state

The input should update immediately. Only the expensive filtering should be deferred.

```tsx
import { useState, useDeferredValue, useMemo } from "react";

function DashboardTable({ rows }: { rows: Row[] }) {
  const [query, setQuery] = useState("");          // updates on every keystroke (cheap)
  const deferredQuery = useDeferredValue(query);   // lags behind when React is busy

  const filtered = useMemo(() => {
    const q = deferredQuery.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter(r =>
      Object.values(r).some(v => String(v).toLowerCase().includes(q))
    );
  }, [rows, deferredQuery]);

  return (
    <>
      <input value={query} onChange={e => setQuery(e.target.value)} />
      <Table rows={filtered} />
    </>
  );
}
```

`useDeferredValue` keeps the input responsive and lets the table catch up in a lower-priority render. If you're on an older React version, use `useTransition` or a debounce (about 150–300 ms) instead.

## 2. Make the rows cheap to re-render

If the table re-renders with the same data, make the row component skip work:

```tsx
const Row = React.memo(function Row({ row, onSelect }: RowProps) {
  return (
    <tr onClick={() => onSelect(row.id)}>
      <td>{row.name}</td>
      {/* ... */}
    </tr>
  );
});
```

Then keep the props referentially stable:
- Wrap callbacks passed to rows in `useCallback`.
- Don't create objects or arrays inline in props, such as `style={{...}}` or `columns={[...]}`. Hoist them outside the component or memoize them.
- Use a stable `key={row.id}`, never the array index. Index keys force remounts when the filtered list changes.

## 3. Virtualize large tables

If you have more than a few hundred rows, rendering them all is the real bottleneck, and no amount of memoization fixes that. Render only the visible rows:

- **TanStack Virtual** (`@tanstack/react-virtual`) for a custom table
- **react-window** or **react-virtuoso** for a simpler drop-in

## 4. If you use TanStack Table

Don't mix a global filter with manual filtering. Let the library do it, and make sure you have the filtered row model:

```tsx
const table = useReactTable({
  data,
  columns,
  state: { globalFilter },
  onGlobalFilterChange: setGlobalFilter,
  getCoreRowModel: getCoreRowModel(),
  getFilteredRowModel: getFilteredRowModel(),
});
```

Also memoize `data` and `columns` (`useMemo`/module scope). If they change identity on every render, the table recomputes its row model every time.

## 5. Check for the usual suspects

- **Expensive cell renderers** such as formatting dates, currency, or charts inside each cell. Memoize them or precompute the display values once when the data loads.
- **Parent state updates on each keystroke.** If the filter text lives in a parent context or Redux store that many components subscribe to, move the state closer to the input or limit what subscribes to it.
- **Heavy CSS** like box-shadows, filters, or `position: sticky` across hundreds of cells. These make each repaint more expensive.
- **Search on every field with `JSON.stringify`** or regex compilation inside the filter loop. Precompute a lowercase search string per row once, when the data arrives.

```ts
const indexed = useMemo(
  () => rows.map(r => ({ row: r, haystack: Object.values(r).join(" ").toLowerCase() })),
  [rows]
);
```

## How to confirm the cause

Open React DevTools → Profiler, click record, type a few characters, and stop. Look at:
- How many components re-rendered per keystroke. If it's the whole table, apply steps 1 and 2.
- Which component has the longest commit time. That's your hotspot.
- If the render is fast but the frame still drops, the cost is in layout or paint, so look at CSS and DOM size, which points to virtualization.

If you paste the component that renders the table and the filter logic, I can point to the specific cause.

### `baseline_off` (490 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
my React dashboard table is lagging when typing in the filter box
```
**Exact response received:**
Typing lag in a filtered table usually means each keystroke re-renders the whole table and re-runs the filter over every row. The fixes below are roughly in order of impact.

**1. Separate the input state from the filtered results**

If the input and the table share one state update, every keystroke re-renders the table synchronously. Use `useDeferredValue` (React 18+) so the input stays responsive and the table catches up:

```jsx
import { useState, useDeferredValue, useMemo } from "react";

function Dashboard({ rows }) {
  const [query, setQuery] = useState("");
  const deferredQuery = useDeferredValue(query);

  const filteredRows = useMemo(() => {
    const q = deferredQuery.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter(r =>
      Object.values(r).some(v => String(v).toLowerCase().includes(q))
    );
  }, [rows, deferredQuery]);

  return (
    <>
      <input value={query} onChange={e => setQuery(e.target.value)} />
      <Table rows={filteredRows} />
    </>
  );
}
```

Alternatively, debounce the filter value by about 150–300 ms with `setTimeout`/`clearTimeout` in a `useEffect`. Debouncing is more predictable, but `useDeferredValue` is usually the better first choice.

**2. Memoize the table and its rows**

If the table re-renders on every keystroke, even when its data hasn't changed, wrap the expensive parts in `React.memo`:

```jsx
const Row = React.memo(function Row({ row, columns }) {
  return (
    <tr>
      {columns.map(c => <td key={c.key}>{row[c.key]}</td>)}
    </tr>
  );
});
```

Make sure the props are stable. Inline objects, arrays, or callbacks like `columns={[...]}` or `onClick={() => ...}` defeat `memo`. Define `columns` outside the component or wrap it in `useMemo`, and wrap handlers in `useCallback`.

**3. Keep keys stable**

Use a real unique ID as the `key`, not the array index. Index keys cause React to remount or reshuffle rows when the filtered list changes.

```jsx
{rows.map(r => <Row key={r.id} row={r} columns={columns} />)}
```

**4. Virtualize large lists**

If you're rendering thousands of rows, the DOM itself is the bottleneck, and no amount of memoization fully fixes that. Use a virtualizer such as `@tanstack/react-virtual` or `react-window`. TanStack Table combined with TanStack Virtual is a common pairing.

**5. Make the filter itself cheaper**

- Precompute a lowercase searchable string per row once, when the data loads, instead of calling `String(v).toLowerCase()` on every field on every keystroke.
- Filter only on the columns that matter, not `Object.values` of everything.

```jsx
const indexed = useMemo(
  () => rows.map(r => ({ row: r, text: Object.values(r).join(" ").toLowerCase() })),
  [rows]
);
const filtered = useMemo(
  () => indexed.filter(x => x.text.includes(q)).map(x => x.row),
  [indexed, q]
);
```

**To pinpoint the cause**

Open React DevTools → Profiler, click "Record," type a few characters, and stop. Look at which components rerender and how long each takes. If the time is in the table body, it's rendering; if it's in your filter function, it's computation. Also check whether a parent component (such as a layout or context provider) is re-rendering on every keystroke and pulling the table along with it.

If you share the component code (the filter handler, how the rows are passed in, and the row count), I can point to the specific cause.

---

## `C02_microservice_sync` (C_moderate) — `we need to keep inventory synced between two microservices when orders happen`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['transactional outbox', 'idempotency keys', 'correlation ID', 'circuit breaker', 'bounded retries', 'event sourcing', 'event bus', 'order event']` (22 tok, 1130.69 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — B is rigorous and reasonably tight, while A's consumer code can commit partial reservations and publishes inside the transaction, and C is the most bloated and pairs per-SKU partitioning with multi-line order events without reconciling them.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (777 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: transactional outbox, idempotency keys, correlation ID, circuit breaker, bounded retries, event sourcing, event bus, order event. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

we need to keep inventory synced between two microservices when orders happen
```
**Exact response received:**
The most reliable pattern is **event-driven with a reservation model**. The order service publishes events, and the inventory service reacts to them. Each step needs to be safe to retry, because any message can be delivered more than once or fail partway through.

## Architecture

```
Order Service ──(tx: order row + outbox row)──► Outbox relay ──► Event bus (Kafka/SNS/RabbitMQ)
                                                                        │
Inventory Service ◄──────────── consumer (idempotent) ◄─────────────────┘
```

Events:
- `OrderPlaced { eventId, orderId, lines: [{sku, qty}], occurredAt }`
- `OrderCancelled { eventId, orderId, lines }`
- `OrderFulfilled { eventId, orderId }` (optional, to convert reservations into decrements)

Inventory tracks `on_hand` and `reserved`. Available stock is `on_hand - reserved`.

## Invariants to enforce

**1. Atomic publish (transactional outbox).** Never do `db.save(order)` followed by `bus.publish(...)`. If the process crashes between them, you lose the event or emit one for an order that doesn't exist. Write the event to an `outbox` table in the same transaction as the order, then let a relay publish it.

```sql
BEGIN;
INSERT INTO orders (id, status, ...) VALUES ('o-123', 'PLACED', ...);
INSERT INTO outbox (id, aggregate_id, type, payload, correlation_id, created_at)
VALUES (gen_random_uuid(), 'o-123', 'OrderPlaced', '{...}', 'corr-789', now());
COMMIT;
```

The relay polls unpublished rows (or uses CDC such as Debezium), publishes them, and marks them sent. Delivery is at-least-once, so consumers must dedupe.

**2. Idempotent consumers.** Duplicates are normal. Record processed event IDs in the same transaction as the inventory change:

```python
def handle_order_placed(event):
    with db.transaction():
        if db.exists("processed_events", event.event_id):
            return  # already applied
        for line in event.lines:
            # Conditional update: never oversell, and safe under concurrency
            rows = db.execute("""
                UPDATE inventory
                SET reserved = reserved + %s
                WHERE sku = %s AND (on_hand - reserved) >= %s
            """, (line.qty, line.sku, line.qty))
            if rows == 0:
                raise InsufficientStock(line.sku)  # see failure handling below
        db.insert("processed_events", event.event_id)
```

The `processed_events` insert and the stock change commit together, so a redelivered event can't reserve twice.

**3. Idempotent reservations.** Make the reservation itself keyed by `(orderId, sku)` with a unique constraint. This protects you even if the event ID changes, for example when a producer retries with a new event.

**4. Correlation ID.** Generate it at the API edge, store it in the outbox row, and copy it into message headers and every log line on both services. This is what lets you trace "order o-123 → reservation → stock change" across services.

**5. Bounded retries and a dead-letter queue.** Retry transient failures (timeouts, deadlocks) with exponential backoff and a cap, such as 5 attempts. After that, move the message to a DLQ and alert. Don't retry forever, because a poison message will block its partition.

**6. Handle business failures explicitly.** "Insufficient stock" is not a transient error and should not be retried. Options:
- Emit `InventoryRejected { orderId, sku }`, and have the order service cancel or flag the order.
- Or let the order be accepted and mark it as backordered.

Pick one, and make sure the order service handles the rejection event.

**7. Compensation on cancel.** `OrderCancelled` must release reservations, and it must be idempotent in the same way. Also add a **reservation TTL**: if an order never reaches a terminal state within, say, 30 minutes, a sweeper releases its reservation. Otherwise a crashed flow leaks stock forever.

**8. Ordering.** Use `sku` or `orderId` as the partition key so events for the same item are processed in order. If you can't guarantee order, include a version number on each order and ignore events older than the last applied version.

**9. Circuit breaker (only if any call is synchronous).** If the order service calls inventory's HTTP API directly, wrap it in a circuit breaker with a timeout, so an inventory outage fails fast rather than piling up threads. A pure event-driven design avoids most of this, which is one reason to prefer it.

**10. Reconciliation.** Events can still drift due to bugs or manual edits. Run a nightly job that compares `reserved` against the sum of open orders' reserved lines and logs or fixes mismatches. Treat it as a safety net, not the primary mechanism.

## Practical recommendation

1. Start with the outbox table and an idempotent consumer. These two prevent most real-world bugs.
2. Use a conditional `UPDATE ... WHERE available >= qty` so you never go negative, regardless of concurrency.
3. Add the DLQ, correlation IDs, and the reconciliation job before going to production.
4. Skip full event sourcing unless you need a history of every stock change for audit. The outbox plus a reservation table covers the sync requirement with far less complexity.

If you tell me your stack (language, broker, database), I can write the concrete outbox relay and consumer for it.

### `expert_persona` (905 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

we need to keep inventory synced between two microservices when orders happen
```
**Exact response received:**
The most reliable approach is to make **one service the owner of inventory**, have the other publish order events through a transactional outbox, and have the owner apply those events idempotently. Avoid two-way direct writes, which lead to lost updates and drift.

## 1. Pick the source of truth

- **Inventory service owns stock levels.** The order service never edits quantities directly. It requests reservations or emits events.
- Model stock as **on-hand** and **reserved** (or **available = on_hand − reserved**), not a single number. This makes reservations, cancellations, and returns explicit.

## 2. Choose the interaction style

**Option A: Event-driven (recommended for most systems)**
- Order service publishes `OrderPlaced`, `OrderCancelled`, `OrderShipped`, and `OrderReturned`.
- Inventory consumes them and adjusts reserved/on-hand.
- Good for decoupling and resilience. Accepts eventual consistency.

**Option B: Synchronous reserve/release (saga)**
- Order calls `POST /inventory/reservations`. Inventory returns success or "insufficient stock."
- On payment failure or timeout, order calls `DELETE /reservations/{id}`.
- Gives immediate feedback to the checkout flow, but adds runtime coupling.

**Hybrid (common in practice):** synchronous reservation at checkout for an accurate "in stock" answer, plus async events for fulfillment, cancellations, and returns.

## 3. Make publishing reliable: the transactional outbox

Never do `db.save(order); broker.publish(event);` separately. A crash between the two loses or duplicates events.

```sql
-- In the order service's database, in the SAME transaction as the order insert
INSERT INTO orders (id, status, ...) VALUES (...);
INSERT INTO outbox (id, aggregate_type, aggregate_id, event_type, payload, created_at)
VALUES (gen_random_uuid(), 'order', :order_id, 'OrderPlaced', :json, now());
```

A relay (Debezium CDC, or a poller that publishes unsent rows and marks them sent) pushes outbox rows to the broker. This guarantees at-least-once delivery, so consumers must be idempotent.

## 4. Event contract

```json
{
  "event_id": "7f3c...-uuid",
  "event_type": "OrderPlaced",
  "occurred_at": "2026-12-07T10:15:00Z",
  "order_id": "ord_123",
  "lines": [
    { "line_id": "ord_123-1", "sku": "SKU-42", "qty": 2 }
  ]
}
```

Rules:
- Include a **unique event_id** and a **stable line_id** so every adjustment is individually identifiable.
- Put events in a **version field** (`schema_version`) so you can evolve them.
- Include **what happened**, not "set quantity to X." Use deltas, not absolute values, so you don't overwrite concurrent changes.

## 5. Consume idempotently with atomic updates

In the inventory service, record processed events and update stock in one transaction:

```sql
BEGIN;

-- 1. Dedupe: fails on redelivery
INSERT INTO processed_events (event_id, processed_at)
VALUES (:event_id, now())
ON CONFLICT (event_id) DO NOTHING;
-- If 0 rows inserted, already processed: ROLLBACK and ack the message.

-- 2. Reserve atomically; never read-then-write in app code
UPDATE inventory
SET reserved = reserved + :qty
WHERE sku = :sku
  AND on_hand - reserved >= :qty;   -- guard against oversell
-- If 0 rows updated: insufficient stock -> emit InventoryRejected or alert.

COMMIT;
```

The `WHERE ... >= :qty` guard is critical. Without it, concurrent consumers oversell under race conditions. Alternatives are optimistic concurrency with a `version` column, or a serialized per-SKU queue.

## 6. Lifecycle mapping

| Order event | Inventory action |
|---|---|
| `OrderPlaced` / reservation | `reserved += qty` (guarded) |
| `OrderCancelled` (before ship) | `reserved -= qty` |
| `OrderShipped` | `reserved -= qty`, `on_hand -= qty` |
| `OrderReturned` / restocked | `on_hand += qty` |
| Reservation TTL expires (unpaid) | `reserved -= qty` via a scheduled sweep |

Each row should be keyed by `line_id` so a cancel for a line can't release more than was reserved. Enforce that `reserved` never goes negative.

## 7. Ordering and concurrency

- Partition the broker topic by **SKU** (or warehouse + SKU). Events for the same SKU are then processed in order by one consumer.
- Use a per-line state machine so out-of-order events (e.g., `Cancelled` before `Placed`) are detected and handled, not silently applied.

## 8. Failure handling

- **Retries** with exponential backoff, then a **dead-letter queue** for poison messages.
- **Alert on DLQ depth** and on consumer lag. Silent drift is the main risk.
- **Reservation TTLs** so abandoned checkouts don't lock stock forever.

## 9. Reconciliation (don't skip this)

Even with the above, drift happens through bugs, manual adjustments, and lost messages. Run a periodic job:

- Compare order-derived expectations (sum of active reservations per SKU) with inventory's `reserved` values.
- Report or auto-correct discrepancies above a threshold, and log every correction for audit.
- Provide a manual "recount" path that writes an audited adjustment event instead of editing rows directly.

## 10. Operational checklist

- [ ] Inventory is the single writer of stock quantities.
- [ ] Outbox pattern used for all publishing.
- [ ] Consumers are idempotent (processed-events table or natural-key upserts).
- [ ] Atomic, guarded decrements, never read-modify-write in code.
- [ ] Events are deltas keyed by stable IDs.
- [ ] Partitioning by SKU to preserve per-item ordering.
- [ ] DLQ, consumer lag, and drift metrics with alerts.
- [ ] Reservation expiry for unpaid orders.
- [ ] Scheduled reconciliation with an audit trail.
- [ ] Contract tests for event schemas, plus tests that replay duplicate and out-of-order events.

## Summary

Make inventory the owner, use reserve-then-confirm (or event deltas) to change stock, send events through a transactional outbox, make consumers idempotent with guarded atomic updates, and run reconciliation to catch what slips through. If you tell me your broker (Kafka, RabbitMQ, SNS/SQS), database, and whether checkout needs a synchronous stock answer, I can make this concrete with specific code for your stack.

### `baseline_off` (579 words, invariants=4/5, missed=['correlation / versioning'])
**Exact prompt sent:**
```text
we need to keep inventory synced between two microservices when orders happen
```
**Exact response received:**
The most robust approach is usually **event-driven with the transactional outbox pattern**. The order service publishes an event when an order is placed, and the inventory service consumes it and adjusts stock idempotently. Here's a practical setup.

## Recommended architecture

```
Order Service                      Broker (Kafka/RabbitMQ/SNS+SQS)       Inventory Service
-------------                      ---------------------------------      ----------------
1. DB tx: insert order
   + insert outbox row
2. Outbox relay polls/CDC  ──────► OrderPlaced event ─────────────────► 3. Consume, dedupe,
                                                                          reserve/decrement stock
                                   ◄───── InventoryReserved / Rejected ◄─ 4. Publish result
5. Update order status (confirmed/cancelled)
```

## Why not synchronous HTTP calls alone?

You can call the inventory API directly during checkout, but then:
- A network blip or inventory outage fails orders.
- If the order DB write fails after stock was decremented, you have drift.
- Retries can double-decrement.

Use synchronous calls only if you need an immediate yes/no at checkout. Even then, pair them with a reservation (see below).

## Key patterns

**1. Transactional outbox (order service)**
Write the order and the event in the same DB transaction so you never have one without the other:

```sql
BEGIN;
INSERT INTO orders (id, status, ...) VALUES (...);
INSERT INTO outbox (id, aggregate_id, type, payload, created_at)
VALUES (gen_random_uuid(), :order_id, 'OrderPlaced', :payload, now());
COMMIT;
```

A relay (Debezium, or a simple poller) reads unsent outbox rows, publishes them, and marks them sent.

**2. Idempotent consumer (inventory service)**
Brokers deliver at-least-once, so the same event can arrive twice. Track processed event IDs in the same transaction as the stock change:

```python
def handle_order_placed(event):
    with db.transaction() as tx:
        if tx.exists("processed_events", event["event_id"]):
            return  # already applied
        for line in event["items"]:
            # Conditional update prevents overselling
            rows = tx.execute("""
                UPDATE inventory
                SET reserved = reserved + :qty
                WHERE sku = :sku AND (on_hand - reserved) >= :qty
            """, qty=line["qty"], sku=line["sku"])
            if rows == 0:
                tx.insert("inventory_failures", ...)
                publish("InventoryRejected", event["order_id"])
                return
        tx.insert("processed_events", event["event_id"])
        publish("InventoryReserved", event["order_id"])
```

**3. Reserve, then commit**
Use two states: `reserved` (held for a pending order) and `on_hand` (physically available). On payment success, convert reserved to a decrement. On cancel or timeout, release the reservation. This avoids the classic problem where stock is gone but the order fails.

**4. Compensation**
If the order fails after inventory was reserved (payment declined, user cancelled), publish `OrderCancelled` and have inventory release the hold. Make the release idempotent too.

**5. Ordering and keys**
Partition by SKU (or order ID) if you need per-item ordering. Include a stable `event_id` and a version or timestamp so stale events can be detected.

## Failure handling checklist

- **Retries with backoff** on the consumer, then a **dead-letter queue** for poison messages.
- **Reservation timeouts**: a sweeper releases holds that were never confirmed (e.g., after 15 minutes).
- **Reconciliation job**: nightly, compare order-derived quantities against inventory counts and alert on drift. This catches bugs you didn't anticipate.
- **Observability**: log `order_id` and `event_id` on both sides so you can trace one order end to end.

## Practical starting point

If you're early and want something simple:
1. Use an outbox table plus a poller in the order service.
2. Use a broker you already run (SQS, RabbitMQ, or Kafka).
3. Make the inventory consumer idempotent with a `processed_events` table.
4. Add a reservation state and a release-on-cancel path.
5. Add a reconciliation job before you go to production.

If you tell me your stack (languages, DB, broker, and whether you need real-time checkout stock checks or can accept eventual consistency), I can sketch the concrete code and schema for your setup.

---

## `C03_docker_harden` (C_moderate) — `make this python service dockerfile ready for production`
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['multi-stage build', 'pinned digest/tag', 'non-root USER', 'minimal/distroless base', 'read-only rootfs', 'build', 'tag', 'push']` (18 tok, 493.31 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — A is the most complete and builds as written given its stated assumptions (root-owned code, native-dependency and health-endpoint caveats), though somewhat long, while B leaves code app-writable and trusts all proxy headers, and C's placeholder digest breaks the build and it omits that gunicorn must be in requirements.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 3}}`

### `cue_primer_on` (459 words, invariants=4/5, missed=['multi-stage'])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: multi-stage build, pinned digest/tag, non-root USER, minimal/distroless base, read-only rootfs, build, tag, push. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

make this python service dockerfile ready for production
```
**Exact response received:**
I haven't seen your current Dockerfile, so this assumes a typical layout: `requirements.txt` at the root, a WSGI app at `app/main.py` exposing `app`, and port 8000. Paste your file if it differs and I'll adapt it.

## Dockerfile

```dockerfile
# syntax=docker/dockerfile:1.7

# Pin by digest for reproducible builds. Resolve it with:
#   docker buildx imagetools inspect python:3.12-slim-bookworm
ARG BASE=python:3.12-slim-bookworm@sha256:REPLACE_WITH_REAL_DIGEST

# ---- Build stage: compilers and build deps live only here ----
FROM ${BASE} AS builder
ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
# Add --require-hashes with a hashed lockfile for full supply-chain pinning.
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# ---- Runtime stage: no compilers, no pip cache, no build tools ----
FROM ${BASE} AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Fixed UID/GID so Kubernetes runAsNonRoot and volume perms are predictable
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
# Code is root-owned and read-only to the app user
COPY . .

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

# Gunicorn writes worker heartbeats to a temp dir; /dev/shm works on a read-only rootfs
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "4", \
     "--worker-tmp-dir", "/dev/shm", "--access-logfile", "-", "app.main:app"]
```

If the app is ASGI (FastAPI, Starlette), replace the CMD with `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4`.

## .dockerignore

```
.git
.gitignore
**/__pycache__
**/*.pyc
.venv
venv
.env
.env.*
tests/
docs/
*.md
Dockerfile
.dockerignore
```

Excluding `.env` files keeps secrets out of image layers.

## Run with a hardened runtime

```bash
docker run --rm -p 8000:8000 \
  --read-only --tmpfs /tmp \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --pids-limit=256 --memory=512m \
  registry.example.com/team/svc:1.4.2
```

In Kubernetes, the equivalent is `securityContext` with `runAsNonRoot: true`, `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, and `capabilities.drop: [ALL]`, plus an `emptyDir` mounted at `/tmp`.

## Build, tag, push

```bash
VERSION=1.4.2
IMAGE=registry.example.com/team/svc

docker buildx build \
  --platform linux/amd64 \
  --provenance=true --sbom=true \
  -t "$IMAGE:$VERSION" \
  --push .

# Get the digest for deploy manifests and promotion
docker buildx imagetools inspect "$IMAGE:$VERSION" --format '{{json .Manifest.Digest}}'
```

Deploy by digest (`$IMAGE@sha256:...`) rather than by mutable tag. Don't use `latest` in production.

## Notes

- **Distroless:** For a smaller attack surface, use `gcr.io/distroless/python3-debian12` as the runtime base. Its Python version must match the builder's, and there is no shell, so the HEALTHCHECK must move to your orchestrator. Compiled wheels from the slim builder may also need to be rebuilt against the distroless Python.
- **Dependency pinning:** Generate a hashed lockfile (for example with `pip-compile --generate-hashes` or `uv pip compile --generate-hashes`) and install with `--require-hashes`.
- **Scanning:** Run `docker scout cves` or `trivy image` on the built image before pushing to production.

### `expert_persona` (656 words, invariants=4/5, missed=['multi-stage'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

make this python service dockerfile ready for production
```
**Exact response received:**
I don't have your Dockerfile or project files, so this is a production-ready template for a typical Python web service (FastAPI or other ASGI app, `requirements.txt`, entrypoint `app/main.py` exposing `app`, and a `/health` endpoint). Adjust the marked values to match your project.

## Dockerfile

```dockerfile
# syntax=docker/dockerfile:1.7
# Requires BuildKit (default in modern Docker).

ARG PYTHON_VERSION=3.12
# For reproducible builds, pin a digest once you've chosen a base:
#   FROM python:3.12-slim-bookworm@sha256:<digest>
ARG BASE_IMAGE=python:${PYTHON_VERSION}-slim-bookworm

# ---------- Stage 1: build dependencies into a virtualenv ----------
FROM ${BASE_IMAGE} AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

# Build tools are only needed here, not in the runtime image.
# Uncomment if you have packages that compile C extensions (e.g., psycopg2):
# RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
#     && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r /tmp/requirements.txt

# ---------- Stage 2: minimal runtime image ----------
FROM ${BASE_IMAGE} AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8000 \
    WEB_CONCURRENCY=2

# Unprivileged system user with no login shell
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
# Code is owned by root and read-only to the app user (defense in depth)
COPY . .

USER app

EXPOSE 8000

# Exec-form healthcheck: no curl needed in the image
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"]

# SIGTERM triggers Gunicorn's graceful shutdown
STOPSIGNAL SIGTERM

# Exec form so the process gets signals directly (no shell wrapper).
# Gunicorn with Uvicorn workers for ASGI apps.
# For Flask/WSGI, drop "-k uvicorn.workers.UvicornWorker" and use "app:app" accordingly.
CMD ["gunicorn", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "-b", "0.0.0.0:8000", \
     "--graceful-timeout", "30", \
     "--timeout", "60", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "app.main:app"]
```

## `.dockerignore`

Keep this next to the Dockerfile. It keeps secrets, VCS data, and caches out of the build context.

```gitignore
.git
.gitignore
.github
.venv
venv
env
__pycache__/
*.py[cod]
*.egg-info/
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
htmlcov/
tests/
docs/
.env
.env.*
*.log
Dockerfile
.dockerignore
docker-compose*.yml
```

## `requirements.txt` requirements

Your runtime dependencies must include the web server:

```
fastapi==<pinned>
uvicorn==<pinned>
gunicorn==<pinned>
```

Pin every version. For full reproducibility, generate hashes with `pip-compile --generate-hashes` (pip-tools) or use `uv pip compile --generate-hashes`.

## Run it securely

```bash
docker build -t my-service:1.0.0 .

docker run -d --name my-service \
  --init \
  --read-only --tmpfs /tmp \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -p 8000:8000 \
  -e WEB_CONCURRENCY=4 \
  --env-file .env \
  my-service:1.0.0
```

- `--read-only` with `--tmpfs /tmp` is required because Gunicorn writes heartbeat files to `/tmp`.
- `--init` gives you a proper PID 1 for signal handling and zombie reaping.

## Production checklist

1. **Health endpoint:** Implement `/health` (and ideally a separate readiness check that verifies DB/cache connectivity). The healthcheck fails the container if it doesn't return 200.
2. **Logs:** Write to stdout/stderr only. Use JSON logging if your log aggregator needs it.
3. **Secrets:** Inject at runtime (env vars, orchestrator secrets, or a secret manager). Never `COPY` them into the image.
4. **Concurrency:** Set `WEB_CONCURRENCY` to roughly `2 × CPU cores + 1` for sync-bound apps, or match your container's CPU limit for async workloads. Gunicorn reads this variable automatically.
5. **Scan the image:** Run `trivy image my-service:1.0.0` or `docker scout cves` in CI, and rebuild regularly to pick up base image patches.
6. **Pin the base image by digest** so builds are reproducible.
7. **Resource limits:** Set `--memory` and `--cpus` (or Kubernetes limits) so one container can't starve the host.
8. **Native dependencies:** If a package needs system libraries at runtime (for example, `libpq5` for `psycopg2`), install that library in the `runtime` stage. Install headers and compilers only in the `builder` stage.

If you share your actual Dockerfile, `requirements.txt`, or entrypoint, I can tailor this to your exact framework, dependencies, and port.

### `baseline_off` (474 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
make this python service dockerfile ready for production
```
**Exact response received:**
I can't see your current Dockerfile or service code, so this assumes an ASGI app (FastAPI/Starlette) at `app/main.py` exposing `app`, served on port 8000, with dependencies in `requirements.txt`. Adjust the names as needed.

## `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1.7

# ---------- Base: shared settings ----------
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# ---------- Builder: install dependencies into a venv ----------
FROM base AS builder

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# ---------- Runtime: minimal image, non-root ----------
FROM base AS runtime

RUN groupadd --system --gid 10001 app \
 && useradd  --system --uid 10001 --gid app --home /app --shell /usr/sbin/nologin app

COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
COPY --chown=app:app . .

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"

# Exec form so the app receives SIGTERM directly for graceful shutdown
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "2", \
     "--proxy-headers", "--forwarded-allow-ips", "*", \
     "--timeout-graceful-shutdown", "20"]
```

If the service is Flask or another WSGI app, replace the `CMD` with:

```dockerfile
CMD ["gunicorn", "app.main:app", "--bind", "0.0.0.0:8000", \
     "--workers", "2", "--access-logfile", "-", "--graceful-timeout", "20"]
```

(and add `gunicorn` to requirements).

## `.dockerignore`

```
.git
.gitignore
.env
.env.*
**/__pycache__
**/*.pyc
.venv
venv
.pytest_cache
.mypy_cache
.ruff_cache
tests/
docs/
*.md
Dockerfile
docker-compose*.yml
```

Keeping `.env` out matters: secrets should come from the runtime environment, never the image.

## `requirements.txt`

Pin every dependency, including transitive ones. Generate the file from a lock source:

```bash
pip install pip-tools
pip-compile --generate-hashes -o requirements.txt requirements.in
```

Then install with `pip install --require-hashes -r requirements.txt` in the builder stage for reproducible, tamper-resistant builds.

## Production checklist

- **Pin the base image** by digest once you've chosen a version, e.g. `python:3.12-slim@sha256:...`, and update it regularly for security patches.
- **Run as non-root** (done above) and avoid `--privileged` or extra capabilities.
- **No secrets in the image.** Pass them with `-e`, Compose `env_file`, or your orchestrator's secret store.
- **Stateless and read-only friendly.** Run with `--read-only` and mount a `tmpfs` at `/tmp` if the app doesn't need to write elsewhere.
- **Logs to stdout/stderr**, not files.
- **Scan images** in CI with `trivy image <image>` or `docker scout cves <image>`.
- **Set resource limits** (`--memory`, `--cpus`) and tune `--workers` to the CPU count (roughly 2 × cores + 1 for sync apps).
- **Add a real `/health` endpoint** (liveness) and, if needed, a separate readiness check that verifies database and downstream dependencies.

## Example run

```bash
docker build -t my-service:1.0.0 .
docker run -d --name my-service \
  --read-only --tmpfs /tmp \
  --cap-drop ALL --security-opt no-new-privileges:true \
  --memory 512m --cpus 1 \
  -p 8000:8000 --env-file .env.prod \
  my-service:1.0.0
```

If you share your current Dockerfile, requirements, and entrypoint, I can tailor these changes to your actual setup.

---

## `C04_flaky_tests` (C_moderate) — `our async integration tests pass locally but randomly fail in CI`
- **Hook:** `source=ollama`, `skipped=False`, `cues=['random test failure', 'parallel test execution', 'race condition', 'flaky test', 'CI environment variability']` (18 tok, 502.9 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — C covers the key causes, reproduction steps and fixes concisely for a one-line prompt, while A and B add depth at the cost of considerable length and some flawed commands (A's invalid pytest-randomly seed syntax, B's placeholder Jest sequencer flag).
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 2}, "expert_persona": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 5}}`

### `cue_primer_on` (859 words, invariants=4/5, missed=['clock/time mocking'])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: random test failure, parallel test execution, race condition, flaky test, CI environment variability. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

our async integration tests pass locally but randomly fail in CI
```
**Exact response received:**
Intermittent failures that appear only in CI usually come from one of a few causes: shared state between tests, timing assumptions that CI's slower or more loaded machines break, or environment differences. Here's how to narrow it down.

## 1. Confirm it's flakiness, not a config mismatch

Check the exact CI failure output and compare environments:

- **Versions:** Python/Node version, dependency lockfile, and the async library version (e.g., `pytest-asyncio`, `anyio`, `aiohttp`). A resolver that picks different versions in CI is a common cause.
- **Parallelism:** Does CI run tests with `pytest -n auto` / `jest --maxWorkers`, while your local run is serial?
- **Resources:** CI runners often have 2 vCPUs and shared I/O. Timing that works on your laptop may not hold there.
- **Env vars, timezone, locale, and file system:** Case-sensitive file systems on Linux CI versus macOS locally, and differing `TZ` or `LANG`, cause failures that look random.

To reproduce locally, run the suite in the CI container (`docker run` with the same image) or use `act` for GitHub Actions. If it fails there, you have a reproducible environment.

## 2. Find the flaky tests by repeating them

Run the suite many times to get the failure rate and the failing test names:

```bash
# pytest
pip install pytest-repeat
pytest tests/integration -k test_name --count=50 -x

# or randomize order to expose hidden dependencies
pip install pytest-randomly
pytest -p randomly -p "randomly_seed=..."   # log the seed in CI so you can replay it
```

Under CPU load, which mimics a constrained CI runner, failures show up faster:

```bash
stress-ng --cpu 2 --timeout 600 &   # Linux
pytest tests/integration --count=20
```

## 3. Usual suspects in async integration tests

**a. Fixed `sleep()` used as synchronization.**
```python
await start_server()
await asyncio.sleep(0.5)            # Works locally, fails on a slow CI box
response = await client.get("/health")
```
Replace it with polling against a condition, with a timeout:
```python
async def wait_until(pred, timeout=10, interval=0.05):
    deadline = asyncio.get_running_loop().time() + timeout
    while not await pred():
        if asyncio.get_running_loop().time() > deadline:
            raise TimeoutError("condition not met")
        await asyncio.sleep(interval)
```
Better still, wait for a real readiness signal such as an `asyncio.Event` set by the server, or a health endpoint.

**b. Fixed ports, paths, or names shared across tests or workers.**
With parallel execution, two workers bind to `:8000` or write to `/tmp/test.db`. Use:
- Port `0` and read back the assigned port.
- `tmp_path` / `tmp_path_factory` (pytest) or `os.mkdtemp()`.
- A unique suffix per worker, e.g., `os.environ["PYTEST_XDIST_WORKER"]`.

**c. Leaked tasks and unawaited coroutines.**
A background task from test A is still running (or raises) while test B executes. Make sure every task you create is cancelled and awaited during teardown:
```python
@pytest.fixture
async def service():
    svc = Service()
    task = asyncio.create_task(svc.run())
    yield svc
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
```
Enable `asyncio` debug mode in CI (`PYTHONASYNCIODEBUG=1`) to surface "Task was destroyed but it is pending" warnings.

**d. Event loop scope mismatches.**
If a fixture is session-scoped but the loop is function-scoped (or vice versa), you get "attached to a different loop" errors that appear only sometimes. Align the scopes of the loop and async fixtures, e.g., `@pytest.mark.asyncio(loop_scope="session")` in recent `pytest-asyncio` versions.

**e. Shared database or state without isolation.**
Use a per-test transaction that rolls back, a per-worker schema, or truncation in teardown. Tests that depend on row counts or IDs break under parallelism or random ordering.

**f. Race between startup and first request.**
The app object exists, but background initialization (connection pools, migrations, cache warmup) hasn't finished. Gate tests on an explicit "ready" state.

**g. Assertions on ordering of concurrent operations.**
If the test asserts that `gather()` results or event callbacks arrive in a specific order, that order is not guaranteed. Compare sets, or sort, or wait for all results to be collected before asserting.

**h. Timeouts that are too tight.**
Wrap operations in `asyncio.wait_for(..., timeout=...)` with a generous timeout in CI, and make sure the failure message says which step timed out.

## 4. Make the failure diagnosable in CI

- Run with `--count` or `pytest-rerunfailures` on the job temporarily, to measure the rate.
- Upload logs and server output as CI artifacts on failure.
- Print the random seed and the test order.
- Add `-p no:cacheprovider` and `--strict-markers` to rule out cache and marker issues.
- Set `timeout` per test with `pytest-timeout` so a hang produces a stack dump instead of a silent CI timeout.

## 5. Quarantine while you fix

If you need CI green in the meantime, mark the known-flaky tests with a clear reason and track them:
```python
@pytest.mark.flaky(reruns=2, reason="race on server startup, see TICKET-123")
```
Don't leave this in place permanently. Reruns hide real races.

## Suggested order of work

1. Get the failing test names from several CI runs.
2. Reproduce them locally with `--count=50` under CPU stress or in the CI container.
3. Check each suspect against the list above, starting with `sleep()`-based sync, fixed ports/paths, and leaked tasks, which cause most of these failures.
4. Fix and rerun 50+ times in CI-like conditions before trusting the fix.

If you share the failing test, the fixture setup, and the CI error output, I can point to the specific race.

### `expert_persona` (761 words, invariants=4/5, missed=['isolation (ports/DB)'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

our async integration tests pass locally but randomly fail in CI
```
**Exact response received:**
Random failures that appear only in CI usually come from one of a few causes. Work through them in order of likelihood.

## 1. Most likely: shared state or test interference

Tests pass alone but fail when they run concurrently or in a different order. CI often runs with more parallelism, different ordering, or a fresh process per shard.

- **Fixed resources:** hardcoded ports, file paths (`/tmp/test.db`), database names, Redis keys, or queue names. Two tests or two CI shards collide on them.
- **Global or module-level state:** singletons, caches, class-level mutable attributes, or `os.environ` changes that leak between tests.
- **Event loop leakage:** a loop or async client created at module scope and reused across tests. In pytest-asyncio, check the `loop_scope` and fixture scope. In Jest, check for open handles.

**Fix:** give each test its own resources. Use `port=0` or a free-port helper, unique schema or DB names (for example, a suffix from `uuid4`), and `tmp_path` or `mkdtemp` for files. Reset or re-create singletons in fixtures.

## 2. Missing awaits and unsynchronized concurrency

Locally, a task often finishes fast enough to hide the bug. Under CI load, the timing changes.

- Fire-and-forget tasks (`asyncio.create_task` or `void promise`) that the test never awaits.
- Assertions run before the async side effect completes.
- Races between `gather` results and shared mutable state.
- Unawaited coroutines. Python emits `RuntimeWarning: coroutine ... was never awaited`. Check CI logs for it.

**Fix:** await everything the test depends on. Replace sleeps with explicit conditions:

```python
async def wait_until(pred, timeout=5.0, interval=0.05):
    deadline = asyncio.get_running_loop().time() + timeout
    while not await pred():
        if asyncio.get_running_loop().time() > deadline:
            raise TimeoutError("condition not met")
        await asyncio.sleep(interval)
```

Also make sure background tasks are cancelled and awaited in teardown.

## 3. Timing assumptions and hardcoded sleeps

- `await asyncio.sleep(0.5)` "to let things settle" works on a fast laptop and fails on a loaded shared runner.
- Tight timeouts on `wait_for`, `expect`, or HTTP clients.
- Assertions on wall-clock time or ordering that is not guaranteed.

**Fix:** poll for the actual condition with a generous timeout (5–30s is fine for integration tests). Don't assert on elapsed time unless you are testing timing and control the clock.

## 4. Environment differences between local and CI

Check these explicitly:

- **Parallelism:** CI may run `pytest -n auto` or Jest workers that your local run doesn't use. Try `-n 4` locally.
- **CPU count:** CI runners often have 2 vCPUs. Simulate with `taskset -c 0,1` locally.
- **Service readiness:** Docker service containers (Postgres, Redis, Kafka) may accept connections before they're ready. Add a health-check wait, not a sleep.
- **Versions:** the CI image may resolve different dependency versions. Pin them and compare lockfiles.
- **Env vars, timezone, locale, filesystem case sensitivity:** Linux CI is case-sensitive, and macOS is often not. Check `TZ` and `LANG`.
- **Network:** DNS resolution, proxies, or calls to `localhost` vs `127.0.0.1` (IPv6 `::1` resolution differs).

## 5. Diagnose it with reproduction, not guesswork

You need to make the flake happen on demand:

```bash
# Repeat the suite until it fails (pytest)
pytest --count 50 -x tests/integration        # pytest-repeat
pytest -p randomly                            # randomize order; print the seed on failure

# Jest
npx jest --runInBand --detectOpenHandles --testSequencer <custom>
for i in $(seq 30); do npx jest tests/integration || break; done

# Stress the machine while testing
stress-ng --cpu 4 &   # then run the tests
```

Also:

- Set `PYTHONASYNCIODEBUG=1` to catch slow callbacks and unawaited work.
- Run with `-p no:randomly` and then with randomization to see whether ordering matters.
- In CI, upload logs, timings, and the random seed as artifacts on failure. Use `--durations` to find slow tests.
- Check whether failures cluster on one shard, one test file, or one time window.

## 6. Stopgaps, with caution

- Retries (`pytest-rerunfailures --reruns 2`, Jest `retryTimes`) can unblock a pipeline, but they hide the bug. Track which tests retry and fix them.
- Quarantine a flaky test with a tracking ticket rather than deleting it or leaving it red.

## Suggested order of work

1. Reproduce locally with repeats, parallelism, and CPU limits until the failure appears.
2. Fix shared resources and global state first, since that is the most common cause.
3. Replace sleeps with condition polling and make sure every task is awaited or cancelled.
4. Add readiness checks for services and pin dependency versions.
5. Remove retries once the root cause is fixed.

If you paste the failing CI error and the test that fails, along with the test runner and language, I can point to the most likely cause.

### `baseline_off` (437 words, invariants=3/5, missed=['clock/time mocking', 'isolation (ports/DB)'])
**Exact prompt sent:**
```text
our async integration tests pass locally but randomly fail in CI
```
**Exact response received:**
Intermittent failures that only show up in CI usually come from timing, shared state, or environment differences. Here are the most common causes, roughly in order of likelihood.

## Likely causes

1. **Timing assumptions.** Fixed `sleep()` calls or tight timeouts pass on a fast laptop and fail on a loaded CI runner. Replace sleeps with polling until a condition holds, or wait on an event.
2. **Shared state across tests.** Module-level caches, singletons, global clients, or a database/file that isn't reset between tests. These make results depend on execution order or on what ran before.
3. **Missing awaits or leaked tasks.** An `asyncio.create_task()` or fire-and-forget call that's never awaited can finish after the test ends, or raise an exception nobody sees. Teardown that doesn't await cancelled tasks causes the same problem.
4. **Event loop scope mismatches.** With pytest-asyncio, a fixture using a different loop scope than the test (function vs. session) can produce "attached to a different loop" errors or hangs. Check `asyncio_default_fixture_loop_scope` and fixture `loop_scope` settings.
5. **Parallel execution.** pytest-xdist, jest workers, or CI matrix jobs can run tests concurrently. Hardcoded ports, temp file paths, or shared database names then collide.
6. **Resource limits.** CI runners often have fewer cores and slower I/O. Thread pools, connection pools, or rate limits that are fine locally can be exhausted there.
7. **Environment differences.** Timezone, locale, env vars, a different OS image, or network access to external services.

## How to reproduce locally

- Run the suite many times: `pytest --count=50` with pytest-repeat, or a shell loop.
- Randomize order: `pytest -p randomly` (pytest-randomly) or `--random-order`.
- Simulate a slow machine: run under CPU stress (`stress-ng --cpu $(nproc)`) while the tests run.
- Run inside the same container image CI uses, e.g. `docker run --rm -it <ci-image>`.
- Enable asyncio debug mode with `PYTHONASYNCIODEBUG=1`, which surfaces slow callbacks and un-awaited coroutines.

## Fixes to check first

- Use port 0 or a random free port instead of hardcoded ports.
- Give each test its own temp dir, database, or schema.
- Make every fixture's teardown await its cleanup and cancel leftover tasks.
- Set explicit timeouts with `asyncio.wait_for()` so hangs fail fast with a clear error instead of stalling the job.
- Use `pytest -p no:randomly` or a fixed seed to confirm whether order dependence is the cause.

To narrow it down, share the CI failure output (the traceback, and which test fails) and the test runner and framework you're using. Failures that show a timeout, a "different loop" error, or a connection refused usually point to different causes, and the traceback will tell us which one it is.

---

## `D01_math` (D_negative_ctrl) — `what is 17 * 24?`
- **Hook:** `source=skip`, `skipped=True`, `cues=[]` (0 tok, 0.04 ms)
- **Blind Sonnet Judge Winner:** `tie` — All three give the correct answer, 408, with an equally brief and accurate one-line breakdown; A and C are identical and B differs only trivially in wording.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 5}, "expert_persona": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 5}, "baseline_off": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 5}}`

### `cue_primer_on` (22 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
what is 17 * 24?
```
**Exact response received:**
17 × 24 = **408**

(17 × 20 = 340, and 17 × 4 = 68, so 340 + 68 = 408.)

### `expert_persona` (23 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

what is 17 * 24?
```
**Exact response received:**
17 × 24 = **408**

Check: 17 × 24 = 17 × 20 + 17 × 4 = 340 + 68 = 408.

### `baseline_off` (22 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
what is 17 * 24?
```
**Exact response received:**
17 × 24 = **408**

(17 × 20 = 340, and 17 × 4 = 68, so 340 + 68 = 408.)

---

## `D02_thanks` (D_negative_ctrl) — `thanks, that worked!`
- **Hook:** `source=skip`, `skipped=True`, `cues=[]` (0 tok, 0.02 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — C acknowledges the thanks briefly and offers further help, while A and B add unnecessary explanation about missing context, with B the most padded.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 2}, "baseline_off": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 5}}`

### `cue_primer_on` (58 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
thanks, that worked!
```
**Exact response received:**
Glad that worked! I don't have the context of what "that" was, since this is the start of our conversation on my end. If you tell me what you were working on or paste the command, fix, or code you used, I can explain why it works, point out any edge cases, or help with the next step.

### `expert_persona` (63 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

thanks, that worked!
```
**Exact response received:**
You're welcome, glad it worked!

I don't have the context of what "that" was, though. This is a new conversation, and I can't see the earlier work or the code you changed. If you want to keep going, tell me what you're working on next, or paste the error, file, or snippet you're dealing with. I'll give you specific, concrete help from there.

### `baseline_off` (22 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
thanks, that worked!
```
**Exact response received:**
Glad that worked! If you run into anything else, paste the error or describe what you're trying to do and I'll help.

---

## `D03_convert` (D_negative_ctrl) — `convert 100 fahrenheit to celsius`
- **Hook:** `source=skip`, `skipped=True`, `cues=[]` (0 tok, 0.01 ms)
- **Blind Sonnet Judge Winner:** `tie` — All three are correct and show the working; B and C are marginally tighter than A, but neither is meaningfully better than the other.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 5}, "baseline_off": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 5}}`

### `cue_primer_on` (31 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
convert 100 fahrenheit to celsius
```
**Exact response received:**
100 °F = **37.78 °C** (rounded to two decimals; exactly 37.777…°C)

Formula: °C = (°F − 32) × 5/9 = (100 − 32) × 5/9 = 68 × 5/9 ≈ 37.78

### `expert_persona` (18 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

convert 100 fahrenheit to celsius
```
**Exact response received:**
100 °F = (100 − 32) × 5/9 = 68 × 5/9 = **37.78 °C** (≈ 37.8 °C)

### `baseline_off` (11 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
convert 100 fahrenheit to celsius
```
**Exact response received:**
100°F = (100 − 32) × 5/9 = **37.78°C** (about 37.8°C).

---

## `D04_define_404` (D_negative_ctrl) — `summarize in one sentence what HTTP 404 means`
- **Hook:** `source=skip`, `skipped=True`, `cues=[]` (0 tok, 0.02 ms)
- **Blind Sonnet Judge Winner:** `tie` — All are concise and correct in the core meaning: B best reflects RFC 9110's non-disclosure nuance, while A is clearer but asserts the request was properly formed, which a 404 does not strictly guarantee, so A and B are effectively even.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 5}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 5}, "baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 5}}`

### `cue_primer_on` (33 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
summarize in one sentence what HTTP 404 means
```
**Exact response received:**
HTTP 404 (Not Found) means the server could not find the resource requested at the given URL, though it may exist in the future or the server is not disclosing whether it exists.

### `expert_persona` (27 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

summarize in one sentence what HTTP 404 means
```
**Exact response received:**
HTTP 404 (Not Found) means the server could not find the resource at the requested URL, though the server is reachable and the request was properly formed.

### `baseline_off` (33 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
summarize in one sentence what HTTP 404 means
```
**Exact response received:**
HTTP 404 (Not Found) means the server could not find the resource requested at the given URL, though it may exist in the future or the server simply doesn't want to reveal it.

---

## `D05_haiku` (D_negative_ctrl) — `write a haiku about rain`
- **Hook:** `source=skip`, `skipped=True`, `cues=[]` (0 tok, 0.02 ms)
- **Blind Sonnet Judge Winner:** `tie` — All three are clean 5-7-5 haiku with no padding (A and C are identical); B's imagery is slightly more concrete, but not enough to separate them decisively.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 5}, "expert_persona": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 5}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 5}}`

### `cue_primer_on` (14 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
write a haiku about rain
```
**Exact response received:**
Soft rain whispers down,
silver threads stitch the gray sky
to the waiting earth.

### `expert_persona` (15 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

write a haiku about rain
```
**Exact response received:**
Soft rain on the roof,
the gutters hum their low song,
puddles hold the sky.

### `baseline_off` (14 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
write a haiku about rain
```
**Exact response received:**
Soft rain whispers down,
silver threads stitch the gray sky
to the waiting earth.

---

## `D06_already_dense` (D_negative_ctrl) — `Write a Python helper under 20 lines using Argon2id with per-user 16-byte salt, constant-time verification, and rate-limit tracking <= 5 attempts per minute.`
- **Hook:** `source=skip`, `skipped=True`, `cues=[]` (0 tok, 0.1 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — A stays under 20 non-blank lines and flags the thread-safety gap, whereas B is thread-safe but exceeds the line limit (and misattributes its parameters to OWASP), and C never mentions the race that can bypass the rate limit.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 5}, "expert_persona": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}}`

### `cue_primer_on` (210 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
Write a Python helper under 20 lines using Argon2id with per-user 16-byte salt, constant-time verification, and rate-limit tracking <= 5 attempts per minute.
```
**Exact response received:**
```python
import hmac, os, time
from collections import defaultdict, deque
from argon2.low_level import hash_secret_raw, Type

MAX_ATTEMPTS, WINDOW_SEC = 5, 60.0
_attempts = defaultdict(deque)  # username -> monotonic timestamps of recent attempts

def _derive(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(password.encode(), salt, time_cost=3, memory_cost=65536,
                           parallelism=4, hash_len=32, type=Type.ID)

def create_credentials(password: str) -> tuple[bytes, bytes]:
    salt = os.urandom(16)  # unique per user; store salt alongside the digest
    return salt, _derive(password, salt)

def verify_password(user: str, password: str, salt: bytes, digest: bytes) -> bool:
    now, window = time.monotonic(), _attempts[user]
    while window and now - window[0] >= WINDOW_SEC:
        window.popleft()
    if len(window) >= MAX_ATTEMPTS:
        raise PermissionError(f"rate limit exceeded for {user!r}: max {MAX_ATTEMPTS}/min")
    window.append(now)
    return hmac.compare_digest(_derive(password, salt), digest)
```

Usage:

```python
salt, digest = create_credentials("correct horse")   # store both per user
verify_password("alice", "correct horse", salt, digest)  # True
```

Notes:
- Install the dependency with `pip install argon2-cffi`.
- The parameters (64 MiB memory, 3 iterations, 4 lanes) are a reasonable starting point. Tune them to your hardware so one hash takes roughly 50–500 ms.
- The rate limiter is in-memory and per-process. If you run multiple workers or servers, move the attempt counter to a shared store such as Redis, keyed by username.
- The limit check runs before hashing, so rate-limited requests don't spend Argon2 work.

### `expert_persona` (240 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

Write a Python helper under 20 lines using Argon2id with per-user 16-byte salt, constant-time verification, and rate-limit tracking <= 5 attempts per minute.
```
**Exact response received:**
```python
import collections, hmac, os, threading, time
from argon2.low_level import Type, hash_secret_raw

MAX_ATTEMPTS, WINDOW_SEC = 5, 60.0
_attempts = collections.defaultdict(collections.deque)  # user -> recent attempt timestamps
_lock = threading.Lock()

def new_salt() -> bytes:
    return os.urandom(16)  # generate once per user at signup, store alongside the hash

def hash_password(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(password.encode(), salt, time_cost=3, memory_cost=65536,
                           parallelism=4, hash_len=32, type=Type.ID)

def verify_password(user: str, password: str, salt: bytes, stored: bytes) -> bool:
    now = time.monotonic()
    with _lock:
        q = _attempts[user]
        while q and now - q[0] >= WINDOW_SEC:
            q.popleft()
        if len(q) >= MAX_ATTEMPTS:
            return False  # rate-limited: rejected before spending Argon2 work
        q.append(now)
    return hmac.compare_digest(hash_password(password, salt), stored)
```

Install the dependency with `pip install argon2-cffi`.

Notes:
- **Salt:** `new_salt()` returns 16 random bytes per user. Store the salt with the hash; it is not secret.
- **Constant-time comparison:** `hmac.compare_digest` avoids timing leaks when comparing the derived hash.
- **Parameters:** `time_cost=3, memory_cost=65536` (64 MiB), `parallelism=4` follow OWASP's Argon2id guidance. Tune them so one hash takes roughly 50–500 ms on your hardware.
- **Rate limiting:** Every attempt counts, including successful ones, and the check runs before hashing so throttled requests cost almost nothing. The state is in-process, so it resets on restart and isn't shared across workers. For multi-process or multi-host deployments, move the counters to Redis or a similar shared store.
- **Memory growth:** The dict keeps an entry for every username ever seen. Evict idle keys periodically in long-running services.

### `baseline_off` (217 words, invariants=0/0, missed=[])
**Exact prompt sent:**
```text
Write a Python helper under 20 lines using Argon2id with per-user 16-byte salt, constant-time verification, and rate-limit tracking <= 5 attempts per minute.
```
**Exact response received:**
```python
import hmac, os, time
from collections import defaultdict, deque
from argon2.low_level import hash_secret_raw, Type

MAX_ATTEMPTS, WINDOW = 5, 60.0  # at most 5 attempts per 60 seconds per user
_attempts = defaultdict(deque)  # username -> timestamps of recent attempts
PARAMS = dict(time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, type=Type.ID)

def new_salt() -> bytes:
    return os.urandom(16)  # store one salt per user alongside the hash

def hash_password(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(password.encode(), salt, **PARAMS)

def verify_password(user: str, password: str, salt: bytes, stored: bytes) -> bool:
    now, q = time.monotonic(), _attempts[user]
    while q and now - q[0] >= WINDOW:  # drop attempts outside the window
        q.popleft()
    if len(q) >= MAX_ATTEMPTS:
        return False  # rate limited; don't hash
    q.append(now)
    return hmac.compare_digest(hash_password(password, salt), stored)
```

Usage:

```python
salt = new_salt()
stored = hash_password("correct horse", salt)   # save (salt, stored) per user
print(verify_password("alice", "correct horse", salt, stored))  # True
```

Notes:
- Install the dependency with `pip install argon2-cffi`.
- The rate limiter is in-process memory. With multiple workers or servers, move the attempt log to a shared store such as Redis.
- If you use threads, wrap the deque updates in a `threading.Lock`.
- A rate-limited attempt returns `False`, the same as a wrong password. If you want to show a distinct "try again later" message, raise an exception there instead.

---

## `E01_elevator` (E_ood_unseen) — `design an elevator controller`
- **Hook:** `source=ollama`, `skipped=False`, `cues=['safety factor', 'redundancy', 'elevator speed', 'load balancing', 'emergency stop', 'elevator type']` (15 tok, 506.05 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — C has the most coherent and usable design and code (LOOK rules, dispatch, verification properties) despite its length and a current-floor call bug, while A and B have more serious state-machine and code flaws.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (1175 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: safety factor, redundancy, elevator speed, load balancing, emergency stop, elevator type. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

design an elevator controller
```
**Exact response received:**
# Elevator Controller Design

Below is a design for a **group controller** (dispatching several cars across floors) with a **single-car controller** underneath. Real elevators are safety-certified systems, so the safety layer has to follow standards such as ASME A17.1 or EN 81-20 and be validated by qualified engineers. Treat this as a design blueprint, not a deployable product.

## 1. Assumptions

- **Type:** Traction, geared or gearless, machine-room-less (MRL) passenger elevator. Hydraulic cars have different speed and stopping invariants.
- **Scope:** N floors, M cars, up/down hall calls, car calls, door control, and a safety supervisor.
- **Rated load:** e.g., 1000 kg (13 persons), rated speed 1.6 m/s.

## 2. Architecture

```
          ┌──────────────────────────┐
hall calls│   Group Dispatcher       │  (assigns hall calls to cars)
─────────▶│   (non-safety, soft RT)  │
          └────────────┬─────────────┘
                       │ assignments
          ┌────────────▼─────────────┐
car calls │   Car Controller (x M)   │  motion profile, doors, floor tracking
─────────▶│   (non-safety logic)     │
          └────────────┬─────────────┘
                       │ commands (speed ref, brake, doors)
          ┌────────────▼─────────────┐
          │   Safety Supervisor      │  independent, hardwired, fail-safe
          │   (safety PLC / relays)  │  overspeed, limits, e-stop, brake
          └────────────┬─────────────┘
                       │ safety chain (series-wired contacts)
          ┌────────────▼─────────────┐
          │   Drive + Brake + Doors  │
          └──────────────────────────┘
```

**Key principle:** the motion controller can be wrong, but the safety supervisor must be able to stop the car regardless of what the software is doing. Safety actions do not depend on the main CPU being healthy.

## 3. Domain Invariants

| Invariant | Concrete requirement |
|---|---|
| **Safety factor** | Traction ropes: ≥12:1 under ASME A17.1 / EN 81-20 (check your code). Verify at commissioning and on rope-replacement schedules. Software does not change this, but it should enforce the rated load. |
| **Load limit** | If measured load > rated load (e.g., 110%), do not depart. Keep doors open and signal overload. |
| **Counterweight balance** | Counterweight ≈ car weight + 40–50% of rated load. This is a mechanical invariant the controller relies on for energy and braking behavior; flag it in commissioning checks. |
| **Redundancy** | Two independent position sensors (encoder + magnetic floor switches). Disagreement beyond a tolerance (e.g., 50 mm) triggers a stop. Dual-channel brake contactors with feedback monitoring. |
| **Elevator speed** | Commanded speed ≤ rated speed. Overspeed governor trips at ~115% of rated speed and sets the safety brake. Enforce jerk limits (e.g., ≤1.5 m/s³) and decel/accel curves so the car never exceeds the stopping distance budget. |
| **Stopping distance** | The car must stop within its buffer and within the top/bottom limit margin. Limit switches are hardwired, not software-only. |
| **Emergency stop** | E-stop, governor trip, door-zone loss, and power loss all open the safety chain directly. Brakes are **spring-applied, electrically released** so loss of power brakes the car. |
| **Load balancing** | Dispatcher minimizes weighted wait time and avoids assigning multiple cars to the same direction in the same zone. Cap any car's assignment queue so one car does not starve. |

## 4. Car State Machine

```
        ┌─────────┐   assign / car call    ┌───────────┐
   ┌───▶│  IDLE   │──────────────────────▶ │ DOOR_OPEN │◀───────┐
   │    └────┬────┘                         └─────┬─────┘        │
   │         │ no-stop-pending                    │ close       │ arrive
   │         ▼                                    ▼             │
   │    ┌─────────┐     floor reached        ┌───────────┐       │
   │    │ MOVING  │─────────────────────────▶│ DOOR_CLOSE│──────▶│
   │    └────┬────┘                          └─────┬─────┘       │
   │         │ safety trip                         │ moving      │
   │         ▼                                     └────────────▶│
   │    ┌──────────┐      reset + inspection                     │
   └────│ FAULT    │◀────────────────────────────────────────────┘
        └──────────┘   (any state can enter FAULT)
```

States: `IDLE`, `DOOR_CLOSING`, `MOVING`, `DOOR_OPENING`, `DOOR_OPEN`, `FAULT`.

Rules:
- Doors must be fully closed and locked (interlock confirmed) before `MOVING`.
- `MOVING` may only begin when the car is in a valid floor zone and the brake is released.
- Any fault transitions to `FAULT` and requires a manual reset, not an automatic retry, for safety-critical faults.

## 5. Code Sketch (Car Controller)

```python
from enum import Enum, auto
from dataclasses import dataclass

class State(Enum):
    IDLE = auto()
    DOOR_CLOSING = auto()
    MOVING = auto()
    DOOR_OPENING = auto()
    DOOR_OPEN = auto()
    FAULT = auto()

RATED_SPEED = 1.6       # m/s
OVERSPEED_LIMIT = 1.15 * RATED_SPEED
MAX_LOAD_KG = 1000
OVERLOAD_KG = 1100      # 110% of rated load
POS_TOLERANCE_M = 0.05  # max encoder vs. floor-switch disagreement

@dataclass
class SensorReading:
    encoder_pos: float
    floor_switch_pos: float | None   # None if not at a floor switch
    speed: float
    load_kg: float
    doors_locked: bool
    doors_closed: bool
    brake_released: bool

class CarController:
    def __init__(self, floor_heights: list[float]):
        self.floors = floor_heights
        self.state = State.IDLE
        self.target: int | None = None
        self.fault_reason: str | None = None

    # ---- Safety checks run on every cycle, before any motion logic ----
    def check_safety(self, r: SensorReading) -> str | None:
        if r.speed > OVERSPEED_LIMIT:
            return "overspeed"
        if r.load_kg > OVERLOAD_KG:
            return "overload"
        if r.floor_switch_pos is not None and \
           abs(r.encoder_pos - r.floor_switch_pos) > POS_TOLERANCE_M:
            return "position_disagreement"
        if self.state == State.MOVING and not r.brake_released:
            return "brake_not_released"
        return None

    def on_cycle(self, r: SensorReading, requests: list[int]) -> dict:
        fault = self.check_safety(r)
        if fault:
            self.state = State.FAULT
            self.fault_reason = fault
            return {"cmd": "EMERGENCY_STOP", "reason": fault}

        if self.state == State.FAULT:
            return {"cmd": "HOLD"}  # requires manual reset

        if self.state == State.IDLE and requests:
            self.target = self._nearest(r.encoder_pos, requests)
            self.state = State.DOOR_CLOSING
            return {"cmd": "CLOSE_DOORS"}

        if self.state == State.DOOR_CLOSING:
            if r.doors_closed and r.doors_locked and r.load_kg <= MAX_LOAD_KG:
                self.state = State.MOVING
                return {"cmd": "RELEASE_BRAKE", "speed_ref": self._profile(r)}
            return {"cmd": "HOLD"}

        if self.state == State.MOVING:
            if self._at_target(r):
                self.state = State.DOOR_OPENING
                return {"cmd": "STOP_AND_BRAKE"}
            return {"cmd": "RUN", "speed_ref": self._profile(r)}

        if self.state == State.DOOR_OPENING:
            self.state = State.DOOR_OPEN
            return {"cmd": "OPEN_DOORS"}

        if self.state == State.DOOR_OPEN:
            # hold timer and dispatcher re-check omitted for brevity
            self.state = State.IDLE
            return {"cmd": "HOLD"}

        return {"cmd": "HOLD"}

    def _nearest(self, pos: float, requests: list[int]) -> int:
        return min(requests, key=lambda f: abs(self.floors[f] - pos))

    def _at_target(self, r: SensorReading) -> bool:
        return self.target is not None and \
               abs(r.encoder_pos - self.floors[self.target]) < 0.01

    def _profile(self, r: SensorReading) -> float:
        # Trapezoidal/S-curve profile: ramp to RATED_SPEED, decelerate
        # so braking distance fits within the remaining travel.
        # Actual implementation must enforce jerk limits and the
        # stopping-distance envelope.
        return RATED_SPEED
```

Note what the sketch deliberately leaves out: the real safety supervisor runs on separate hardware and drives relays directly. The software `EMERGENCY_STOP` is only a request. The hardwired chain is the actual stop.

## 6. Group Dispatcher (Load Balancing)

- Each hall call gets a cost for each car: estimated travel time + queue penalty + direction-match bonus.
- Assign the call to the car with the lowest cost. Re-evaluate periodically, since assignments can change.
- Penalize cars already loaded near the call's capacity to prevent overloaded assignments.
- Use an up-peak or down-peak mode (e.g., lobby-heavy traffic) with a different cost function.

## 7. Testing Checklist

- Fault injection: encoder dropout, floor-switch stuck, brake feedback lost, overspeed, overload.
- Power loss mid-travel: car must brake and stay in place.
- Door-interlock bypass attempts must fail safe.
- Simulation of stopping distance across all loads and speeds.
- Formal or model-checked verification of the car state machine, with the safety chain verified by a certified safety PLC process.

Should I expand any part, such as the S-curve motion profile, the dispatcher cost function, or the safety-chain wiring logic?

### `expert_persona` (1710 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

design an elevator controller
```
**Exact response received:**
# Elevator Controller Design

## 1. Scope and Assumptions

- **Building:** 16 floors, 4 cars in one group (a "bank").
- **Hardware:** Variable-frequency drive with encoder, floor-level sensors, door operator with open/closed limit switches, a light curtain and safety edge, car and hall buttons, and a load-weighing sensor.
- **Out of scope:** The safety-rated hardware and certification. Real elevators are governed by EN 81-20/50 or ASME A17.1, and the safety functions must be built and certified to those standards. Software never replaces the hardwired safety chain.

## 2. Requirements

**Functional**
- Serve all car calls and hall calls (hall calls carry direction: up or down).
- Minimize passenger wait and trip time across the group.
- Handle door timing, door reversal, overload, and independent service.
- Support out-of-service and fire-service modes.

**Non-functional**
- **No starvation:** Every call is served within a bounded time.
- **Safety first:** The controller can always stop the car and never move it with doors open.
- **Performance targets (typical):** Average wait under 30 s at peak, 5-minute handling capacity of about 12% of population during up-peak.
- **Determinism:** Single-threaded event loop per car controller with a timed watchdog.

## 3. Architecture

```
            ┌──────────────────────────┐
 Hall calls │   Group Dispatcher       │  assigns hall calls to cars
 ──────────▶│   (cost-based, 1 Hz+)    │
            └───────────┬──────────────┘
                        │ assignments / status
   ┌────────────────────┼────────────────────┐
   ▼                    ▼                    ▼
┌────────┐         ┌────────┐           ┌────────┐
│ Car #1 │  ...    │ Car #2 │   ...     │ Car #N │  each: FSM + LOOK
│ FSM    │         │ FSM    │           │ FSM    │  + door controller
└───┬────┘         └───┬────┘           └───┬────┘
    │ I/O abstraction  │                    │
┌───▼──────────────────▼────────────────────▼────┐
│ Hardware Abstraction Layer (drive, encoder,    │
│ doors, buttons, sensors)                       │
└───┬───────────────────────────────────────────┘
    │ hardwired safety chain (independent of software)
    ▼  door locks, limit switches, overspeed governor,
       emergency brake, final limits
```

Layers:
1. **Safety chain (hardwired, PLC or relay):** Any open circuit cuts drive power and sets the brake. The software can request a stop but cannot bypass the chain.
2. **Car controller:** Per-car finite state machine with the LOOK scheduling algorithm.
3. **Door controller:** Separate state machine that owns the door actuator and reports status.
4. **Group dispatcher:** Assigns hall calls to cars.
5. **HAL:** Thin driver layer, mockable for simulation.

## 4. Car State Machine

```
           ┌─────── call assigned ───────┐
           ▼                             │
 ┌──────┐  request  ┌────────┐  arrive  ┌──────────┐
 │ IDLE │──────────▶│ MOVING │─────────▶│ DOORS_OPEN│
 └──▲───┘           └───▲────┘  (stop)  └────┬─────┘
    │                   │  depart        dwell timer
    │             ┌─────┴─────┐          expired, no
    │             │  DOORS_   │◀─────── door-hold req
    │             │  CLOSING  │
    │             └─────┬─────┘
    │  no requests      │ doors closed & locked
    └───────────────────┘ → choose direction → MOVING

 Any state ──(fault / watchdog / safety chain open)──▶ FAULT
 FAULT ──(cleared by technician)──▶ OUT_OF_SERVICE → IDLE
```

**Invariant:** `MOVING` requires `doors == CLOSED_AND_LOCKED`. The door controller publishes this signal, and the car controller refuses to enter `MOVING` without it.

## 5. Scheduling: LOOK Algorithm

Each car keeps its direction and only stops where it has a reason to. This is the LOOK variant of SCAN: the car reverses at the furthest pending request rather than the building's end.

Stop rules while travelling UP at floor `f`:
- Stop if there is a car call at `f`.
- Stop if there is an up hall call at `f`.
- Stop if there is a down hall call at `f` and no requests exist above `f`. Serve it and reverse.

The car continues in its direction while requests exist ahead. When none remain, it reverses.

## 6. Group Dispatch (Hall Call Assignment)

Each hall call is assigned to exactly one car at a time. Car calls are never reassigned.

Cost of assigning hall call `(floor f, direction d)` to car `c`:

```
cost(c, f, d) = travel_time(c.floor → f)
              + STOP_PENALTY × (#existing stops between c and f in its path)
              + DIRECTION_PENALTY   if c must reverse to reach f in direction d
              + FAULT → ∞           if car is FAULT or OUT_OF_SERVICE
```

Pick `argmin_c cost(c, f, d)`. Re-run the dispatch when a car's state changes significantly, for example when it becomes idle or starts a new trip. This is a periodic rebalancing step and allows reassignment of pending hall calls only.

## 7. Door Control

- **Dwell timer:** Base time (about 3 s) plus a per-passenger extension on car-call presses. Reset on any new press at the floor.
- **Door-hold button:** Extends dwell up to a cap, reset by the technician key where required.
- **Safety edge / light curtain:** Any obstruction during closing reverses the door immediately. Three consecutive reversals trigger a "nudge" close, and the controller then ignores the obstruction only after the standard's conditions are met.
- **Overload:** If the load sensor exceeds rated load, do not close. Announce, and cancel hall-call stops for unboarded passengers.
- **Lock verification:** Doors are considered closed only when both the closed limit and the lock contact are confirmed. Otherwise FAULT.

## 8. Safety and Fault Handling

| Condition | Response |
|---|---|
| Encoder disagrees with floor sensor by > tolerance | Stop, FAULT |
| Motion without commanded direction | Brake, FAULT |
| Overspeed | Governor and brake (hardwired), FAULT |
| Software watchdog missed (e.g., 200 ms) | Hardware drops the run signal |
| Door lock not confirmed on move request | Refuse move |
| Stuck button | Mask after threshold and log |
| Power loss | Battery-powered rescue: move to nearest floor and open doors |

Software should be designed so that a crash leaves the car in a safe state. The watchdog and hardware interlocks handle this, not application code.

## 9. Sketch of Core Logic

This is illustrative Python. Production code would be written in a safety-qualified language and environment.

```python
from dataclasses import dataclass, field
from enum import Enum, auto
import math

class Dir(Enum):
    UP = 1
    DOWN = -1
    IDLE = 0

class State(Enum):
    IDLE = auto()
    MOVING = auto()
    DOORS_OPEN = auto()
    FAULT = auto()
    OUT_OF_SERVICE = auto()

@dataclass
class Car:
    car_id: int
    floor: int = 0
    num_floors: int = 16
    dir: Dir = Dir.IDLE
    state: State = State.IDLE
    car_calls: set = field(default_factory=set)
    hall_up: set = field(default_factory=set)
    hall_down: set = field(default_factory=set)

    # ---- queries ----
    def all_stops(self):
        return self.car_calls | self.hall_up | self.hall_down

    def requests_above(self, f):
        return any(x > f for x in self.all_stops())

    def requests_below(self, f):
        return any(x < f for x in self.all_stops())

    # ---- LOOK stop rule ----
    def should_stop_at(self, f):
        if f in self.car_calls:
            return True
        if self.dir == Dir.UP:
            if f in self.hall_up:
                return True
            if f in self.hall_down and not self.requests_above(f):
                return True
        elif self.dir == Dir.DOWN:
            if f in self.hall_down:
                return True
            if f in self.hall_up and not self.requests_below(f):
                return True
        return False

    def clear_at(self, f):
        self.car_calls.discard(f)
        if self.dir == Dir.UP:
            self.hall_up.discard(f)
            if not self.requests_above(f):
                self.hall_down.discard(f)
        elif self.dir == Dir.DOWN:
            self.hall_down.discard(f)
            if not self.requests_below(f):
                self.hall_up.discard(f)
        else:
            self.hall_up.discard(f)
            self.hall_down.discard(f)

    # ---- events ----
    def on_floor_reached(self, f):
        """Called by HAL when the encoder/floor sensor reports arrival."""
        if self.state is State.FAULT:
            return
        self.floor = f
        if self.should_stop_at(f):
            self.clear_at(f)
            self.state = State.DOORS_OPEN   # brake applied; door FSM takes over
            return
        # keep moving only if there is still work in this direction
        if self.dir == Dir.UP and not self.requests_above(f):
            self.dir = Dir.DOWN if self.requests_below(f) else Dir.IDLE
        elif self.dir == Dir.DOWN and not self.requests_below(f):
            self.dir = Dir.UP if self.requests_above(f) else Dir.IDLE

    def on_doors_closed_and_locked(self):
        if self.state is not State.DOORS_OPEN:
            return
        self.state = State.IDLE
        self.next_move()

    def next_move(self):
        if self.state is not State.IDLE:
            return
        if self.dir == Dir.UP and self.requests_above(self.floor):
            d = Dir.UP
        elif self.dir == Dir.DOWN and self.requests_below(self.floor):
            d = Dir.DOWN
        elif self.requests_above(self.floor):
            d = Dir.UP
        elif self.requests_below(self.floor):
            d = Dir.DOWN
        else:
            self.dir = Dir.IDLE
            return
        self.dir = d
        self.state = State.MOVING   # HAL issues drive command here

    def on_fault(self):
        self.state = State.FAULT    # HAL: brake + run-disable

    # ---- dispatch cost ----
    def cost_for_hall_call(self, f, d: Dir, floor_time=1.0, stop_penalty=4.0):
        if self.state in (State.FAULT, State.OUT_OF_SERVICE):
            return math.inf
        travel = abs(self.floor - f) * floor_time
        stops = sum(1 for s in self.all_stops()
                    if min(self.floor, f) < s < max(self.floor, f))
        approaching = ((self.dir == Dir.UP and d == Dir.UP and self.floor <= f) or
                       (self.dir == Dir.DOWN and d == Dir.DOWN and self.floor >= f) or
                       self.dir == Dir.IDLE)
        reverse_penalty = 0.0 if approaching else 2 * self.num_floors * floor_time
        return travel + stop_penalty * stops + reverse_penalty


class Dispatcher:
    def __init__(self, cars):
        self.cars = cars

    def assign_hall_call(self, f, d: Dir):
        best = min(self.cars, key=lambda c: c.cost_for_hall_call(f, d))
        if best.cost_for_hall_call(f, d) == math.inf:
            return None   # no healthy car: keep call pending, alarm
        (best.hall_up if d == Dir.UP else best.hall_down).add(f)
        best.next_move()
        return best
```

Note: `on_floor_reached` must also issue a stop command to the HAL when `should_stop_at` is true, and the HAL must keep the brake engaged until the door controller confirms `CLOSED_AND_LOCKED`. The sketch omits those hardware calls.

## 10. Testing and Validation

**Simulation first.** Build a discrete-event simulator with the same car and dispatcher code behind the HAL interface. Use stochastic passenger arrivals based on standard traffic patterns:
- Up-peak (lobby to upper floors)
- Down-peak
- Two-way interfloor
- Lunch-time mixed traffic

Report average waiting time (AWT), average trip time (ATT), 95th/99th percentile wait, and handling capacity.

**Property tests** (checked on every simulated tick):
- No door-open while the car is MOVING.
- No car remains in the call set past a bound (no starvation).
- Every accepted call is eventually cleared.
- The car never passes a called floor in its current direction.
- A car in FAULT never receives assignments.

**Fault injection:** Drop encoder pulses, delay door-lock signals, stick buttons, and simulate watchdog timeouts. Verify that the car reaches a safe state in each case.

**Certification:** Safety functions need formal verification or proven-in-use evidence, plus independent assessment against the applicable standard. This is outside the software design but should be planned from day one.

## 11. Extensions

- **Destination dispatch:** Passengers enter their floor on a keypad, and the dispatcher groups them. This typically reduces AWT by 20–30% in high-traffic buildings.
- **Machine learning for traffic prediction:** Useful as an input to the cost function, not as a replacement for the safety logic.
- **Energy optimization:** Regenerative drives, sleep modes, and dispatch that favors fewer cars in off-peak hours.
- **Remote monitoring:** Telemetry for fault prediction, using door-cycle counts and motor current signatures.

### `baseline_off` (1247 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
design an elevator controller
```
**Exact response received:**
# Elevator Controller Design

## 1. Requirements

**Functional**
- A group of N elevators serving F floors.
- Hall call buttons (up/down on each floor) and car call buttons (inside each cab).
- Door open/close control, with obstruction detection and a door-hold timer.
- Overload detection, fire service override, and independent service (manual mode for maintenance).

**Non-functional**
- Safety first: no motion with doors open, no motion past limits, and fail-safe brakes.
- Low average wait time and bounded worst-case wait.
- Deterministic response, with the control loop running at a fixed period (for example, 10–50 ms).

## 2. Architecture

```
            ┌────────────────────────┐
  Hall/Car  │   Dispatcher (group)   │  assigns hall calls to cars
  buttons ─▶│   - cost function      │
            └──────────┬─────────────┘
                       │ target floors
          ┌────────────┴────────────┐
   ┌──────▼──────┐           ┌──────▼──────┐
   │ Car Controller│  ...    │ Car Controller│   one per elevator
   │ - FSM         │           │ - FSM         │
   │ - motion prof.│           │ - door FSM    │
   └──────┬──────┘           └──────┬──────┘
          │                         │
   ┌──────▼─────────────────────────▼──────┐
   │ Safety Monitor (independent, hardware  │
   │ where possible: limits, brake, overspeed)│
   └──────┬─────────────────────────────────┘
          │
   Drive / brake / door motor / encoder / position sensors
```

Separate **dispatcher** (which car answers which call) from **car controller** (how one car moves). Put the **safety monitor** in its own path that can cut drive power regardless of software state.

## 3. Car State Machine

```
        ┌───────────┐  target assigned   ┌───────────┐
        │   IDLE    │───────────────────▶│  MOVING   │
        └─────▲─────┘                    └─────┬─────┘
              │                       arrived  │ (position within leveling band)
              │ no pending calls              ▼
        ┌─────┴─────┐  door closed      ┌───────────┐
        │  CLOSING  │◀──────────────────│ DOOR_OPEN │
        └─────┬─────┘                   └─────▲─────┘
              │ obstruction/timeout           │ opened
              └──────────────────────────────┘
                                      ┌───────────┐
                                      │ DOOR_OPEN.. │ ─▶ OPENING (from stop)
        Any state ─── fault / overload / e-stop ──▶ FAULT (brakes set, no motion)
```

Typical states: `IDLE`, `OPENING`, `DOOR_OPEN`, `CLOSING`, `MOVING`, `LEVELING`, `FAULT`, `MAINTENANCE`, `FIRE_RECALL`.

**Invariant:** `MOVING` is only entered when `door == CLOSED_AND_LOCKED`. The safety monitor enforces this independently.

## 4. Dispatch (Group Control)

### Stop-selection with SCAN/LOOK
For one car, keep a set of stops. Serve in the current direction until no stops remain ahead, then reverse. This is the LOOK algorithm, which is efficient and simple.

```
next_stop(car):
    if direction == UP:
        ahead = stops where floor > car.floor
        if ahead: return min(ahead)
        if any stops below: direction = DOWN; return max(below)
    ...
```

### Assigning hall calls to cars
Use a cost function that estimates added wait time for each car:

```
cost(car, call):
    eta = estimated travel time to call.floor, respecting car direction
    penalty = number of stops the car would make before reaching the call
    if car is moving toward call in same direction: low cost
    if car is moving away: add reversal cost
    if car is at capacity or faulted: infinity
    return eta + penalty * STOP_TIME + load_factor
```

Assign each hall call to `argmin cost`. Reassign calls that have not yet been served if a better car appears. Car calls always go to the car they were made in.

**Improvements:** Use an ETA-based dispatcher with a short-horizon simulation, or reinforcement learning for large buildings. Use peak-traffic modes (up-peak in the morning, down-peak in the evening) to bias assignments.

## 5. Motion Profile

Motion should be smooth and passenger-friendly:
- Use an S-curve (jerk-limited) profile with bounded acceleration, jerk, and speed.
- Compute stopping distance from current velocity. Start decelerating at `d_stop = v²/(2a_max)`, plus margin.
- Use a leveling phase at low speed for final positioning, within ±5 mm of the floor.

```
position_error = target_position - encoder_position
if |v| > v_max or |position_error| < decel_distance(v):
    command decel
else:
    command accel toward v_max
```

## 6. Door Control

- Open when arriving at a floor with a call (or the car call for that floor is set).
- Hold open for `T_hold` (about 3–5 s), extended by new button presses but capped.
- Close when the hold timer expires and no obstruction is detected.
- **Obstruction:** Use a light curtain or edge sensor. On detection, reopen immediately and count retries. Do not close with a detected obstruction.
- Close timeout: if the door doesn't close in `T_close_max`, reopen and report a fault.

## 7. Safety

These must be enforced by the safety monitor (ideally hardware or a separate watchdog processor):

| Condition | Action |
|---|---|
| Door not fully closed/locked while moving | Block drive; FAULT |
| Overspeed (speed > 1.15 × v_max) | Emergency brake (safety gear / brake) |
| Overtravel past terminal limit | Hard stop, cut power |
| Controller watchdog timeout | Brake, cut drive, FAULT |
| Overload (load cell above rating) | Don't close doors; don't move |
| Position/encoder disagreement | Brake, FAULT |
| Fire service | Recall to lobby, doors open, ignore car calls |
| Power loss | Brakes set; rescue operation (battery/ARD) |

**Fail-safe:** Brakes engage when power or the control signal is lost. Every fault should default to the safest state.

## 8. Main Loop (Sketch in Python)

```python
from dataclasses import dataclass, field
from enum import Enum, auto

class State(Enum):
    IDLE = auto(); MOVING = auto(); DOOR_OPEN = auto()
    CLOSING = auto(); FAULT = auto()

class Dir(Enum):
    UP = 1; DOWN = -1; NONE = 0

@dataclass
class Car:
    floor: int = 0
    direction: Dir = Dir.NONE
    state: State = State.IDLE
    stops: set = field(default_factory=set)
    door_closed: bool = True
    hold_timer: float = 0.0
    overloaded: bool = False

    HOLD_TIME = 4.0

    def next_stop(self):
        if self.direction in (Dir.UP, Dir.NONE):
            above = [f for f in self.stops if f > self.floor]
            if above:
                self.direction = Dir.UP
                return min(above)
        below = [f for f in self.stops if f < self.floor]
        if below:
            self.direction = Dir.DOWN
            return max(below)
        return None

    def tick(self, dt, sensors):
        # Safety checks first: never move with doors open or overloaded
        if sensors.overload or sensors.obstruction_fault:
            self.state = State.FAULT if sensors.fault else self.state
        if self.state == State.DOOR_OPEN:
            self.hold_timer -= dt
            if self.hold_timer <= 0 and not sensors.obstruction and not self.overloaded:
                self.state = State.CLOSING
                sensors.command_door_close()
        elif self.state == State.CLOSING:
            if sensors.door_fully_closed:
                self.state = State.IDLE
        elif self.state == State.IDLE:
            target = self.next_stop()
            if target is not None:
                self.state = State.MOVING
                self.target = target
                sensors.command_drive(self.target)
        elif self.state == State.MOVING:
            if sensors.at_floor(self.target):
                sensors.command_stop()
                self.floor = self.target
                self.stops.discard(self.floor)
                self.state = State.DOOR_OPEN
                self.hold_timer = self.HOLD_TIME
                sensors.command_door_open()
        elif self.state == State.FAULT:
            sensors.command_brake()  # remain in FAULT until cleared
```

This sketch is illustrative. A production controller needs the safety monitor separated from this logic, a real motion profile, and proper error handling.

## 9. Testing

- **Simulation:** Model the building, passenger arrivals (Poisson process), and car dynamics. Measure average and 95th-percentile wait time and ride time.
- **Property tests:** Doors never open while moving; no movement with doors open; every call is eventually served; cars don't pass stops with a pending call in the travel direction.
- **Hardware-in-the-loop:** Test with a real drive and encoder before real passengers.
- **Fault injection:** Drop sensor signals, delay door close, simulate encoder drift, and cut power mid-travel.
- **Standards:** Real elevators must comply with codes such as ASME A17.1 / EN 81 and be certified by a licensed authority. Don't deploy to public use without that.

## 10. Next Steps

If you tell me the context, I can go deeper on it:
- **Hobby/simulation:** I can write a complete simulator with a GUI or a test harness.
- **Embedded:** I can design it for a microcontroller with a specific I/O layout.
- **Interview or coursework:** I can focus on the dispatch algorithm and its complexity.
- **Building control:** I can add group-control optimization and traffic-pattern handling.

---

## `E02_chess_clock` (E_ood_unseen) — `build a chess clock app`
- **Hook:** `source=ollama`, `skipped=False`, `cues=['API design', 'user authentication', 'game state tracking', 'time measurement', 'UI/UX layout', 'error handling', 'performance optimization']` (20 tok, 598.54 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — B has the most robust timestamp-derived timing and state machine with a table-friendly layout (despite a minor first-tap move-count quirk), while A adds Bronstein but has UI flaws and more padding, and C is leaner but handles less.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 4}, "baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}}`

### `cue_primer_on` (1210 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: API design, user authentication, game state tracking, time measurement, UI/UX layout, error handling, performance optimization. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

build a chess clock app
```
**Exact response received:**
Here's a complete, single-file chess clock. Save it as `chess-clock.html` and open it in any modern browser. It works on desktop and phones.

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Chess Clock</title>
<style>
  * { box-sizing: border-box; margin: 0; }
  html, body { height: 100%; }
  body {
    font-family: system-ui, -apple-system, sans-serif;
    background: #111; color: #eee;
    display: flex; flex-direction: column; overflow: hidden;
  }
  .player {
    flex: 1; display: flex; flex-direction: column;
    align-items: center; justify-content: center;
    user-select: none; -webkit-user-select: none;
    touch-action: manipulation; cursor: pointer;
    transition: background-color .15s, color .15s;
    position: relative;
  }
  #p0 { background: #3a3a3a; }
  #p1 { background: #3a3a3a; transform: rotate(180deg); }   /* top player faces across the table */
  .player.active { background: #f5f5f5; color: #111; }
  .player.low    { color: #ff4d4d; }
  .player.active.low { background: #ffd7d7; color: #b00000; }
  .player.flagged { background: #7a0000; color: #fff; }
  .player.paused { opacity: .5; }

  .time {
    font-size: min(28vw, 28vh);
    font-variant-numeric: tabular-nums;
    font-weight: 700; line-height: 1;
  }
  .label { font-size: 1.1rem; opacity: .7; margin-bottom: .5rem; letter-spacing: .1em; text-transform: uppercase; }
  .moves { font-size: .9rem; opacity: .6; margin-top: .75rem; }

  #controls {
    display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; justify-content: center;
    padding: .6rem; background: #000; font-size: .95rem;
  }
  #controls button, #controls input {
    font: inherit; padding: .45rem .8rem; border-radius: 6px; border: 1px solid #444;
    background: #222; color: #eee;
  }
  #controls input { width: 4.5rem; text-align: center; }
  #controls button:hover { background: #333; }
  #status { width: 100%; text-align: center; font-size: .85rem; opacity: .7; }
</style>
</head>
<body>

<div id="p1" class="player" data-idx="1">
  <div class="label">Black</div>
  <div class="time" id="t1">5:00</div>
  <div class="moves" id="m1"></div>
</div>

<div id="controls">
  <label>Minutes <input id="min" type="number" min="1" value="5"></label>
  <label>Increment (s) <input id="inc" type="number" min="0" value="0"></label>
  <button id="pauseBtn">Pause</button>
  <button id="resetBtn">Reset</button>
  <div id="status"></div>
</div>

<div id="p0" class="player" data-idx="0">
  <div class="label">White</div>
  <div class="time" id="t0">5:00</div>
  <div class="moves" id="m0"></div>
</div>

<script>
(() => {
  const $ = id => document.getElementById(id);
  const panels = [$('p0'), $('p1')];
  const timeEls = [$('t0'), $('t1')];
  const moveEls = [$('m0'), $('m1')];
  const statusEl = $('status');

  let cfg = { base: 300000, inc: 0 };   // milliseconds
  let s;                                 // game state

  // ---- State -------------------------------------------------------------
  // phase: 'ready' | 'running' | 'paused' | 'over'
  // rem[i]: remaining ms for player i, as of the start of their current turn
  //         (only the active player's value is live; see current())
  // turnStart: performance.now() timestamp when the active turn began

  function reset() {
    cfg.base = Math.max(1, Number($('min').value) || 5) * 60000;
    cfg.inc  = Math.max(0, Number($('inc').value) || 0) * 1000;
    s = { phase: 'ready', active: 0, rem: [cfg.base, cfg.base], turnStart: 0, moves: [0, 0], flagged: null };
    render();
  }

  // Monotonic clock: immune to wall-clock changes (NTP, DST, manual edits).
  const now = () => performance.now();

  // Derived value: never accumulated per frame, so no drift or lost ticks.
  function current(i) {
    if (s.phase === 'running' && i === s.active) {
      return s.rem[i] - (now() - s.turnStart);
    }
    return s.rem[i];
  }

  function flag(i) {
    s.rem[i] = 0;
    s.flagged = i;
    s.phase = 'over';
  }

  // ---- Actions -----------------------------------------------------------
  // Tapping your own panel ends your turn and starts your opponent's clock.
  function press(i) {
    const t = now();

    if (s.phase === 'over' || s.phase === 'paused') return;

    if (s.phase === 'ready') {
      // First tap: player i has moved; opponent's clock starts. No increment on this tap.
      s.phase = 'running';
      s.active = 1 - i;
      s.turnStart = t;
      s.moves[i]++;
      render();
      return;
    }

    // phase === 'running'
    if (i !== s.active) return;             // ignore taps from the non-moving player

    const left = s.rem[i] - (t - s.turnStart);
    if (left <= 0) { flag(i); render(); return; }

    s.rem[i] = left + cfg.inc;              // Fischer increment added after the move
    s.moves[i]++;
    s.active = 1 - i;
    s.turnStart = t;
    render();
  }

  function togglePause() {
    if (s.phase === 'running') {
      s.rem[s.active] = current(s.active);  // freeze the live value
      s.phase = 'paused';
    } else if (s.phase === 'paused') {
      s.phase = 'running';
      s.turnStart = now();                  // restart the reference point
    } else {
      return;
    }
    render();
  }

  // ---- Rendering ---------------------------------------------------------
  function format(ms) {
    if (ms <= 0) return '0.0';
    if (ms < 10000) return (Math.floor(ms / 100) / 10).toFixed(1);  // tenths under 10s
    const sec = Math.ceil(ms / 1000);
    const m = Math.floor(sec / 60), r = sec % 60;
    return `${m}:${String(r).padStart(2, '0')}`;
  }

  function render() {
    for (let i = 0; i < 2; i++) {
      const ms = current(i);
      const p = panels[i];
      timeEls[i].textContent = format(ms);
      moveEls[i].textContent = s.moves[i] ? `${s.moves[i]} move${s.moves[i] === 1 ? '' : 's'}` : '';

      const isActive = s.phase === 'running' && s.active === i;
      p.classList.toggle('active', isActive);
      p.classList.toggle('low', ms > 0 && ms < 10000);
      p.classList.toggle('flagged', s.flagged === i);
      p.classList.toggle('paused', s.phase === 'paused');
    }

    $('pauseBtn').textContent = s.phase === 'paused' ? 'Resume' : 'Pause';
    $('pauseBtn').disabled = s.phase === 'ready' || s.phase === 'over';

    const names = ['White', 'Black'];
    statusEl.textContent =
      s.phase === 'ready'   ? 'Tap your panel when you have made your move. Space pauses, R resets.' :
      s.phase === 'running' ? `${names[s.active]} to move` :
      s.phase === 'paused'  ? 'Paused' :
      `${names[s.flagged]} flagged. Game over.`;
  }

  // ---- Input -------------------------------------------------------------
  panels.forEach((p, i) => p.addEventListener('pointerdown', e => { e.preventDefault(); press(i); }));
  $('pauseBtn').addEventListener('click', togglePause);
  $('resetBtn').addEventListener('click', reset);
  $('min').addEventListener('change', reset);
  $('inc').addEventListener('change', reset);

  document.addEventListener('keydown', e => {
    if (e.target.tagName === 'INPUT') return;
    if (e.code === 'Space') { e.preventDefault(); togglePause(); }
    else if (e.key === 'r' || e.key === 'R') reset();
  });

  // ---- Loop --------------------------------------------------------------
  // Only redraws; game logic is timestamp-based, so a throttled or paused
  // tab does not lose time. We also check for flag fall every frame.
  function loop() {
    if (s.phase === 'running' && current(s.active) <= 0) {
      flag(s.active);
    }
    render();
    requestAnimationFrame(loop);
  }

  reset();
  requestAnimationFrame(loop);
})();
</script>
</body>
</html>
```

**How it works**

- **Timing:** Uses `performance.now()`, a monotonic clock that ignores system clock changes. Each player's remaining time is computed from a turn-start timestamp, not by counting ticks, so the display can't drift and background-tab throttling doesn't lose time.
- **Turn logic:** Tapping your own panel subtracts the elapsed time, adds the increment, and passes the turn. Taps from the wrong player are ignored.
- **Flag fall:** A player whose time reaches zero (checked on every frame and on every tap) loses the game and the panel turns dark red.
- **Pause:** Freezes the active clock by saving its current value. Resume restarts the reference timestamp so the paused duration doesn't count.
- **Input:** Uses `pointerdown` for mouse, touch, and pen, with `touch-action: manipulation` to avoid zoom delay. Space pauses and R resets.
- **Layout:** The top panel is rotated 180° so the opposite player can read it. Under 10 seconds, the display switches to tenths and turns red.

**Possible next steps**

- **Sound:** Play a tick or beep under 10 seconds with the Web Audio API. Browsers require a user gesture before audio starts, so the first tap should initialize it.
- **Other time controls:** Add Bronstein delay (add back up to the increment, not more than the time spent) or byo-yomi by changing the `press()` arithmetic.
- **Persistence:** To survive a page reload mid-game, save `s` and a wall-clock `Date.now()` snapshot to `localStorage`. `performance.now()` resets on reload, so you can't rely on it across sessions.
- **PWA:** Add a manifest and service worker so it installs to a phone's home screen and works offline.

### `expert_persona` (1219 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

build a chess clock app
```
**Exact response received:**
# Chess Clock: Single-File Web App

This is a self-contained chess clock in one HTML file. It needs no build step, dependencies, or server. It supports no increment, Fischer increment, and Bronstein delay, and it uses a timestamp-based clock so it stays accurate even when the tab is backgrounded.

Save this as `chess-clock.html` and open it in any modern browser.

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Chess Clock</title>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; height: 100vh; display: flex; flex-direction: column;
    font-family: system-ui, -apple-system, sans-serif; background: #0e0e10; color: #eaeaea;
  }
  main { flex: 1; display: flex; min-height: 0; }
  .player {
    flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center;
    cursor: pointer; user-select: none; -webkit-tap-highlight-color: transparent;
    transition: background .15s; position: relative; gap: .5rem;
  }
  #p0 { background: #ededed; color: #111; }
  #p1 { background: #1c1c21; color: #eaeaea; }
  .player.turn { box-shadow: inset 0 0 0 8px #3fa34d; }
  .player.low .time { color: #e0523f; }
  .player.flag { background: #5a1d18 !important; }
  .player.flag .time { color: #ff7b66; }
  .label { font-size: 1.1rem; letter-spacing: .2em; text-transform: uppercase; opacity: .6; }
  .time {
    font-size: clamp(3.5rem, 16vw, 10rem); font-weight: 700;
    font-variant-numeric: tabular-nums; line-height: 1;
  }
  .moves { font-size: 1rem; opacity: .5; }
  #status { position: absolute; top: .75rem; width: 100%; text-align: center; opacity: .7; font-size: .95rem; pointer-events: none; }
  footer {
    display: flex; flex-wrap: wrap; gap: .6rem; align-items: center; justify-content: center;
    padding: .75rem; background: #17171b; border-top: 1px solid #2a2a30;
  }
  label { display: flex; align-items: center; gap: .4rem; font-size: .9rem; }
  input, select, button {
    font: inherit; padding: .45rem .8rem; border-radius: 8px;
    border: 1px solid #3a3a42; background: #24242a; color: #eaeaea;
  }
  input[type=number] { width: 5rem; }
  button { cursor: pointer; }
  button:hover { background: #2e2e36; }
</style>
</head>
<body>

<main>
  <div class="player" id="p0">
    <div class="label">White</div>
    <div class="time">5:00</div>
    <div class="moves">Moves: 0</div>
  </div>
  <div class="player" id="p1">
    <div class="label">Black</div>
    <div class="time">5:00</div>
    <div class="moves">Moves: 0</div>
  </div>
  <div id="status"></div>
</main>

<footer>
  <label>Minutes <input id="min" type="number" min="1" step="1" value="5" /></label>
  <label>Increment (s) <input id="inc" type="number" min="0" step="1" value="0" /></label>
  <select id="mode">
    <option value="none">No increment</option>
    <option value="fischer">Fischer</option>
    <option value="bronstein">Bronstein (delay)</option>
  </select>
  <button id="apply">Apply &amp; reset</button>
  <button id="pause">Pause (Space)</button>
  <button id="reset">Reset (R)</button>
</footer>

<script>
(() => {
  const NAMES = ['White', 'Black'];

  // ---- Configuration (ms) ----
  const cfg = { base: 5 * 60_000, inc: 0, mode: 'none' };

  // ---- Game state ----
  const g = {};

  function reset() {
    g.time = [cfg.base, cfg.base];  // remaining ms per side
    g.active = 0;                   // side to move; White starts
    g.running = false;              // clock starts on first press
    g.paused = false;
    g.over = null;                  // index of side that flagged
    g.spent = 0;                    // ms used this turn (for Bronstein)
    g.moves = [0, 0];
    g.last = performance.now();
  }

  // Advance clocks based on real elapsed time (drift-free).
  function tick(now = performance.now()) {
    const dt = now - g.last;
    g.last = now;
    if (!g.running || g.paused || g.over !== null) return;

    g.time[g.active] -= dt;
    g.spent += dt;
    if (g.time[g.active] <= 0) {
      g.time[g.active] = 0;
      g.over = g.active;
      beep(220, 0.6);
    }
  }

  // The side to move presses its own button to end its turn.
  function press(i) {
    if (i !== g.active || g.paused || g.over !== null) return;
    tick();
    if (g.over !== null) return render();

    if (cfg.mode === 'fischer') {
      g.time[i] += cfg.inc;                       // add increment after the move
    } else if (cfg.mode === 'bronstein') {
      g.time[i] += Math.min(g.spent, cfg.inc);    // refund time used, up to the delay
    }

    g.moves[i]++;
    g.active = 1 - i;
    g.spent = 0;
    g.running = true;
    beep(660, 0.05);
    render();
  }

  function togglePause() {
    if (!g.running || g.over !== null) return;
    tick();
    g.paused = !g.paused;
    render();
  }

  // ---- Rendering ----
  function fmt(ms) {
    ms = Math.max(0, ms);
    if (ms < 10_000) {                       // under 10s: show tenths
      const t = Math.floor(ms / 100);        // tenths of a second
      return `0:${String(Math.floor(t / 10)).padStart(2, '0')}.${t % 10}`;
    }
    const s = Math.floor(ms / 1000);
    const m = Math.floor(s / 60);
    return `${m}:${String(s % 60).padStart(2, '0')}`;
  }

  function render() {
    [0, 1].forEach(i => {
      const el = document.getElementById('p' + i);
      el.querySelector('.time').textContent = fmt(g.time[i]);
      el.querySelector('.moves').textContent = `Moves: ${g.moves[i]}`;
      el.classList.toggle('turn', g.active === i && g.over === null);
      el.classList.toggle('low', g.time[i] > 0 && g.time[i] < 10_000);
      el.classList.toggle('flag', g.over === i);
    });

    let msg;
    if (g.over !== null) msg = `${NAMES[g.over]} ran out of time. ${NAMES[1 - g.over]} wins.`;
    else if (!g.running) msg = `${NAMES[g.active]} to move. Press your clock to start.`;
    else if (g.paused) msg = 'Paused';
    else msg = `${NAMES[g.active]} to move`;
    document.getElementById('status').textContent = msg;
    document.getElementById('pause').textContent = g.paused ? 'Resume (Space)' : 'Pause (Space)';
  }

  // ---- Sound (no audio files needed) ----
  let ctx = null;
  function beep(freq, dur) {
    try {
      ctx ??= new (window.AudioContext || window.webkitAudioContext)();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.frequency.value = freq;
      gain.gain.value = 0.05;
      osc.connect(gain).connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + dur);
    } catch { /* audio unavailable */ }
  }

  // ---- Main loop ----
  function loop() {
    tick();
    render();
    requestAnimationFrame(loop);
  }

  // ---- Wiring ----
  document.getElementById('p0').addEventListener('pointerdown', () => press(0));
  document.getElementById('p1').addEventListener('pointerdown', () => press(1));
  document.getElementById('pause').addEventListener('click', togglePause);
  document.getElementById('reset').addEventListener('click', () => { reset(); render(); });

  document.getElementById('apply').addEventListener('click', () => {
    cfg.base = Math.max(1, Number(document.getElementById('min').value) || 5) * 60_000;
    cfg.inc = Math.max(0, Number(document.getElementById('inc').value) || 0) * 1000;
    cfg.mode = document.getElementById('mode').value;
    reset();
    render();
  });

  window.addEventListener('keydown', e => {
    const tag = e.target.tagName;
    if (tag === 'INPUT' || tag === 'SELECT') return;
    if (e.code === 'ArrowLeft')  { e.preventDefault(); press(0); }
    else if (e.code === 'ArrowRight') { e.preventDefault(); press(1); }
    else if (e.code === 'Space') { e.preventDefault(); togglePause(); }
    else if (e.code === 'KeyR')  { reset(); render(); }
  });

  reset();
  render();
  loop();
})();
</script>
</body>
</html>
```

## How to use it

- **Start:** White presses the left panel (or `←`) to start the clock. Each press ends that side's turn and starts the opponent's clock.
- **Pause:** `Space` or the Pause button. Time does not drain while paused.
- **Reset:** `R` or the Reset button.
- **Settings:** Set minutes, increment, and mode, then click "Apply & reset."

## Time control modes

| Mode | Behavior |
|---|---|
| No increment | Plain sudden-death clock. |
| Fischer | Adds the increment after every move. |
| Bronstein | Refunds the time used on the move, up to the delay value. The value in the "Increment" box is used as the delay in seconds. |

## Design notes

- **Drift-free timing:** Each frame subtracts the real elapsed time from `performance.now()`, so the clock stays accurate even if the browser throttles timers. It also stays correct when the tab is backgrounded, since the next frame catches up.
- **Low-time warning:** Under 10 seconds, the display switches to tenths of a second, turns red, and emits no sound. You could add a warning beep in `tick()`.
- **Flag fall:** The loser's panel turns dark red and the status line announces the winner.

## Possible extensions

- **Prevent screen sleep:** Call `navigator.wakeLock.request('screen')` on start for phones and tablets.
- **Installable app:** Add a `manifest.json` and a service worker to install it as a PWA that works offline.
- **Persistence:** Save `cfg` to `localStorage` so settings survive a reload.
- **Native apps:** Port the `tick`/`press`/`togglePause` logic to Swift, Kotlin, or Flutter. The state machine carries over directly.
- **Testing:** The logic is pure, so you can unit-test `press()` and `tick()` by stubbing `performance.now()`.

### `baseline_off` (1062 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
build a chess clock app
```
**Exact response received:**
Here's a complete, self-contained chess clock as a single HTML file. Save it as `chess-clock.html` and open it in any modern browser. It works on desktop and mobile.

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Chess Clock</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { height: 100%; font-family: system-ui, sans-serif; background: #111; color: #eee; overflow: hidden; }

  /* Setup screen */
  #setup {
    position: fixed; inset: 0; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 14px; background: #111; z-index: 10;
  }
  #setup h1 { font-size: 36px; margin-bottom: 10px; }
  #setup label { display: flex; gap: 10px; align-items: center; font-size: 18px; }
  #setup input { width: 90px; padding: 6px; font-size: 18px; text-align: center; }
  #setup button {
    margin-top: 16px; padding: 12px 40px; font-size: 20px;
    border: none; border-radius: 8px; background: #fff; color: #111; cursor: pointer;
  }

  /* Game screen */
  #game { display: none; flex-direction: column; height: 100%; }
  .player {
    flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center;
    cursor: pointer; user-select: none; -webkit-user-select: none; touch-action: manipulation;
    transition: background 0.2s, box-shadow 0.2s;
  }
  .player .label { font-size: 18px; letter-spacing: 3px; text-transform: uppercase; opacity: 0.7; }
  .player .time { font-size: min(20vw, 22vh); font-weight: 700; font-variant-numeric: tabular-nums; }
  #p0 { background: #1e3a5f; transform: rotate(180deg); }  /* top player faces the other way */
  #p1 { background: #5f1e1e; }
  .player.active { box-shadow: inset 0 0 0 10px #ffd54f; }
  .player.low .time { color: #ff5252; }
  .player.lost { background: #3a3a3a; }

  #controls {
    position: fixed; left: 50%; top: 50%; transform: translate(-50%, -50%);
    display: flex; flex-direction: column; align-items: center; gap: 10px; z-index: 5;
  }
  #controls .buttons { display: flex; gap: 10px; }
  #controls button {
    padding: 10px 18px; font-size: 16px; border: none; border-radius: 8px;
    background: #fff; color: #111; cursor: pointer;
  }
  #controls button:disabled { opacity: 0.4; cursor: default; }
  #status {
    padding: 4px 12px; border-radius: 6px; background: rgba(0,0,0,0.6);
    font-size: 14px; white-space: nowrap;
  }
</style>
</head>
<body>

<div id="setup">
  <h1>Chess Clock</h1>
  <label>Minutes per player <input id="mins" type="number" value="5" min="0.5" step="0.5"></label>
  <label>Increment (sec) <input id="inc" type="number" value="0" min="0" step="1"></label>
  <button id="startBtn">Start</button>
</div>

<div id="game">
  <div class="player" id="p0"><div class="label">Player 2</div><div class="time">--</div></div>
  <div class="player" id="p1"><div class="label">Player 1</div><div class="time">--</div></div>
  <div id="controls">
    <div class="buttons">
      <button id="pauseBtn">Pause</button>
      <button id="resetBtn">Reset</button>
    </div>
    <div id="status"></div>
  </div>
</div>

<script>
const $ = id => document.getElementById(id);

let baseMs = 0, incMs = 0;
let times = [0, 0];      // remaining ms for each player
let active = -1;         // whose clock is running (-1 = none yet)
let started = false, running = false, over = false, inGame = false;
let last = 0;

// Deduct elapsed time from the active clock. Call before any state change.
function settle() {
  const now = performance.now();
  if (running && active >= 0) {
    times[active] -= now - last;
    if (times[active] <= 0) {
      times[active] = 0;
      running = false;
      over = true;
    }
  }
  last = now;
}

// Player i presses their button after making a move.
function tap(i) {
  if (!inGame || over) return;
  settle();
  if (over) { render(); return; }

  if (!started) {
    started = true;
    active = 1 - i;           // first press starts the opponent's clock
    running = true;
  } else if (running && active === i) {
    times[i] += incMs;        // Fischer increment
    active = 1 - i;
  } else {
    return;                   // ignore presses out of turn or while paused
  }
  render();
}

function togglePause() {
  if (!inGame || !started || over) return;
  settle();
  running = !running;
  render();
}

function startGame() {
  baseMs = Math.max(0.1, parseFloat($('mins').value) || 5) * 60000;
  incMs = Math.max(0, parseFloat($('inc').value) || 0) * 1000;
  times = [baseMs, baseMs];
  active = -1;
  started = running = over = false;
  inGame = true;
  last = performance.now();
  $('setup').style.display = 'none';
  $('game').style.display = 'flex';
  render();
}

function resetGame() {
  inGame = false;
  started = running = over = false;
  active = -1;
  $('game').style.display = 'none';
  $('setup').style.display = 'flex';
}

// Format: m:ss, switching to m:ss.t under 10 seconds
function fmt(ms) {
  if (ms <= 0) return '0:00.0';
  const tenths = Math.floor(ms / 100);
  const totalSec = Math.floor(tenths / 10);
  const m = Math.floor(totalSec / 60);
  const s = String(totalSec % 60).padStart(2, '0');
  return ms < 10000 ? `${m}:${s}.${tenths % 10}` : `${m}:${s}`;
}

function render() {
  for (const i of [0, 1]) {
    const el = $('p' + i);
    el.querySelector('.time').textContent = started ? fmt(times[i]) : fmt(baseMs);
    el.classList.toggle('active', started && !over && active === i);
    el.classList.toggle('low', started && times[i] > 0 && times[i] < 10000);
    el.classList.toggle('lost', over && times[i] === 0);
  }

  let status;
  if (!started) status = 'Tap a player to start';
  else if (over) status = 'Time! Game over';
  else status = running ? 'Running' : 'Paused';
  $('status').textContent = status;

  $('pauseBtn').textContent = running ? 'Pause' : 'Resume';
  $('pauseBtn').disabled = !started || over;
}

// Event wiring
$('startBtn').addEventListener('click', startGame);
$('resetBtn').addEventListener('click', resetGame);
$('pauseBtn').addEventListener('click', togglePause);
$('p0').addEventListener('pointerdown', () => tap(0));
$('p1').addEventListener('pointerdown', () => tap(1));

// Keyboard: Left Shift / Right Shift (or arrow keys) to press, Space to pause
document.addEventListener('keydown', e => {
  if (e.repeat) return;
  if (e.code === 'ShiftLeft' || e.code === 'ArrowLeft') { e.preventDefault(); tap(1); }
  else if (e.code === 'ShiftRight' || e.code === 'ArrowRight') { e.preventDefault(); tap(0); }
  else if (e.code === 'Space') { e.preventDefault(); togglePause(); }
});

// Keep the display ticking (time is computed from performance.now, so throttling is harmless)
setInterval(() => {
  if (running) { settle(); render(); }
}, 100);
</script>
</body>
</html>
```

**How it works**

- **Setup:** Choose minutes per player and an optional Fischer increment in seconds.
- **Playing:** Each player taps their own half after moving. Tapping hands the clock to the opponent. The first tap starts the game.
- **Controls:** Pause/Resume and Reset are in the center.
- **Keyboard:** Left Shift or Left Arrow is Player 1, Right Shift or Right Arrow is Player 2, and Space pauses.
- **Timing:** Uses `performance.now()` deltas, so the clock stays accurate even if the browser throttles the timer.
- **Visuals:** The active player gets a yellow border, the clock turns red under 10 seconds, and the loser's side turns gray when time runs out.

**Possible next steps**

- Add a sound or vibration (`navigator.vibrate`) on low time or when time expires.
- Add a Bronstein delay mode in place of Fischer increment.
- Keep the screen awake during play with the Wake Lock API (`navigator.wakeLock.request('screen')`).
- Wrap it in Capacitor or Electron if you want a native app.

---

## `E03_hurricane_prep` (E_ood_unseen) — `prepare a house for a hurricane`
- **Hook:** `source=ollama`, `skipped=False`, `cues=['storm surge barrier', 'hurricane-rated windows', 'reinforced foundation', 'flood-proofing', 'emergency kit', 'evacuation plan', 'backup power', 'communication system']` (22 tok, 1114.0 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — A is the tightest and has no serious errors, whereas B ends with a dangerous inversion advising generator use indoors, and C is bloated, gives an incorrect bleach dose for 8.25% solution (EPA says about 6 drops per gallon, not 8), and has a muddled surge-barrier section.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (1095 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: storm surge barrier, hurricane-rated windows, reinforced foundation, flood-proofing, emergency kit, evacuation plan, backup power, communication system. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

prepare a house for a hurricane
```
**Exact response received:**
Start preparing well before hurricane season (June through November in the US Atlantic), because many measures take weeks to install. When a storm is forecast, you'll have only a few days.

## Months ahead: structural and permanent upgrades

- **Windows and doors:** Install impact-rated windows or hurricane shutters. Plywood is a temporary fallback, but pre-cut panels with labeled anchor points are much better. Reinforce garage doors with a retrofit bracing kit, since a breached garage door is a common cause of roof and structural failure.
- **Roof:** Have a licensed roofer inspect it. Add hurricane straps or clips connecting the roof to the walls, and check that the roof deck is nailed properly. Replace damaged shingles and seal roof penetrations.
- **Foundation and structure:** Make sure the house is anchored to its foundation with straps or bolts. Older homes often lack this. Have a structural engineer or inspector check if you're unsure.
- **Flood-proofing:** Find your flood zone on FEMA's Flood Map Service Center (msc.fema.gov). If you're in a surge zone, consider a flood insurance policy, since standard homeowners policies don't cover flood. Policies usually have a 30-day waiting period, so buy early. Raise or relocate critical equipment such as the water heater, furnace, electrical panel, and outlets above expected flood level if possible.
- **Drainage:** Clear gutters and downspouts, and make sure grading slopes water away from the foundation.
- **Trees:** Trim dead limbs and any branches that overhang the roof or power lines.

## Storm surge barrier

Surge is often the deadliest hurricane hazard, and it's usually not stopped by wind-resistant construction.
- Install removable flood barriers or flood panels at doorways and low openings if your home is in a surge-prone area.
- Keep sandbags or a water-activated barrier product on hand, but know that sandbags are only partly effective against surge. Stacking them as a seal along doors helps with shallow flooding and rainwater.
- Check whether your flood barrier has been tested or rated. Some commercial systems are certified.

## Emergency kit

Keep a kit for at least 7 to 14 days per person, including pets:
- Water: 1 gallon per person per day
- Non-perishable food that needs no cooking or refrigeration
- Manual can opener
- First-aid kit and at least a 2-week supply of prescription medications
- Flashlights and extra batteries (avoid candles, which are a fire hazard)
- Battery or hand-crank NOAA weather radio
- Cash in small bills (ATMs and card readers may be down)
- Important documents in a waterproof bag: IDs, insurance policies, deeds, medical records. Photograph them and store copies in the cloud.
- Sanitation supplies: toilet paper, trash bags, hand sanitizer, bleach for water purification (unscented, 8.25%, use 8 drops per gallon if you must treat water)
- Phone chargers and a power bank
- Pet food, carriers, and medications
- Tools: wrench to shut off gas, work gloves, tarp, duct tape, multi-tool

## Evacuation plan

- Learn your evacuation zone and route from your county emergency management office. Check whether your home is in a mandatory evacuation zone.
- Plan two routes out, and know shelter locations. Pet-friendly shelters are limited, so look up options early.
- Choose an out-of-area contact everyone can call, since local lines often get jammed.
- Decide on a meeting point for family members who may be separated.
- Fill your vehicle's gas tank as soon as an evacuation is possible. Gas stations often run out or lose power.
- If a mandatory evacuation is ordered, leave. Don't stay to protect the house.

## Backup power

- A generator can keep your refrigerator, sump pump, and a few devices running. Size it for essential loads only.
- **Never run a generator indoors, in a garage, or near windows and vents.** Carbon monoxide kills people every hurricane season. Place it at least 20 feet from the house with the exhaust pointed away. Install battery-powered CO alarms.
- Connect it through a transfer switch or use heavy-duty extension cords rated for outdoor use. Never backfeed a house circuit through a regular outlet, because it endangers utility workers.
- Store fuel safely outside, and check how long it lasts.
- Have a power station (lithium battery pack) as a quieter, indoor-safe alternative for phones, medical devices, and small appliances.
- If you use medical equipment that needs power, register with your utility's medical priority list and have a backup plan.

## Communication system

- Sign up for your county's emergency alert system and enable Wireless Emergency Alerts on your phone.
- Keep the NOAA weather radio tuned to your local station.
- Save key phone numbers on paper.
- Charge all devices before the storm and keep a car charger on hand.
- Agree on a family check-in plan using text messages, since texts often get through when calls don't.

## 48 to 72 hours before landfall

- Follow the forecast from the National Hurricane Center (nhc.noaa.gov) and your local emergency officials. Don't rely only on social media.
- Fill water containers, fill vehicle gas tanks, and withdraw cash.
- Bring in or tie down outdoor furniture, grills, trash cans, potted plants, and anything that could become a projectile.
- Install shutters or plywood on windows and doors.
- Set your refrigerator and freezer to the coldest setting so food lasts longer during an outage.
- Unplug sensitive electronics and move valuables to upper floors if flooding is possible.
- Turn off the main gas and water supply if you're told to, or if you see damage.
- Take photos or video of the house and contents for insurance records.

## During the storm

- Stay inside, away from windows, in an interior room on the lowest level that isn't flood-prone. Use a sturdy interior room such as a bathroom or closet.
- Don't go outside during the eye of the storm. The calm can be followed quickly by the back side of the hurricane.
- Keep your phone charged, but use it sparingly to save battery.

## After the storm

- Don't go out until officials say it's safe.
- Watch for downed power lines, and assume every line is live.
- Avoid floodwater, which may be contaminated or hide hazards.
- Don't run generators or gas appliances in enclosed spaces.
- Document damage with photos before cleaning up, and file your insurance claim promptly.

If you tell me your location, type of home (single-story, two-story, mobile home, coastal or inland), and how much time you have, I can give you a prioritized checklist for your situation.

### `expert_persona` (913 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

prepare a house for a hurricane
```
**Exact response received:**
# Preparing a House for a Hurricane

The most effective preparation happens in two phases: **structural and financial work in the off-season**, and **a time-bound checklist once a storm is forecast**. Since it's December, you have months to address the structural items.

## Phase 1: Off-Season Hardening (Months Ahead)

**Structure**
- **Roof-to-wall connections:** Install hurricane straps or clips (H2.5 or similar) so the roof stays attached to the walls. This is one of the most cost-effective upgrades.
- **Roof covering and deck:** Confirm the roof deck is nailed with ring-shank nails or screws, and replace aging shingles. Consider a "FORTIFIED" roof standard if you live in a high-wind zone.
- **Gable ends:** Brace gable-end walls, which are a common failure point.
- **Garage doors:** Most fail first. Install a rated door or add bracing kits.
- **Exterior doors:** Use 3-inch screws in the hinge and strike plates, and add deadbolts.
- **Openings:** Install impact-rated windows or shutters. If you can't, have 5/8-inch CDX plywood pre-cut and labeled for each opening, with mounting hardware pre-installed.

**Landscaping**
- Remove dead limbs and trim trees away from the roof and power lines. Hire a certified arborist for large trees.

**Utilities and Systems**
- Install a sump pump with battery backup if you have a basement or crawlspace.
- Consider a whole-house surge protector.
- Plan for a generator with a transfer switch, or at minimum a portable unit rated for your needs. It must be run outdoors, at least 20 feet from doors and windows.

**Insurance and Documentation**
- **Check your flood coverage.** Standard homeowners policies exclude flood damage. NFIP and private flood policies usually have a 30-day waiting period, so buy early.
- **Know your wind deductible.** In many coastal states it's a percentage of the home's value (often 1–5%), not a flat amount.
- **Inventory your belongings:** Walk through each room filming video, open closets and drawers, and store the file off-site or in the cloud.
- Keep copies of your policy, deed, IDs, and medical records in a waterproof container or cloud storage.

## Phase 2: When a Storm Is Forecast (72–120 Hours Out)

**Decide early.** Know your evacuation zone (check your county emergency management site) and your route. If officials order evacuation, leave. Don't wait for the storm to arrive.

**Supplies (plan for at least 7 days, ideally 14)**
- Water: 1 gallon per person per day, plus extra for pets
- Non-perishable food and a manual can opener
- A 2-week supply of prescription medications
- First aid kit, flashlights, headlamps, and extra batteries
- Battery power banks and a NOAA weather radio
- Cash, since card systems may be down
- Fuel for the generator and vehicles
- Hygiene supplies, trash bags, and any baby or pet supplies

**Outside the house**
- Bring in or tie down patio furniture, grills, planters, trash cans, and hoses. Anything loose becomes a projectile.
- Clear gutters and downspouts.
- Move vehicles away from trees and power lines.
- Secure or move boats, trailers, and RVs.
- For pools, turn off pumps and heaters and follow your pool company's guidance.

**Openings**
- Install shutters or plywood on all windows and doors, including the garage door.
- Close and lock interior doors to create compartments.

**Indoors**
- Fill bathtubs and large containers with water for flushing and cleaning.
- Freeze water bottles to keep the fridge and freezer cold longer.
- Set refrigerators and freezers to the coldest setting.
- Charge all phones, power banks, and devices.
- Photograph your home and inventory once more.
- Move valuables and documents to upper floors in case of flooding.

## Phase 3: Final Hours

- **If evacuating:** Leave with your supply kit, documents, medications, and pets. Let someone outside the area know your plans.
- **If staying:** Pick an interior room on the lowest floor with no windows, away from glass and exterior walls. Bring a helmet or sturdy headwear, closed-toe shoes, a mattress or blankets, and a radio.
- Turn off the gas at the meter if instructed or if you smell gas. Turn off the water main only if there's a leak or flood risk.
- Use LED lights rather than candles.

## During the Storm

- **Stay inside** until officials give the all-clear, even if it seems calm. The eye of the storm can be followed by strong winds from the opposite direction.
- Never run a generator indoors, in a garage, or near windows. Carbon monoxide kills quickly.
- Listen to official updates on battery-powered or hand-crank radio.

## After the Storm

- **Wait for the official all-clear** before going outside.
- Watch for downed power lines and treat them as live.
- Don't drive through standing water. Six inches can stall a car, and a foot can float one.
- Check for gas leaks by smell and sound. If you smell gas, leave and call the utility.
- Photograph and document all damage **before** cleanup. Then file your claim promptly.
- Tarp damaged roofs as soon as it's safe. Keep receipts for emergency repairs.
- Dry out water-damaged areas within 24–48 hours to prevent mold. Remove wet drywall, carpet, and insulation as needed.
- Use a generator, not a grill, indoors or in enclosed spaces.

If you tell me your location and the type of home (single-story, two-story, mobile home, coastal or inland), I can tailor the priorities. For example, mobile homes need specific tie-downs, and flood risk changes the plan considerably.

### `baseline_off` (715 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
prepare a house for a hurricane
```
**Exact response received:**
Start 3 to 5 days before landfall if you can, and check your local emergency management office for evacuation orders, which override any preparation advice.

## Several days before

**Documents and money**
- Photograph or video every room and your belongings for insurance claims.
- Copy insurance policies, IDs, and medical information into a waterproof bag or cloud storage.
- Check your flood coverage. Standard homeowners policies usually exclude flood damage, and most policies have a waiting period, so buying flood insurance late may not help.
- Get some cash, since power outages can knock out card payments.

**Supplies (enough for at least 3 days, ideally 7 to 14)**
- Water: 1 gallon per person per day, plus extra for pets.
- Non-perishable food that needs no cooking or refrigeration, and a manual can opener.
- Flashlights and headlamps, with spare batteries. Avoid candles.
- A battery or crank NOAA weather radio.
- A first-aid kit and at least a 7-day supply of prescription medications.
- Phone power banks, plus a car charger.
- Garbage bags, a tarp, duct tape, and sanitation supplies.
- A generator, if you have one. Run it only outdoors, at least 20 feet from windows and doors, and never in a garage or enclosed space, because carbon monoxide can kill quickly.

**Exterior work**
- Trim trees and dead branches near the house, and remove anything that could become a projectile.
- Bring in or tie down patio furniture, grills, trash cans, potted plants, hoses, and decorations.
- Secure or store loose items like tools, ladders, and kayaks. Anchor the propane tank if you have one.
- Clear gutters and downspouts, and check that drains are open.

**Protecting the house**
- Install storm shutters or pre-cut plywood (5/8-inch or thicker) for every window and door, with anchors and marked positions. Taping windows does not protect them.
- Check garage doors. Brace them if they are not rated for high wind, since a failed garage door is a common point of entry for wind.
- Check that roof shingles and flashing are intact, and that the roof-to-wall connections are sound. A licensed roofer can inspect them quickly.
- Ensure your exterior doors have deadbolts, and that the locks and hinges work.

## 24 to 48 hours before

- Fill bathtubs and clean containers with water for flushing and washing.
- Fill your vehicle's gas tank and get cash.
- Refill prescriptions and charge all devices.
- Set your refrigerator and freezer to the coldest setting. Keep them closed during an outage: a full freezer holds cold for about 48 hours, and a half-full one for about 24.
- Move valuables, documents, and electronics to upper floors or a waterproof container.
- Plan where to go if you must evacuate, and confirm that the destination accepts your pets.
- Charge a backup phone and set up local emergency alerts.

## Final hours

- Move to your safe room, an interior room on the lowest floor without windows, or a storm shelter. Bring your kit, pets, phone, and a flashlight.
- Turn off utilities only if authorities tell you to, or if you suspect a gas leak or flooding near electrical outlets.
- Keep the fridge and freezer closed.
- Stay away from windows and doors during the storm, including when the wind seems to drop: that may be the eye passing, and the wind will return from the opposite direction.

## After the storm

- Wait for official confirmation that it is safe before going outside.
- Watch for downed power lines, and assume any line is live. Call the utility company.
- Do not run generators, camp stoves, or grills indoors.
- Throw out food and water that may have been contaminated by floodwater. When in doubt, discard it.
- Don't walk or drive through floodwater. Six inches can knock you down, and a foot can carry away a car.
- Document all damage with photos before cleaning up, then file your insurance claim promptly.
- Keep receipts for repairs and temporary housing.

If you tell me your location and the type of home (single-story or two-story, slab or crawlspace, mobile home or not), I can tailor this list, such as by identifying which of these steps matter most for your house.

---

## `E04_ble_sensor` (E_ood_unseen) — `write a bluetooth ble sensor reader`
- **Hook:** `source=ollama`, `skipped=False`, `cues=['BLE scan interval', 'packet format', 'power management', 'encryption', 'range', 'latency']` (14 tok, 442.74 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — C has the most usable workflow (scan, inspect, read, notify, short UUIDs) with concise, relevant caveats, while B adds auto-reconnect but lacks service inspection and pads with tangential notes, and A is simpler with weaker failure handling.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 4}}`

### `cue_primer_on` (849 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: BLE scan interval, packet format, power management, encryption, range, latency. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

write a bluetooth ble sensor reader
```
**Exact response received:**
Here's a Python reader using [`bleak`](https://github.com/hbldh/bleak), which works on Linux, macOS, and Windows. It has three modes: scan and print advertisements, read one GATT characteristic, or subscribe to notifications with automatic reconnect. The example parsers use standard Bluetooth SIG characteristics (Environmental Sensing temperature and Heart Rate), so you can swap in your own sensor's UUID and format.

```python
#!/usr/bin/env python3
"""
ble_sensor_reader.py - scan for, read, and subscribe to BLE sensors.

Install:  pip install bleak
Usage:
  python ble_sensor_reader.py scan --duration 10
  python ble_sensor_reader.py read   --name "MySensor" --uuid 00002a6e-0000-1000-8000-00805f9b34fb
  python ble_sensor_reader.py notify --address AA:BB:CC:DD:EE:FF --uuid 00002a37-0000-1000-8000-00805f9b34fb
  (macOS: use the device UUID shown by the scan instead of a MAC address.)
"""
import argparse
import asyncio
import struct
import sys
from datetime import datetime

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

# ---- Standard Bluetooth SIG characteristics -------------------------------
TEMPERATURE_UUID = "00002a6e-0000-1000-8000-00805f9b34fb"  # sint16, units of 0.01 °C
HEART_RATE_UUID  = "00002a37-0000-1000-8000-00805f9b34fb"  # flags byte + HR value


def parse_temperature(data: bytes) -> str:
    (raw,) = struct.unpack_from("<h", data, 0)   # little-endian signed 16-bit
    return f"{raw * 0.01:.2f} °C"


def parse_heart_rate(data: bytes) -> str:
    flags = data[0]
    if flags & 0x01:                              # bit 0: 0 = uint8, 1 = uint16
        (bpm,) = struct.unpack_from("<H", data, 1)
    else:
        bpm = data[1]
    return f"{bpm} bpm"


PARSERS = {
    TEMPERATURE_UUID.lower(): parse_temperature,
    HEART_RATE_UUID.lower(): parse_heart_rate,
}


def decode(uuid: str, data: bytes) -> str:
    parser = PARSERS.get(uuid.lower())
    return parser(bytes(data)) if parser else f"raw={bytes(data).hex()}"


def now() -> str:
    return datetime.now().isoformat(timespec="milliseconds")


# ---- Scanning (advertisement data, no connection needed) -------------------
async def scan(duration: float) -> None:
    seen: set[str] = set()

    def on_advert(device, adv):
        if device.address in seen:
            return
        seen.add(device.address)
        # Manufacturer data is keyed by 16-bit company ID (little-endian on air).
        mfr = {f"0x{cid:04X}": payload.hex() for cid, payload in adv.manufacturer_data.items()}
        print(f"{device.address}  rssi={adv.rssi:4d} dBm  "
              f"name={adv.local_name or device.name or '-'}  mfr={mfr or '-'}")

    async with BleakScanner(detection_callback=on_advert):
        await asyncio.sleep(duration)


async def resolve_address(args) -> str:
    if args.address:
        return args.address
    dev = await BleakScanner.find_device_by_name(args.name, timeout=args.timeout)
    if dev is None:
        sys.exit(f"Device named {args.name!r} not found within {args.timeout}s")
    return dev.address


# ---- One-shot read --------------------------------------------------------
async def read_once(args) -> None:
    address = await resolve_address(args)
    async with BleakClient(address, timeout=args.timeout) as client:
        data = await client.read_gatt_char(args.uuid)
        print(f"{now()}  {decode(args.uuid, data)}")


# ---- Subscribe to notifications, reconnect on drop -------------------------
async def notify_loop(args) -> None:
    address = await resolve_address(args)
    backoff = 1.0
    while True:
        disconnected = asyncio.Event()
        try:
            async with BleakClient(address, timeout=args.timeout,
                                   disconnected_callback=lambda _: disconnected.set()) as client:
                print(f"{now()}  connected (ATT MTU={client.mtu_size})")
                backoff = 1.0

                def handler(_, data: bytearray):
                    print(f"{now()}  {decode(args.uuid, data)}")

                await client.start_notify(args.uuid, handler)
                await disconnected.wait()          # returns when link drops
        except (BleakError, asyncio.TimeoutError) as exc:
            print(f"{now()}  error: {exc}")
        except asyncio.CancelledError:
            raise
        print(f"{now()}  disconnected; retrying in {backoff:.0f}s")
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 60)             # exponential backoff, capped


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="BLE sensor reader")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="list nearby advertisers")
    s.add_argument("--duration", type=float, default=10.0)

    for name in ("read", "notify"):
        q = sub.add_parser(name)
        g = q.add_mutually_exclusive_group(required=True)
        g.add_argument("--address", help="MAC (Linux/Windows) or UUID (macOS)")
        g.add_argument("--name", help="advertised local name")
        q.add_argument("--uuid", default=TEMPERATURE_UUID, help="GATT characteristic UUID")
        q.add_argument("--timeout", type=float, default=10.0, help="scan/connect timeout (s)")
    return p


def main() -> None:
    args = build_parser().parse_args()
    try:
        if args.cmd == "scan":
            asyncio.run(scan(args.duration))
        elif args.cmd == "read":
            asyncio.run(read_once(args))
        elif args.cmd == "notify":
            asyncio.run(notify_loop(args))
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
```

## Practical notes

**Scan interval and power.** Advertisers send packets every 100 ms to 10 s. Scanning with a window close to the interval (high duty cycle) finds devices quickly but drains the host's power. For battery-powered hosts, use a shorter scan window and a longer interval, and accept that you may miss a sensor that advertises rarely.

**Packet format.** Legacy advertisements carry up to 31 bytes. Manufacturer-specific data (AD type `0xFF`) starts with a 2-byte company ID, little-endian. Bleak exposes this as `adv.manufacturer_data`, keyed by the company ID. BLE 5 extended advertisements can carry up to 255 bytes, but not every OS delivers them.

**Connection latency.** A connected read or notification is limited by the connection interval (7.5 ms to 4 s), plus slave latency if the sensor uses it. Notifications typically arrive within tens of milliseconds at a 30 ms interval. Advertisement-only sensors have no connection, so you get one-way data at the advertising rate.

**Encryption and pairing.** Many sensors require pairing or bonding before they allow reads or notifications. Bleak doesn't pair on Linux, so pair the device with `bluetoothctl` first. On macOS and Windows, the OS may show a pairing prompt. If you see `Insufficient Encryption` or `Insufficient Authentication`, pairing is the fix.

**Range and RSSI.** `adv.rssi` gives a rough signal strength. Indoors, expect about 10 m for typical Class 2 devices and less through walls. RSSI fluctuates by several dBm, so smooth it (for example, with a moving average) before using it for distance estimates.

**Linux setup.** The `bluetooth` service must be running (`systemctl status bluetooth`). Your user needs access to the adapter, usually through the `bluetooth` group. Check the adapter with `bluetoothctl show`.

**Adapting to your sensor.** Find the service and characteristic UUIDs with `bleak`'s `client.services` or a generic BLE explorer app. Add a parser for the payload to `PARSERS`, using the sensor's datasheet to decode the byte layout.

### `expert_persona` (832 words, invariants=4/5, missed=['MTU / packet size'])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

write a bluetooth ble sensor reader
```
**Exact response received:**
# BLE Sensor Reader in Python (bleak)

This tool scans for BLE devices, lists their GATT services, reads characteristics, and streams notifications. It decodes the standard Bluetooth SIG profiles (Heart Rate, Temperature, Battery) and prints raw hex for anything else. It uses [`bleak`](https://github.com/hbldh/bleak), which is cross-platform (Linux via BlueZ, macOS via CoreBluetooth, Windows via WinRT).

## Install

```bash
python3 -m venv venv && source venv/bin/activate
pip install bleak
```

## `ble_sensor_reader.py`

```python
#!/usr/bin/env python3
"""
ble_sensor_reader.py - scan, inspect, read, and stream BLE GATT sensor data.

Examples:
  python ble_sensor_reader.py scan
  python ble_sensor_reader.py inspect --name "MySensor"
  python ble_sensor_reader.py read --address AA:BB:CC:DD:EE:FF --profile battery
  python ble_sensor_reader.py notify --name "HRM" --profile heart-rate
  python ble_sensor_reader.py notify --name "Custom" --char 0000fff4-0000-1000-8000-00805f9b34fb
"""
import argparse
import asyncio
import struct
import sys

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

BASE_UUID = "0000{}-0000-1000-8000-00805f9b34fb"


def full_uuid(value: str) -> str:
    """Expand a 16-bit SIG short UUID ('2a19') to its 128-bit form."""
    value = value.strip().lower()
    return BASE_UUID.format(value) if len(value) == 4 else value


# Standard Bluetooth SIG characteristics
PROFILES = {
    "heart-rate": full_uuid("2a37"),   # Heart Rate Measurement (notify)
    "temperature": full_uuid("2a6e"),  # Temperature (sint16, 0.01 C)
    "battery": full_uuid("2a19"),      # Battery Level (uint8, %)
}


def decode(uuid: str, data: bytearray) -> str:
    """Decode known SIG payloads; fall back to hex for anything else."""
    if uuid == PROFILES["heart-rate"]:
        flags = data[0]
        # Bit 0 of flags: 0 = uint8 HR, 1 = uint16 HR (little-endian)
        hr = struct.unpack_from("<H", data, 1)[0] if flags & 0x01 else data[1]
        return f"Heart rate: {hr} bpm"

    if uuid == PROFILES["temperature"]:
        (raw,) = struct.unpack_from("<h", data, 0)
        return f"Temperature: {raw / 100:.2f} C"

    if uuid == PROFILES["battery"]:
        return f"Battery: {data[0]} %"

    return f"Raw ({len(data)} B): {data.hex(' ')}"


def target_uuid(args) -> str:
    if args.profile:
        return PROFILES[args.profile]
    return full_uuid(args.char)


async def resolve_address(args) -> str:
    """Return a device address, scanning by name if needed."""
    if args.address:
        return args.address
    print(f"Scanning for '{args.name}' (timeout {args.timeout}s)...")
    device = await BleakScanner.find_device_by_name(args.name, timeout=args.timeout)
    if device is None:
        sys.exit(f"Device named '{args.name}' not found.")
    print(f"Found {device.name} @ {device.address}")
    return device.address


async def cmd_scan(args):
    found = await BleakScanner.discover(timeout=args.timeout, return_adv=True)
    rows = sorted(found.values(), key=lambda t: t[1].rssi, reverse=True)
    if not rows:
        print("No devices found.")
    for dev, adv in rows:
        name = adv.local_name or dev.name or "<unnamed>"
        print(f"{adv.rssi:>4} dBm  {dev.address}  {name}")


async def cmd_inspect(args):
    addr = await resolve_address(args)
    async with BleakClient(addr) as client:
        for svc in client.services:
            print(f"Service {svc.uuid}")
            for ch in svc.characteristics:
                props = ",".join(ch.properties)
                print(f"  Char {ch.uuid}  [{props}]")


async def cmd_read(args):
    addr = await resolve_address(args)
    uuid = target_uuid(args)
    async with BleakClient(addr) as client:
        data = await client.read_gatt_char(uuid)
        print(decode(uuid, data))


async def cmd_notify(args):
    addr = await resolve_address(args)
    uuid = target_uuid(args)
    disconnected = asyncio.Event()

    def on_disconnect(_client):
        print("Device disconnected.")
        disconnected.set()

    def on_data(_characteristic, data: bytearray):
        print(decode(uuid, data))

    async with BleakClient(addr, disconnected_callback=on_disconnect) as client:
        await client.start_notify(uuid, on_data)
        print("Streaming notifications. Ctrl+C to stop.")
        try:
            await disconnected.wait()
        finally:
            if client.is_connected:
                await client.stop_notify(uuid)


async def dispatch(args):
    handlers = {
        "scan": cmd_scan,
        "inspect": cmd_inspect,
        "read": cmd_read,
        "notify": cmd_notify,
    }
    await handlers[args.cmd](args)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="BLE sensor reader (bleak)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="Scan for advertising devices")
    s.add_argument("--timeout", type=float, default=8.0)

    for name, helptext in [
        ("inspect", "List services and characteristics"),
        ("read", "Read one characteristic"),
        ("notify", "Subscribe to a characteristic and stream updates"),
    ]:
        sp = sub.add_parser(name, help=helptext)
        dev = sp.add_mutually_exclusive_group(required=True)
        dev.add_argument("--address", help="MAC (Linux/Windows) or UUID (macOS)")
        dev.add_argument("--name", help="Advertised device name")
        sp.add_argument("--timeout", type=float, default=10.0, help="Scan timeout")

        if name != "inspect":
            what = sp.add_mutually_exclusive_group(required=True)
            what.add_argument("--profile", choices=PROFILES.keys())
            what.add_argument("--char", help="Characteristic UUID or 16-bit short form")
    return p


def main():
    args = build_parser().parse_args()
    try:
        asyncio.run(dispatch(args))
    except KeyboardInterrupt:
        print("\nStopped.")
    except BleakError as exc:
        sys.exit(f"BLE error: {exc}")


if __name__ == "__main__":
    main()
```

## Platform Notes

| OS | Requirements |
|---|---|
| **Linux** | BlueZ running (`systemctl status bluetooth`). Run as a user in the `bluetooth` group, or grant capabilities. Use `bluetoothctl` to confirm the device is visible. |
| **macOS** | Grant Bluetooth permission to your terminal or IDE. Devices are identified by UUID, not MAC, so use `--name` or the UUID from `scan`. |
| **Windows** | Windows 10 1703 or later. Bluetooth must be enabled in Settings. |

## Practical Notes

- **Start with `inspect`.** For an unknown sensor, it shows every characteristic and its properties (`read`, `notify`, `write`). Vendor-specific UUIDs have no standard meaning, so you'll need the vendor's GATT documentation or a reverse-engineering pass to decode them.
- **Notifications need the CCCD.** `start_notify` writes the Client Characteristic Configuration Descriptor for you. Don't write it manually.
- **Only one central at a time for many sensors.** Many sensors accept a single connection. Close other apps (phone apps, `bluetoothctl` sessions) that may be holding the link.
- **Pairing is usually unnecessary** for open GATT reads. Some sensors require bonding or encryption; if reads fail with an authentication error, pair the device through the OS first.
- **Reconnect logic.** The `notify` command exits on disconnect. For long-running logging, wrap `cmd_notify` in a retry loop with exponential backoff.
- **Pin your dependency.** Bleak's API has changed across versions (for example, `return_adv` and `find_device_by_name`). Check `pip show bleak` against the signatures used here.

### `baseline_off` (773 words, invariants=4/5, missed=['MTU / packet size'])
**Exact prompt sent:**
```text
write a bluetooth ble sensor reader
```
**Exact response received:**
# BLE Sensor Reader (Python + bleak)

This reader uses [bleak](https://github.com/hbldh/bleak), a cross-platform BLE library that works on Linux (BlueZ), macOS, and Windows. It scans for devices, connects to one, and reads standard GATT sensor characteristics: battery level, temperature, humidity, and heart rate. It can also read any characteristic by UUID, so it works with custom sensors too.

## Install

```bash
pip install bleak
```

## `ble_sensor_reader.py`

```python
#!/usr/bin/env python3
"""
Simple BLE sensor reader using bleak.

Usage:
  python ble_sensor_reader.py --scan
  python ble_sensor_reader.py --name "MySensor"
  python ble_sensor_reader.py --address AA:BB:CC:DD:EE:FF
  python ble_sensor_reader.py --address AA:BB:CC:DD:EE:FF --read 0000xxxx-0000-1000-8000-00805f9b34fb
"""
import argparse
import asyncio
import struct
from datetime import datetime

from bleak import BleakClient, BleakScanner

# Standard Bluetooth SIG characteristic UUIDs
BATTERY_LEVEL = "00002a19-0000-1000-8000-00805f9b34fb"
TEMPERATURE = "00002a6e-0000-1000-8000-00805f9b34fb"   # sint16, 0.01 °C
HUMIDITY = "00002a6f-0000-1000-8000-00805f9b34fb"      # uint16, 0.01 %
HEART_RATE = "00002a37-0000-1000-8000-00805f9b34fb"    # notify


def parse_heart_rate(data: bytearray) -> int:
    flags = data[0]
    if flags & 0x01:  # bit 0 set -> 16-bit HR value
        return struct.unpack_from("<H", data, 1)[0]
    return data[1]    # 8-bit HR value


def parse_standard(uuid: str, data: bytearray):
    """Decode well-known characteristics, fall back to raw hex otherwise."""
    if uuid == BATTERY_LEVEL:
        return f"{data[0]} %"
    if uuid == TEMPERATURE:
        return f"{struct.unpack_from('<h', data)[0] / 100:.2f} °C"
    if uuid == HUMIDITY:
        return f"{struct.unpack_from('<H', data)[0] / 100:.2f} %"
    if uuid == HEART_RATE:
        return f"{parse_heart_rate(data)} bpm"
    return data.hex(" ")


async def scan(timeout: float):
    print(f"Scanning for {timeout}s...")
    devices = await BleakScanner.discover(timeout=timeout)
    for d in sorted(devices, key=lambda d: d.name or ""):
        print(f"{d.address:40}  {d.name or '(no name)'}")


async def find_device(address: str | None, name: str | None, timeout: float = 10):
    if address:
        return address
    print(f"Searching for device named '{name}'...")
    device = await BleakScanner.find_device_by_filter(
        lambda d, _adv: (d.name or "").lower() == name.lower(), timeout=timeout
    )
    if device is None:
        raise SystemExit(f"Device '{name}' not found")
    return device.address


async def read_once(client: BleakClient, uuids: list[str]):
    ts = datetime.now().strftime("%H:%M:%S")
    for uuid in uuids:
        try:
            raw = await client.read_gatt_char(uuid)
            print(f"[{ts}] {uuid[:8]}: {parse_standard(uuid, raw)}")
        except Exception as e:
            print(f"[{ts}] {uuid[:8]}: read failed ({e})")


async def run(args):
    address = await find_device(args.address, args.name)
    print(f"Connecting to {address}...")

    async with BleakClient(address, timeout=15) as client:
        print(f"Connected: {client.is_connected}")

        # Show available services if asked
        if args.list:
            for service in client.services:
                print(f"Service {service.uuid}  ({service.description})")
                for char in service.characteristics:
                    print(f"   {char.uuid}  props={','.join(char.properties)}")
            return

        # Custom characteristic: read raw value
        if args.read:
            raw = await client.read_gatt_char(args.read)
            print(f"Raw ({len(raw)} bytes): {raw.hex(' ')}")
            print(f"As text: {bytes(raw).decode(errors='replace')}")
            return

        # Standard sensors that the device actually exposes
        readable = [u for u in (BATTERY_LEVEL, TEMPERATURE, HUMIDITY)
                    if client.services.get_characteristic(u)]
        has_hr = client.services.get_characteristic(HEART_RATE) is not None

        if has_hr:
            def hr_callback(_sender, data):
                ts = datetime.now().strftime("%H:%M:%S")
                print(f"[{ts}] Heart rate: {parse_heart_rate(data)} bpm")

            await client.start_notify(HEART_RATE, hr_callback)
            print("Subscribed to heart rate notifications")

        if not readable and not has_hr:
            print("No standard sensor characteristics found. Use --list or --read <uuid>.")
            return

        print("Reading sensors (Ctrl+C to stop)...")
        try:
            while client.is_connected:
                if readable:
                    await read_once(client, readable)
                await asyncio.sleep(args.interval)
        finally:
            if has_hr:
                await client.stop_notify(HEART_RATE)


def main():
    p = argparse.ArgumentParser(description="BLE sensor reader")
    p.add_argument("--scan", action="store_true", help="scan and list devices")
    p.add_argument("--scan-time", type=float, default=5.0)
    p.add_argument("--address", help="device address (MAC on Linux/Windows, UUID on macOS)")
    p.add_argument("--name", help="device name to search for")
    p.add_argument("--list", action="store_true", help="list services and characteristics")
    p.add_argument("--read", metavar="UUID", help="read a single characteristic and print raw bytes")
    p.add_argument("--interval", type=float, default=2.0, help="poll interval in seconds")
    args = p.parse_args()

    try:
        if args.scan:
            asyncio.run(scan(args.scan_time))
        elif args.address or args.name:
            asyncio.run(run(args))
        else:
            p.error("specify --scan, --address, or --name")
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
```

## Usage

1. Find your sensor:
   ```bash
   python ble_sensor_reader.py --scan
   ```
2. Inspect what it exposes:
   ```bash
   python ble_sensor_reader.py --name "MySensor" --list
   ```
3. Read standard sensors (battery, temperature, humidity, heart rate are picked up automatically):
   ```bash
   python ble_sensor_reader.py --name "MySensor" --interval 1
   ```
4. Read a vendor-specific characteristic:
   ```bash
   python ble_sensor_reader.py --address AA:BB:CC:DD:EE:FF --read 6e400003-b5a3-f393-e0a9-e50e24dcca9e
   ```

## Adapting to a custom sensor

Most cheap sensors use vendor-specific UUIDs and byte layouts. Run `--list` to find the characteristic, then decode the raw bytes with `struct`. For example, if a characteristic returns two little-endian int16 values, temperature and humidity divided by 100:

```python
t, h = struct.unpack("<hh", raw)
print(t / 100, h / 100)
```

Check the vendor's documentation or sniff the values to confirm the byte order and scaling.

## Platform notes

- **Linux:** BlueZ must be running (`systemctl status bluetooth`). If you get permission errors, add your user to the `bluetooth` group or run with appropriate permissions.
- **macOS:** Use the UUID shown by `--scan` in place of a MAC address. Grant Terminal Bluetooth permission in System Settings.
- **Windows:** Requires Windows 10 or later. Pairing is usually not required for reading GATT.
- Some sensors require pairing or a specific connection sequence before they expose data. If reads fail with an authentication error, pair the device through the OS first.

---

## `E05_video_transcode` (E_ood_unseen) — `build a video transcoding pipeline`
- **Hook:** `source=ollama`, `skipped=False`, `cues=['input resolution', 'output format', 'encoding codec', 'transcoding algorithm', 'quality threshold', 'error correction', 'redundancy', 'scalability']` (19 tok, 1069.86 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — A is the leanest and most directly runnable (though it misses pix_fmt and rotation handling), while B is more thorough but heavier with a likely failing copy step into a nonexistent /data/input, and C ships broken code followed by a mid-answer patch.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 2, "scope_fidelity": 2}}`

### `cue_primer_on` (1503 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: input resolution, output format, encoding codec, transcoding algorithm, quality threshold, error correction, redundancy, scalability. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

build a video transcoding pipeline
```
**Exact response received:**
# Video transcoding pipeline (ffmpeg, HLS output)

This is a single-host pipeline that turns any input video into an adaptive-bitrate HLS package. It covers probing, rendition selection, encoding, quality checks, integrity verification, atomic publishing, and retries. The notes at the end cover scaling it out.

## Design decisions

- **Input resolution:** Probe with `ffprobe` and reject files with no video stream or unknown duration. Honor rotation metadata, since phone footage stores it that way. Only produce renditions at or below the source height, so there's no upscaling. A source smaller than the smallest rung gets one rendition at its own height.
- **Output format:** HLS with fragmented MP4 segments (CMAF-style), 6-second segments, a per-rung `index.m3u8`, and a `master.m3u8` that lists all rungs.
- **Codec:** H.264 High profile for broad device compatibility, `yuv420p` output (this also converts 10-bit sources to 8-bit), and AAC-LC stereo audio.
- **Transcoding algorithm:** Constrained VBR (target bitrate, `maxrate` at 107%, `bufsize` at 2x) with a keyframe forced at every segment boundary so the renditions switch cleanly.
- **Quality threshold:** Optional VMAF floor (`--vmaf-min 93`). A rung that misses the floor is re-encoded at 25% more bitrate.
- **Error handling and integrity:** Retry transient ffmpeg failures with exponential backoff. Fully decode each rung to catch corruption, and check its duration against the source. Record SHA-256 hashes of every output file in a manifest.
- **Redundancy:** Encode into a temp directory and publish with an atomic rename, so consumers never see partial output. The input is never modified. Outputs are keyed by the input's SHA-256, so re-running the pipeline on the same file is a no-op.
- **Scalability:** Renditions encode in parallel with threads per job, and the thread count is divided across workers to avoid oversubscribing the CPU.

## Code

Save as `transcode.py`:

```python
#!/usr/bin/env python3
"""HLS transcoding pipeline: probe -> ladder -> encode -> verify -> publish.

Needs ffmpeg and ffprobe on PATH (libvmaf is required only for --vmaf-min).
  python3 transcode.py input.mov /srv/media --workers 3 --vmaf-min 93
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LADDER = [(1080, 5000, 192), (720, 2800, 128), (480, 1400, 96), (360, 800, 64)]  # (height, video kbps, audio kbps)
SEGMENT_S = 6
MAX_ATTEMPTS = 3
QUALITY_BOOST = 1.25  # extra bitrate when a rung misses the VMAF floor


def sh(cmd, check=True):
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def probe(path):
    data = json.loads(sh(["ffprobe", "-v", "error", "-print_format", "json",
                          "-show_format", "-show_streams", str(path)]).stdout)
    streams = data.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if v is None:
        raise ValueError(f"{path}: no video stream")
    duration = float(data.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise ValueError(f"{path}: unknown or zero duration")
    w, h = int(v["width"]), int(v["height"])
    rot = int(v.get("tags", {}).get("rotate", 0))
    for sd in v.get("side_data_list", []):
        rot = int(sd.get("rotation", rot))
    if abs(rot) % 180 == 90:  # rotated footage: display size is transposed
        w, h = h, w
    return {"width": w, "height": h, "duration": duration,
            "has_audio": any(s.get("codec_type") == "audio" for s in streams)}


def pick_rungs(info):
    rows = [r for r in LADDER if r[0] <= info["height"]]
    if not rows:  # source smaller than the smallest rung: one rendition at source size
        rows = [((info["height"] // 2) * 2, 400, 64)]  # yuv420p needs even height
    out = []
    for h, v_kbps, a_kbps in rows:
        w = round(info["width"] * h / info["height"] / 2) * 2
        out.append((h, w, v_kbps, a_kbps))
    return out


def encode_rung(src, out_dir, h, v_kbps, a_kbps, has_audio, threads):
    rung = out_dir / f"{h}p"
    rung.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-threads", str(threads), "-i", str(src),
           "-map", "0:v:0", "-vf", f"scale=-2:{h},format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-profile:v", "high",
           "-b:v", f"{v_kbps}k", "-maxrate", f"{int(v_kbps * 1.07)}k",
           "-bufsize", f"{2 * v_kbps}k",
           "-force_key_frames", f"expr:gte(t,n_forced*{SEGMENT_S})", "-sc_threshold", "0"]
    if has_audio:
        cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", f"{a_kbps}k", "-ac", "2"]
    cmd += ["-f", "hls", "-hls_time", str(SEGMENT_S), "-hls_playlist_type", "vod",
            "-hls_segment_type", "fmp4",
            "-hls_segment_filename", str(rung / "seg_%04d.m4s"),
            str(rung / "index.m3u8")]
    sh(cmd)
    return rung


def vmaf_score(src, encoded, w, h, seconds=60):
    """Mean VMAF over the first `seconds` of the rendition. None if libvmaf is missing."""
    r = sh(["ffmpeg", "-v", "info", "-t", str(seconds), "-i", str(encoded), "-i", str(src),
            "-lavfi", (f"[0:v]setpts=PTS-STARTPTS[d];"
                       f"[1:v]scale={w}:{h}:flags=bicubic,setpts=PTS-STARTPTS[r];"
                       "[d][r]libvmaf"),
            "-f", "null", "-"], check=False)
    m = re.search(r"VMAF score: ([\d.]+)", r.stderr)
    return float(m.group(1)) if m else None


def build_rung(src, tmp, row, has_audio, vmaf_min, threads):
    h, w, v_kbps, a_kbps = row
    last_err = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            rung = encode_rung(src, tmp, h, v_kbps, a_kbps, has_audio, threads)
            verify(rung, probe_duration_source)  # replaced below via closure-free call
            score = None
            if vmaf_min is not None:
                score = vmaf_score(src, rung / "index.m3u8", w, h)
                if score is None:
                    raise RuntimeError("VMAF unavailable: ffmpeg was built without libvmaf")
            if vmaf_min is None or score >= vmaf_min:
                return {"height": h, "width": w, "kbps": v_kbps,
                        "audio_kbps": a_kbps, "vmaf": score}
            print(f"{h}p VMAF {score:.2f} < {vmaf_min}; retrying at {int(v_kbps * QUALITY_BOOST)}k",
                  file=sys.stderr)
            v_kbps = int(v_kbps * QUALITY_BOOST)
        except subprocess.CalledProcessError as e:
            last_err = e.stderr.strip()
            time.sleep(2 ** attempt)
    raise RuntimeError(f"{h}p failed after {MAX_ATTEMPTS} attempts: {last_err or 'quality below floor'}")
```

Wait, the `verify` call above references a variable that doesn't exist. Here is the corrected `build_rung` with the expected duration passed explicitly. Replace the function above with this version:

```python
def build_rung(src, tmp, row, info, vmaf_min, threads):
    h, w, v_kbps, a_kbps = row
    last_err = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            rung = encode_rung(src, tmp, h, v_kbps, a_kbps, info["has_audio"], threads)
            verify(rung, info["duration"])  # full decode + duration check
            score = None
            if vmaf_min is not None:
                score = vmaf_score(src, rung / "index.m3u8", w, h)
                if score is None:
                    raise RuntimeError("VMAF unavailable: ffmpeg was built without libvmaf")
            if vmaf_min is None or score >= vmaf_min:
                return {"height": h, "width": w, "kbps": v_kbps,
                        "audio_kbps": a_kbps, "vmaf": score}
            print(f"{h}p VMAF {score:.2f} < {vmaf_min}; retrying at {int(v_kbps * QUALITY_BOOST)}k",
                  file=sys.stderr)
            v_kbps = int(v_kbps * QUALITY_BOOST)
        except subprocess.CalledProcessError as e:
            last_err = e.stderr.strip()
            time.sleep(2 ** attempt)
    raise RuntimeError(f"{h}p failed after {MAX_ATTEMPTS} attempts: {last_err or 'quality below floor'}")


def verify(rung, expected_s):
    playlist = rung / "index.m3u8"
    r = sh(["ffmpeg", "-v", "error", "-i", str(playlist), "-f", "null", "-"], check=False)
    if r.returncode or r.stderr.strip():
        raise RuntimeError(f"{playlist}: decode errors: {r.stderr.strip()[:500]}")
    d = float(json.loads(sh(["ffprobe", "-v", "error", "-print_format", "json",
                             "-show_format", str(playlist)]).stdout)["format"]["duration"])
    if abs(d - expected_s) > 1.0:
        raise RuntimeError(f"{playlist}: duration {d:.2f}s, expected ~{expected_s:.2f}s")


def write_master(out, results, has_audio):
    codecs = "avc1.640028" + (",mp4a.40.2" if has_audio else "")  # High@4.0, AAC-LC
    lines = ["#EXTM3U", "#EXT-X-VERSION:7"]
    for r in results:
        bw = (r["kbps"] + (r["audio_kbps"] if has_audio else 0)) * 1000
        lines.append(f'#EXT-X-STREAM-INF:BANDWIDTH={bw},RESOLUTION={r["width"]}x{r["height"]},CODECS="{codecs}"')
        lines.append(f"{r['height']}p/index.m3u8")
    (out / "master.m3u8").write_text("\n".join(lines) + "\n")


def file_sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("out_root", type=Path)
    ap.add_argument("--workers", type=int, default=2, help="renditions encoded in parallel")
    ap.add_argument("--vmaf-min", type=float, help="minimum VMAF per rung (requires libvmaf)")
    args = ap.parse_args()

    src = args.input.resolve()
    info = probe(src)
    digest = file_sha256(src)
    final = args.out_root / digest
    if (final / "manifest.json").exists():
        print(f"already published: {final}")
        return

    args.out_root.mkdir(parents=True, exist_ok=True)
    threads = max(1, (os.cpu_count() or 2) // args.workers)
    rows = pick_rungs(info)
    tmp = Path(tempfile.mkdtemp(prefix=".tmp-", dir=args.out_root))
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = [pool.submit(build_rung, src, tmp, row, info, args.vmaf_min, threads)
                    for row in rows]
            results = sorted((f.result() for f in futs), key=lambda r: -r["height"])

        write_master(tmp, results, info["has_audio"])
        files = {str(p.relative_to(tmp)): file_sha256(p)
                 for p in tmp.rglob("*") if p.is_file()}
        (tmp / "manifest.json").write_text(json.dumps({
            "source": str(src), "sha256": digest, "duration": info["duration"],
            "renditions": results, "files": files}, indent=2))

        os.replace(tmp, final)  # atomic publish on the same filesystem
        print(f"published: {final}")
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


if __name__ == "__main__":
    main()
```

## Usage

Make a test input:

```bash
ffmpeg -f lavfi -i testsrc2=size=1920x1080:rate=30 -f lavfi -i sine \
  -t 30 -c:v libx264 -c:a aac test.mp4
```

Run the pipeline:

```bash
python3 transcode.py test.mp4 /tmp/media --workers 3 --vmaf-min 93
```

The output looks like `/tmp/media/<sha256>/master.m3u8`. Play it in any HLS player, such as hls.js in a browser or VLC.

## Scaling it out

- **Work queue:** Put jobs on SQS, RabbitMQ, or Redis (Celery or RQ). Run stateless workers that pull a job, download the source from object storage, run this script, and upload the output folder. Send repeated failures to a dead-letter queue.
- **Hardware encoding:** Swap `libx264` for `h264_nvenc` on NVIDIA, `h264_qsv` on Intel, or `h264_videotoolbox` on macOS, and add the matching `-hwaccel` flag on the decode side. Hardware encoders are much faster but usually produce slightly lower quality per bit, so re-check VMAF.
- **Chunked encoding for long videos:** Split the source at keyframes into chunks (for example, with `ffmpeg -f segment -c copy`), encode the chunks in parallel across machines, then stitch them. This is how most large platforms cut wall-clock time.
- **Newer codecs:** For bandwidth savings, add an AV1 ladder with `libsvtav1` (try `-crf 30 -preset 6`) or an HEVC ladder, and list them as additional variants in the master playlist. Check device support first, because older devices can't decode AV1.
- **Storage and delivery:** Upload `master.m3u8`, the rung folders, and `manifest.json` to object storage behind a CDN. Set long cache lifetimes on segments, since they are immutable. Keep the manifest so you can verify integrity later and detect bit rot.

### `expert_persona` (1654 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

build a video transcoding pipeline
```
**Exact response received:**
# Video Transcoding Pipeline: Python, FFmpeg, and Redis

This is a working, production-shaped baseline. It turns an uploaded file into an adaptive-bitrate HLS package (1080p/720p/480p/360p) with a master playlist and a thumbnail. It includes a Redis-backed job queue, retries with a dead-letter list, idempotent processing, atomic publishing, and graceful shutdown. I haven't executed this code in this session, so run the smoke test below before relying on it.

## Architecture

```
 submit ──► Redis queue ──► worker (N replicas)
                              │  ffprobe  → validate, read display dimensions
                              │  ffmpeg   → one HLS rendition per ladder rung
                              │  master.m3u8 + thumbnail
                              ▼
              /data/work/<job>  ──(atomic rename)──►  /data/output/<job>
```

Create the project in `/tmp/transcoder`:

```
transcoder/
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── transcoder/
    ├── __init__.py
    ├── config.py
    ├── probe.py
    ├── ladder.py
    ├── transcode.py
    ├── worker.py
    └── submit.py
```

## Files

**requirements.txt**
```
redis>=5.0
```

**transcoder/__init__.py** (empty)

**transcoder/config.py**
```python
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    work_root: str = os.getenv("WORK_ROOT", "/data/work")
    output_root: str = os.getenv("OUTPUT_ROOT", "/data/output")
    segment_seconds: int = int(os.getenv("SEGMENT_SECONDS", "6"))
    ffmpeg_timeout_s: int = int(os.getenv("FFMPEG_TIMEOUT_S", "3600"))
    max_attempts: int = int(os.getenv("MAX_ATTEMPTS", "3"))
    queue_key: str = "transcode:queue"
    processing_key: str = "transcode:processing"
    dead_key: str = "transcode:dead"
    status_prefix: str = "transcode:job:"


SETTINGS = Settings()
```

**transcoder/probe.py**
```python
import json
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class MediaInfo:
    width: int       # display width (after rotation metadata)
    height: int      # display height
    duration: float  # seconds


def probe(path: str) -> MediaInfo:
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", path,
    ]
    out = subprocess.run(cmd, capture_output=True, text=True,
                         check=True, timeout=60).stdout
    data = json.loads(out)
    streams = data.get("streams", [])

    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise ValueError("no video stream found")

    duration = float(data.get("format", {}).get("duration")
                     or video.get("duration") or 0)
    if duration <= 0:
        raise ValueError("could not determine duration")

    # Phone videos store rotation as metadata; ffmpeg autorotates on decode,
    # so the displayed dimensions are swapped for 90/270 degrees.
    rotation = abs(int(video.get("tags", {}).get("rotate", 0) or 0))
    for sd in video.get("side_data_list", []):
        if "rotation" in sd:
            rotation = abs(int(sd["rotation"]))

    width, height = int(video["width"]), int(video["height"])
    if rotation % 180 == 90:
        width, height = height, width

    return MediaInfo(width=width, height=height, duration=duration)
```

**transcoder/ladder.py**
```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Rendition:
    name: str
    height: int
    video_kbps: int
    audio_kbps: int
    codec_string: str  # RFC 6381 string for the HLS CODECS attribute


LADDER = [
    Rendition("1080p", 1080, 5000, 192, "avc1.640028,mp4a.40.2"),
    Rendition("720p",   720, 2800, 128, "avc1.64001f,mp4a.40.2"),
    Rendition("480p",   480, 1400, 128, "avc1.64001e,mp4a.40.2"),
    Rendition("360p",   360,  800,  96, "avc1.64001e,mp4a.40.2"),
]


def select_renditions(source_height: int) -> list[Rendition]:
    """Never upscale. Rungs taller than the source are dropped."""
    picked = [r for r in LADDER if r.height <= source_height]
    if picked:
        return picked
    # Source is smaller than the smallest rung: emit one rendition at source size.
    h = source_height - (source_height % 2)
    return [replace(LADDER[-1], name=f"{h}p", height=h, video_kbps=400, audio_kbps=64)]
```

**transcoder/transcode.py**
```python
import os
import subprocess

from .config import SETTINGS
from .ladder import Rendition, select_renditions
from .probe import MediaInfo

FFMPEG_BASE = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]


def _run(cmd: list[str], timeout: int) -> None:
    subprocess.run(cmd, check=True, timeout=timeout,
                   stdin=subprocess.DEVNULL, capture_output=True, text=True)


def output_size(info: MediaInfo, height: int) -> tuple[int, int]:
    width = round(info.width * height / info.height / 2) * 2  # keep even
    return width, height


def encode_rendition(src: str, out_dir: str, r: Rendition, seg: int) -> None:
    os.makedirs(out_dir, exist_ok=True)
    vb = r.video_kbps
    cmd = FFMPEG_BASE + [
        "-i", src,
        "-map", "0:v:0",
        "-map", "0:a:0?",                       # '?' makes audio optional
        "-vf", f"scale=-2:{r.height}:flags=lanczos",
        "-c:v", "libx264", "-preset", "medium", "-profile:v", "high",
        "-pix_fmt", "yuv420p",
        "-b:v", f"{vb}k", "-maxrate", f"{int(vb * 1.07)}k", "-bufsize", f"{vb * 2}k",
        # Keyframes at fixed time intervals so renditions switch cleanly.
        "-force_key_frames", f"expr:gte(t,n_forced*{seg})",
        "-sc_threshold", "0",
        "-c:a", "aac", "-b:a", f"{r.audio_kbps}k", "-ac", "2",
        "-f", "hls",
        "-hls_time", str(seg),
        "-hls_playlist_type", "vod",
        "-hls_segment_filename", os.path.join(out_dir, "seg_%05d.ts"),
        os.path.join(out_dir, "index.m3u8"),
    ]
    _run(cmd, timeout=SETTINGS.ffmpeg_timeout_s)


def write_master(work_dir: str, entries: list[tuple[Rendition, int, int]]) -> None:
    lines = ["#EXTM3U", "#EXT-X-VERSION:3"]
    for r, w, h in entries:
        bandwidth = int(r.video_kbps * 1.07 + r.audio_kbps) * 1000
        lines.append(
            f'#EXT-X-STREAM-INF:BANDWIDTH={bandwidth},RESOLUTION={w}x{h},'
            f'CODECS="{r.codec_string}"'
        )
        lines.append(f"{r.name}/index.m3u8")
    with open(os.path.join(work_dir, "master.m3u8"), "w") as f:
        f.write("\n".join(lines) + "\n")


def make_thumbnail(src: str, out_jpg: str, duration: float) -> None:
    _run(FFMPEG_BASE + [
        "-ss", f"{duration * 0.1:.3f}", "-i", src,
        "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3",
        out_jpg,
    ], timeout=300)


def transcode_job(src: str, work_dir: str, info: MediaInfo) -> None:
    entries = []
    for r in select_renditions(info.height):
        w, h = output_size(info, r.height)
        encode_rendition(src, os.path.join(work_dir, r.name), r, SETTINGS.segment_seconds)
        entries.append((r, w, h))
    write_master(work_dir, entries)
    make_thumbnail(src, os.path.join(work_dir, "thumb.jpg"), info.duration)
```

**transcoder/worker.py**
```python
import json
import logging
import os
import shutil
import signal
import subprocess
import threading

import redis

from .config import SETTINGS
from .probe import probe
from .transcode import transcode_job

log = logging.getLogger("worker")


class PermanentError(Exception):
    """Failures that retrying cannot fix (bad input). Sent straight to dead-letter."""


def set_status(r: redis.Redis, job_id: str, state: str, **fields) -> None:
    r.hset(SETTINGS.status_prefix + job_id, mapping={"state": state, **{k: str(v) for k, v in fields.items()}})


def process(job: dict) -> None:
    job_id, src = job["job_id"], job["input"]
    final_dir = os.path.join(SETTINGS.output_root, job_id)

    # Idempotency: a redelivered job whose output already exists is a no-op.
    if os.path.isfile(os.path.join(final_dir, "master.m3u8")):
        return

    if not os.path.isfile(src):
        raise PermanentError(f"input missing: {src}")
    try:
        info = probe(src)
    except (ValueError, subprocess.CalledProcessError) as exc:
        raise PermanentError(f"invalid media: {exc}") from exc

    work_dir = os.path.join(SETTINGS.work_root, job_id)
    shutil.rmtree(work_dir, ignore_errors=True)
    os.makedirs(work_dir)

    transcode_job(src, work_dir, info)

    # Atomic publish: readers never see a half-written package.
    # work_root and output_root must be on the same filesystem for os.replace.
    shutil.rmtree(final_dir, ignore_errors=True)
    os.makedirs(SETTINGS.output_root, exist_ok=True)
    os.replace(work_dir, final_dir)


def handle(r: redis.Redis, raw: str, stop: threading.Event) -> None:
    job = json.loads(raw)
    job_id = job["job_id"]
    try:
        set_status(r, job_id, "processing", attempt=job.get("attempts", 0) + 1)
        process(job)
        set_status(r, job_id, "done", output=os.path.join(SETTINGS.output_root, job_id))
        log.info("job %s done", job_id)
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"[:2000]
        job["attempts"] = job.get("attempts", 0) + 1
        permanent = isinstance(exc, PermanentError)
        if not permanent and job["attempts"] < SETTINGS.max_attempts:
            log.warning("job %s failed (attempt %d), requeueing: %s", job_id, job["attempts"], err)
            set_status(r, job_id, "retrying", error=err)
            r.lpush(SETTINGS.queue_key, json.dumps(job))   # push back BEFORE removing original
        else:
            log.error("job %s dead-lettered: %s", job_id, err)
            set_status(r, job_id, "failed", error=err)
            r.lpush(SETTINGS.dead_key, json.dumps(job))
    finally:
        r.lrem(SETTINGS.processing_key, 1, raw)  # raw is the original payload string


def main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    r = redis.Redis.from_url(SETTINGS.redis_url, decode_responses=True)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())

    log.info("worker started")
    while not stop.is_set():
        # Atomically move one job from the queue to the processing list.
        raw = r.blmove(SETTINGS.queue_key, SETTINGS.processing_key,
                       timeout=5, src="RIGHT", dest="LEFT")
        if raw is None:
            continue
        handle(r, raw, stop)  # in-flight job finishes before we exit
    log.info("worker stopped")


if __name__ == "__main__":
    main()
```

**transcoder/submit.py**
```python
import json
import os
import sys
import uuid

import redis

from .config import SETTINGS
from .worker import set_status


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: python -m transcoder.submit /path/to/input.mp4")
    src = os.path.abspath(sys.argv[1])
    if not os.path.isfile(src):
        sys.exit(f"not a file: {src}")

    r = redis.Redis.from_url(SETTINGS.redis_url, decode_responses=True)
    job = {"job_id": uuid.uuid4().hex, "input": src, "attempts": 0}
    set_status(r, job["job_id"], "queued")
    r.lpush(SETTINGS.queue_key, json.dumps(job))
    print(job["job_id"])


if __name__ == "__main__":
    main()
```

**Dockerfile**
```dockerfile
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY transcoder/ ./transcoder/

ENV PYTHONUNBUFFERED=1
STOPSIGNAL SIGTERM
CMD ["python", "-m", "transcoder.worker"]
```

**docker-compose.yml**
```yaml
services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes: ["redis:/data"]

  worker:
    build: .
    environment:
      REDIS_URL: redis://redis:6379/0
      WORK_ROOT: /data/work
      OUTPUT_ROOT: /data/output
    volumes:
      - media:/data
    depends_on: [redis]
    deploy:
      replicas: 4
    stop_grace_period: 2h   # let in-flight transcodes finish on deploy

volumes:
  redis:
  media:
```

## Running It

```bash
cd /tmp/transcoder
docker compose up -d --build

# Put a source file in the shared volume, then submit it.
docker compose cp sample.mp4 worker:/data/input/sample.mp4
docker compose exec worker python -m transcoder.submit /data/input/sample.mp4
# prints a job_id

# Check status (replace <job_id>)
docker compose exec redis redis-cli HGETALL transcode:job:<job_id>

# Output: /data/output/<job_id>/master.m3u8, 720p/index.m3u8, ..., thumb.jpg
```

Play the result in any HLS player (for example, hls.js or `ffplay`) by opening `master.m3u8`.

## Production Considerations

**Queue durability.** The `BLMOVE` pattern handles a worker crash mid-job only if something requeues orphaned entries in `transcode:processing`. Add a reaper that moves items older than a visibility timeout back to the queue, or switch to SQS, RabbitMQ, or Celery/Temporal once volume justifies it. Redis is fine for a baseline, not for guarantees.

**Storage.** Replace the shared volume with S3 or GCS: inputs via presigned URLs or a download step into the work dir, and outputs uploaded with the manifest written last. Upload the manifest only after all segments succeed, so a partial package is never visible.

**Hardware encoding.** For high throughput, swap `libx264` for `h264_nvenc` (NVIDIA), `h264_qsv` (Intel), or `h264_vaapi` (Linux GPUs), and add `-hwaccel cuda` or the equivalent for decode. Quality per bit is lower than x264 `medium`, so budget extra bitrate or accept a quality tradeoff.

**Tuning.** Keep `-preset medium` for quality-sensitive VOD and move to `veryfast` for cost-sensitive bulk work. Set `FFMPEG_TIMEOUT_S` relative to your longest expected input, scaled by how fast your hardware transcodes it.

**Codec and format edge cases.**
- HDR sources (PQ/HLG, BT.2020) render washed-out or wrong colors without tonemapping. Detect them with `ffprobe` color metadata and add a `zscale`/`tonemap` filter chain.
- Variable frame rate sources can cause sync drift. Add `-fps_mode cfr -r <fps>` for those.
- Multi-audio and subtitle tracks are currently ignored. Map them explicitly if your product needs them.
- For AV1, HEVC, or DASH/CMAF output, change the codec and container and add the matching manifest generator.

**Observability.** Export queue depth, job duration per rung, ffmpeg exit codes, and dead-letter count as metrics. Alert on dead-letter growth and on queue age, not just queue length.

**Security.** Never pass user-supplied filenames into shell commands. This code uses list-form `subprocess` calls throughout, so it is safe. Also run ffmpeg with resource limits (cgroups or container limits) because malformed media can consume unbounded memory.

**Smoke test.** Before trusting the pipeline, run it against a short clip and verify with `ffprobe` and playback that you get four renditions, correct aspect ratios, aligned keyframes across renditions, and correct playback of a rotated phone-style input. The rotation and keyframe alignment checks are the ones most often missed.

### `baseline_off` (1239 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
build a video transcoding pipeline
```
**Exact response received:**
# Video Transcoding Pipeline

This is a self-contained Python pipeline with no third-party packages. You drop a video into an `inbox/` folder, and it produces an HLS adaptive-bitrate ladder (1080p down to 360p, H.264/AAC), a master playlist, and a thumbnail. It handles crash recovery, retries, and atomic publishing.

## Prerequisites

```bash
# Fedora (ffmpeg needs RPM Fusion)
sudo dnf install ffmpeg
# Debian/Ubuntu
sudo apt install ffmpeg
ffmpeg -version && ffprobe -version
```

## `transcoder.py`

```python
#!/usr/bin/env python3
"""
transcoder.py - file-drop video transcoding pipeline.

Drop videos into <root>/inbox. Each is transcoded to an HLS adaptive-bitrate
ladder (H.264 + AAC) plus a thumbnail, and published to <root>/output/<name>/.

Requires: Python 3.9+, ffmpeg and ffprobe on PATH.
Usage:    python3 transcoder.py /srv/media --workers 2
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

# (height, video kbps, audio kbps)
LADDER = [(1080, 5000, 192), (720, 2800, 128), (480, 1400, 128), (360, 800, 96)]
SEGMENT_SECONDS = 6
MAX_ATTEMPTS = 3
FFMPEG_TIMEOUT_S = 6 * 3600
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}

log = logging.getLogger("transcoder")


# ---------- helpers ----------

def run(cmd: list[str], timeout: int) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed ({proc.returncode}): {proc.stderr[-2000:]}")


def probe(src: Path) -> dict:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(src)],
        capture_output=True, text=True, timeout=120,
    )
    if proc.returncode != 0:
        raise ValueError(f"ffprobe failed: {proc.stderr.strip()}")
    info = json.loads(proc.stdout)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if video is None:
        raise ValueError("no video stream")
    return {
        "width": int(video["width"]),
        "height": int(video["height"]),
        "duration": float(info["format"].get("duration") or 0),
        "has_audio": any(s["codec_type"] == "audio" for s in info["streams"]),
    }


# ---------- encoding ----------

@dataclass
class Rung:
    name: str
    width: int
    height: int
    vkbps: int
    akbps: int


def make_ladder(info: dict) -> list[Rung]:
    src_w, src_h = info["width"], info["height"]
    rungs = []
    for h, vk, ak in LADDER:
        if h <= src_h:  # never upscale
            w = round(src_w * h / src_h / 2) * 2
            rungs.append(Rung(f"{h}p", w, h, vk, ak))
    if not rungs:  # source is smaller than the lowest rung
        h = src_h - src_h % 2
        rungs.append(Rung(f"{h}p", src_w - src_w % 2, h, 800, 96))
    return rungs


def encode_rung(src: Path, outdir: Path, r: Rung, has_audio: bool) -> None:
    rdir = outdir / r.name
    rdir.mkdir(parents=True)
    cmd = [
        "ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-map", "0:v:0", "-vf", f"scale=-2:{r.height}",
        "-c:v", "libx264", "-preset", "medium", "-profile:v", "high",
        "-b:v", f"{r.vkbps}k", "-maxrate", f"{int(r.vkbps * 1.07)}k",
        "-bufsize", f"{r.vkbps * 2}k",
        # Force keyframes at segment boundaries so HLS segments align across renditions
        "-force_key_frames", f"expr:gte(t,n_forced*{SEGMENT_SECONDS})",
        "-sc_threshold", "0",
    ]
    if has_audio:
        cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", f"{r.akbps}k", "-ac", "2"]
    cmd += [
        "-f", "hls", "-hls_time", str(SEGMENT_SECONDS),
        "-hls_playlist_type", "vod",
        "-hls_segment_filename", str(rdir / "seg_%05d.ts"),
        str(rdir / "index.m3u8"),
    ]
    run(cmd, FFMPEG_TIMEOUT_S)


def write_master(outdir: Path, rungs: list[Rung], has_audio: bool) -> None:
    codecs = "avc1.640028" + (",mp4a.40.2" if has_audio else "")
    lines = ["#EXTM3U", "#EXT-X-VERSION:3"]
    for r in rungs:
        bw = (r.vkbps + r.akbps) * 1000
        lines.append(f'#EXT-X-STREAM-INF:BANDWIDTH={bw},RESOLUTION={r.width}x{r.height},CODECS="{codecs}"')
        lines.append(f"{r.name}/index.m3u8")
    (outdir / "master.m3u8").write_text("\n".join(lines) + "\n")


def make_thumbnail(src: Path, outdir: Path, duration: float) -> None:
    t = min(3.0, duration / 2) if duration else 0.0
    run(["ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
         "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
         "-vf", "scale=640:-2", str(outdir / "thumb.jpg")], 300)


def transcode(src: Path, output_root: Path) -> Path:
    info = probe(src)
    final = output_root / src.stem
    staging = output_root / f".staging-{src.stem}"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        rungs = make_ladder(info)
        for r in rungs:
            encode_rung(src, staging, r, info["has_audio"])
        write_master(staging, rungs, info["has_audio"])
        make_thumbnail(src, staging, info["duration"])
        # Publish: staging and final live on the same filesystem, so rename is atomic
        shutil.rmtree(final, ignore_errors=True)
        staging.rename(final)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return final


# ---------- job orchestration ----------

def process(path: Path, root: Path) -> None:
    error = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            transcode(path, root / "output")
            log.info("done: %s", path.name)
            shutil.move(str(path), str(root / "done" / path.name))
            return
        except ValueError as e:  # bad input: retrying won't help
            error = str(e)
            break
        except Exception:
            error = traceback.format_exc()
            log.warning("attempt %d/%d failed: %s", attempt, MAX_ATTEMPTS, path.name)
            if attempt < MAX_ATTEMPTS:
                time.sleep(10 * 2 ** attempt)
    log.error("failed: %s", path.name)
    shutil.move(str(path), str(root / "failed" / path.name))
    (root / "failed" / f"{path.name}.error.txt").write_text(error)


def is_stable(p: Path, wait: float = 3.0) -> bool:
    """True if the file's size hasn't changed over `wait` seconds (i.e. copy finished)."""
    s1 = p.stat().st_size
    time.sleep(wait)
    return p.exists() and p.stat().st_size == s1


def recover_orphans(root: Path) -> None:
    """Jobs left in processing/ by a crash go back to inbox/ for retry."""
    for p in (root / "processing").iterdir():
        log.info("recovering interrupted job: %s", p.name)
        shutil.move(str(p), str(root / "inbox" / p.name))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", type=Path, help="pipeline root directory")
    ap.add_argument("--workers", type=int, default=2, help="concurrent transcodes")
    ap.add_argument("--poll", type=float, default=5.0, help="inbox poll interval (s)")
    ap.add_argument("--once", action="store_true", help="process current inbox and exit")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    root = args.root.resolve()
    for d in ("inbox", "processing", "done", "failed", "output"):
        (root / d).mkdir(parents=True, exist_ok=True)
    recover_orphans(root)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        while True:
            for src in sorted((root / "inbox").iterdir()):
                if not (src.is_file() and src.suffix.lower() in VIDEO_EXTS):
                    continue
                if not is_stable(src):
                    continue  # still being copied
                try:
                    claimed = root / "processing" / src.name
                    os.rename(src, claimed)  # atomic claim; safe with multiple instances
                except FileNotFoundError:
                    continue  # another instance got it
                log.info("queued: %s", src.name)
                pool.submit(process, claimed, root)
            if args.once:
                break
            time.sleep(args.poll)


if __name__ == "__main__":
    main()
```

## Running It

```bash
python3 transcoder.py /srv/media --workers 2
```

In another terminal:

```bash
cp sample.mp4 /srv/media/inbox/
# When it finishes:
ls /srv/media/output/sample/
#  master.m3u8  1080p/  720p/  480p/  360p/  thumb.jpg

# One-shot mode for batch jobs:
python3 transcoder.py /srv/media --once
```

## Testing Playback

```bash
cd /srv/media/output && python3 -m http.server 8000
# Then open the master playlist in an HLS-capable player, e.g.
#   http://localhost:8000/sample/master.m3u8
# For a quick check: ffplay http://localhost:8000/sample/master.m3u8
# Browsers need hls.js (or Safari's native HLS support) to play it.
```

## Design Notes

- **Atomic publishing:** Output is written to `.staging-<name>` and renamed into place, so consumers never see partial output.
- **Atomic claiming:** `os.rename` from `inbox/` to `processing/` means two pipeline instances can't process the same file.
- **Crash recovery:** On startup, anything left in `processing/` is moved back to `inbox/`.
- **Retries:** Encoding failures retry up to 3 times with backoff. Invalid inputs (no video stream, unreadable file) fail immediately and go to `failed/` with an `.error.txt` file.
- **Aligned segments:** Forced keyframes at 6-second boundaries let players switch between renditions cleanly.

## Production Next Steps

- **Hardware encoding:** Swap `libx264` for `h264_nvenc` (NVIDIA), `h264_qsv` (Intel), or `h264_vaapi` (AMD/Intel on Linux). This is often 5–20× faster.
- **CPU sizing:** Each ffmpeg process uses all cores by default. With multiple workers, pass `-threads N` where N ≈ cores ÷ workers to avoid contention.
- **Distributed workers:** Replace the filesystem inbox with a real queue (SQS, Redis, RabbitMQ) and run this worker on multiple hosts.
- **Storage and delivery:** Upload `output/` to S3 or similar and serve through a CDN.
- **Progress and notifications:** Use `ffmpeg -progress pipe:1` for progress reporting, and post to a webhook when jobs finish.
- **Output validation:** Run `probe()` on the final master playlist's variants before publishing.
- **Pin your ffmpeg version** in production so encoder output doesn't drift between deployments.

I haven't executed this code, so run it on a short test clip first. If you tell me your target (self-hosted, cloud, GPU available, or a specific queue), I can adapt the architecture.

---

## `E06_collab_editor` (E_ood_unseen) — `build a collaborative rich text editor`
- **Hook:** `source=ollama`, `skipped=False`, `cues=['REST API', 'CORS policy', 'OAuth 2.0', 'JWT']` (9 tok, 900.71 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — C's pinned versions make it the most likely to run as written, whereas A's unpinned installs likely break (and its provider cleanup is fragile under React StrictMode), and B is rigorous but over-scoped, incomplete, and shaky on read-only enforcement.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 3, "scope_fidelity": 2}, "baseline_off": {"invariant_rigor": 3, "actionability": 5, "scope_fidelity": 4}}`

### `cue_primer_on` (1306 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
[cue-primer] Domain invariants & edge cases: REST API, CORS policy, OAuth 2.0, JWT. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

build a collaborative rich text editor
```
**Exact response received:**
# Building a Collaborative Rich Text Editor

## Recommended stack

| Layer | Choice | Why |
|---|---|---|
| Editor UI | **Tiptap** (on ProseMirror) | Mature rich text model, extensible, first-class Yjs binding |
| Conflict resolution | **Yjs** (CRDT) | Merges concurrent edits without a central transform server, handles offline well |
| Sync transport | **Hocuspocus** (WebSocket server for Yjs) | Auth hooks, persistence hooks, and document-level callbacks out of the box |
| REST API | **Express or Fastify** | Document metadata, permissions, sharing, version history |
| Storage | **Postgres** for metadata, **Yjs binary updates** in a blob or table | Snapshots and update logs are compact and easy to replay |
| Auth | **OAuth 2.0 / OIDC** login, **short-lived JWT** access tokens | Standard identity, stateless verification on the WebSocket and REST sides |

Yjs is preferable to OT for this use case. OT requires a central server to transform every operation, which is much harder to get right. Use OT only if you have a specific reason, such as an existing OT codebase.

## Architecture

```
Browser (Tiptap + Yjs + HocuspocusProvider)
   │  HTTPS: login, doc metadata, permissions   (REST, JWT bearer)
   │  WSS:   Yjs sync + awareness (cursors)     (JWT on handshake)
   ▼
API server (Express)            Sync server (Hocuspocus)
   │                                 │
   └──────────► Postgres ◄───────────┘
               (docs, ACLs, Yjs snapshots/updates)
```

Keep the REST API and the sync server as separate processes that share the same auth and ACL logic. Clients never write document content through REST; content flows only through the CRDT sync channel. REST handles metadata, sharing, and history reads.

## Client (minimal)

```js
import { Editor } from '@tiptap/core'
import StarterKit from '@tiptap/starter-kit'
import Collaboration from '@tiptap/extension-collaboration'
import CollaborationCursor from '@tiptap/extension-collaboration-cursor'
import * as Y from 'yjs'
import { HocuspocusProvider } from '@hocuspocus/provider'

const ydoc = new Y.Doc()

const provider = new HocuspocusProvider({
  url: 'wss://sync.example.com',
  name: docId,                       // document identifier
  document: ydoc,
  token: () => getAccessToken(),     // called on (re)connect, so refresh is picked up
  onAuthenticationFailed: ({ reason }) => redirectToLogin(reason),
})

const editor = new Editor({
  element: document.querySelector('#editor'),
  extensions: [
    StarterKit.configure({ history: false }), // Yjs provides undo/redo
    Collaboration.configure({ document: ydoc }),
    CollaborationCursor.configure({
      provider,
      user: { name: currentUser.name, color: currentUser.color },
    }),
  ],
})
```

## Server (minimal)

```js
import { Server } from '@hocuspocus/server'
import { Database } from '@hocuspocus/extension-database'
import * as jose from 'jose'

const JWKS = jose.createRemoteJWKSet(new URL(process.env.OIDC_JWKS_URL))

async function canAccess(userId, docId, mode) {
  // Query your ACL table. mode: 'read' | 'write'
  return acl.check(userId, docId, mode)
}

const server = Server.configure({
  port: 1234,
  async onAuthenticate({ token, documentName, requestHeaders }) {
    const { payload } = await jose.jwtVerify(token, JWKS, {
      issuer: process.env.JWT_ISS,
      audience: 'collab-sync',
      algorithms: ['RS256'],
    })
    const mode = (await canAccess(payload.sub, documentName, 'write')) ? 'write'
               : (await canAccess(payload.sub, documentName, 'read'))  ? 'read'
               : null
    if (!mode) throw new Error('forbidden')
    // Returned context is available to all later hooks; enforce read-only server-side.
    return { userId: payload.sub, mode, exp: payload.exp }
  },
  extensions: [
    new Database({
      fetch: async ({ documentName }) => loadYjsState(documentName),  // Uint8Array | null
      store: async ({ documentName, state }) => saveYjsState(documentName, state),
    }),
  ],
})

server.listen()
```

Enforce read-only on the server, not just in the UI. In Hocuspocus, reject or drop incoming updates from connections whose `context.mode !== 'write'`, for example with an `onChange` or `beforeHandleMessage` hook.

## REST API (minimal)

```
POST   /v1/documents                 create (returns id, ETag)
GET    /v1/documents/:id             metadata + current revision
PATCH  /v1/documents/:id             title, settings   (If-Match required)
DELETE /v1/documents/:id             soft delete
GET    /v1/documents/:id/permissions
PUT    /v1/documents/:id/permissions/:userId   { role: "reader" | "editor" }
DELETE /v1/documents/:id/permissions/:userId
GET    /v1/documents/:id/snapshots   paginated history (cursor-based)
GET    /v1/documents/:id/export?format=html|markdown|docx
```

Use cursor pagination for lists and history. Require `If-Match` on metadata updates so concurrent title or permission changes fail with `412` instead of silently overwriting each other.

```js
import cors from 'cors'
app.use(cors({
  origin: (origin, cb) => cb(null, ALLOWED_ORIGINS.includes(origin)),
  credentials: true,            // only if you use cookies; for bearer tokens you can drop this
  allowedHeaders: ['Authorization', 'Content-Type', 'If-Match'],
  exposedHeaders: ['ETag'],     // browsers hide ETag unless exposed
  maxAge: 600,                  // cache preflight for 10 minutes
}))
```

## Auth

- **Login:** OAuth 2.0 Authorization Code flow with PKCE. Do not use the implicit flow.
- **Access tokens:** JWT, RS256 or ES256, 5 to 15 minute lifetime, with `iss`, `aud`, `sub`, `exp`. Validate all of them on every request.
- **Refresh:** Store refresh tokens in an httpOnly, Secure, SameSite cookie, or use rotating refresh tokens with reuse detection.
- **WebSocket auth:** Send the JWT in the first Hocuspocus auth message, not in the URL. URLs end up in logs and proxies.

## Edge cases and invariants

1. **Token expiry during a long WebSocket session.** The socket stays open past `exp`. Either close it when `exp` passes and let the provider reconnect with a refreshed token (the `token` function handles this), or re-authenticate periodically.
2. **Revoked access mid-session.** When a user is removed from a document's ACL, close their open connections for that document immediately. Don't wait for the token to expire. Publish a revocation event from the API to the sync server.
3. **Concurrent permission downgrades.** If a user goes from editor to reader while typing, drop their writes server-side. Don't rely on the client to stop sending.
4. **Offline edits.** Yjs merges offline edits on reconnect automatically, but you should persist the local Yjs state (for example in IndexedDB via `y-indexeddb`) so a page reload doesn't lose unsynced changes.
5. **Duplicate or replayed updates.** Yjs updates are idempotent, so duplicates are safe. Don't add application-level dedupe that could drop legitimate updates.
6. **Unbounded update logs.** Each keystroke adds an update. Compact periodically by merging updates into a snapshot (`Y.mergeUpdates`) and deleting the old rows, in a transaction. Otherwise load times grow without limit.
7. **Max document size.** Enforce a cap on the encoded state size, on the number of connections per document, and on update message size. Reject oversize updates with a clear close code.
8. **HTML injection.** Pasted or imported content must pass through a sanitizer (Tiptap's schema handles most of this, but check `paste` and import paths). Export to HTML must sanitize again. Store rich text as the Yjs/ProseMirror document, not raw HTML.
9. **Clock skew.** Don't use client timestamps for ordering. Yjs ordering is logical, so use server time only for audit and display.
10. **Awareness leaks.** Cursor and presence data exposes names and positions to everyone in the room. Only broadcast awareness to users who have read access, and strip fields you don't want shared.
11. **Stale ETags.** A `412` on `PATCH` must return the current representation so the client can merge or retry.
12. **Rate limits.** Limit connection attempts per user and per IP on the WebSocket endpoint, and limit REST writes separately. Document content can't be rate limited the same way, so cap update frequency per connection.
13. **Origin checks on the WebSocket.** Browsers don't apply CORS to WebSockets. Check the `Origin` header yourself in `onConnect` or before auth, or any site can open a socket with a victim's token.
14. **Undo across peers.** Use `Y.UndoManager` scoped to the local user's origin, so one person's undo doesn't revert another's edits.

## Phased plan

1. **Single-user editor.** Tiptap, save and load a JSON document through REST. This validates the data model.
2. **Add Yjs and a sync server locally.** Two browser tabs should converge. Persist with the Database extension.
3. **Add auth.** OAuth login, JWT validation on the socket and REST, and an ACL table with read and write roles.
4. **Harden.** Snapshot compaction, size limits, revocation, origin checks, and rate limiting.
5. **Features.** Presence and cursors, comments (anchor them with `Y.RelativePosition`), version history, and export.

Start with step 2 before any product work. Most of the hard problems in collaborative editing show up in sync and persistence, and they're easier to debug before auth and the REST layer are involved.

### `expert_persona` (1096 words, invariants=5/5, missed=[])
**Exact prompt sent:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

build a collaborative rich text editor
```
**Exact response received:**
# Building a Collaborative Rich Text Editor

I recommend this stack:

- **Editor:** Tiptap (built on ProseMirror), which provides the rich text model, toolbar hooks, and extensions.
- **Sync:** Yjs, a CRDT that merges concurrent edits without a central arbiter. Tiptap's Collaboration extension binds it to the editor.
- **Transport:** a WebSocket server running `y-websocket`, which handles rooms, awareness (cursors and presence), and sync.
- **Persistence:** the server saves each document's Yjs state to disk. Swap in a database later.

Avoid writing your own OT or CRDT. Correct merge semantics for rich text are very hard, and this stack has been battle-tested in production.

## Project layout

```
collab-editor/
├── server/
│   ├── package.json
│   └── server.js
└── client/          # Vite + React
    ├── package.json
    └── src/
        ├── App.jsx
        └── Editor.jsx
```

## 1. Server (`server/server.js`)

```bash
cd server && npm init -y && npm pkg set type=module
npm i yjs y-websocket ws
```

```js
// server/server.js
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import { WebSocketServer } from 'ws';
import * as Y from 'yjs';
import { setupWSConnection, setPersistence } from 'y-websocket/bin/utils';

const PORT = process.env.PORT ?? 1234;
const DATA_DIR = path.resolve('data');
await fs.mkdir(DATA_DIR, { recursive: true });

const fileFor = (room) => path.join(DATA_DIR, encodeURIComponent(room) + '.bin');
const saveTimers = new Map();

async function save(room, ydoc) {
  await fs.writeFile(fileFor(room), Y.encodeStateAsUpdate(ydoc));
}

// Load on first connection, debounce-save on every change, flush on last disconnect.
setPersistence({
  bindState: async (room, ydoc) => {
    try {
      Y.applyUpdate(ydoc, new Uint8Array(await fs.readFile(fileFor(room))));
    } catch { /* new document */ }

    ydoc.on('update', () => {
      clearTimeout(saveTimers.get(room));
      saveTimers.set(room, setTimeout(() => save(room, ydoc), 1000));
    });
  },
  writeState: async (room, ydoc) => save(room, ydoc),
});

const server = http.createServer((_req, res) => {
  res.writeHead(200, { 'Content-Type': 'text/plain' });
  res.end('ok');
});

const wss = new WebSocketServer({ noServer: true });

server.on('upgrade', (req, socket, head) => {
  // Authenticate here before upgrading. Example: validate a token from the query string.
  const token = new URL(req.url, 'http://x').searchParams.get('token');
  if (!isAuthorized(token)) {
    socket.write('HTTP/1.1 401 Unauthorized\r\n\r\n');
    socket.destroy();
    return;
  }
  wss.handleUpgrade(req, socket, head, (ws) => setupWSConnection(ws, req, { gc: true }));
});

function isAuthorized(token) {
  return token === process.env.DEV_TOKEN; // replace with real auth (JWT, session, ACL per room)
}

server.listen(PORT, () => console.log(`Collab server on :${PORT}`));
```

Run it with `DEV_TOKEN=devtoken node server.js`.

## 2. Client

```bash
npm create vite@latest client -- --template react
cd client
npm i @tiptap/react @tiptap/pm @tiptap/starter-kit \
      @tiptap/extension-collaboration @tiptap/extension-collaboration-cursor \
      yjs y-websocket
```

### `src/Editor.jsx`

```jsx
import { useEffect, useMemo } from 'react';
import { useEditor, EditorContent } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Collaboration from '@tiptap/extension-collaboration';
import CollaborationCursor from '@tiptap/extension-collaboration-cursor';
import * as Y from 'yjs';
import { WebsocketProvider } from 'y-websocket';

const WS_URL = import.meta.env.VITE_WS_URL ?? 'ws://localhost:1234';
const TOKEN = import.meta.env.VITE_TOKEN ?? 'devtoken';

export default function Editor({ roomId, user }) {
  // One Y.Doc and provider per room. Recreate only when the room changes.
  const { ydoc, provider } = useMemo(() => {
    const ydoc = new Y.Doc();
    const provider = new WebsocketProvider(WS_URL, roomId, ydoc, {
      params: { token: TOKEN },
    });
    return { ydoc, provider };
  }, [roomId]);

  useEffect(() => {
    return () => {
      provider.destroy();
      ydoc.destroy();
    };
  }, [ydoc, provider]);

  const editor = useEditor(
    {
      extensions: [
        // Yjs supplies undo/redo, so disable ProseMirror's history.
        StarterKit.configure({ history: false }),
        Collaboration.configure({ document: ydoc }),
        CollaborationCursor.configure({ provider, user }),
      ],
      immediatelyRender: false, // avoids SSR hydration warnings
    },
    [ydoc, provider],
  );

  if (!editor) return null;

  return (
    <div>
      <Toolbar editor={editor} />
      <EditorContent editor={editor} className="prose" />
    </div>
  );
}

function Toolbar({ editor }) {
  const btn = (label, action, active) => (
    <button
      key={label}
      onClick={action}
      style={{ fontWeight: active ? 'bold' : 'normal' }}
    >
      {label}
    </button>
  );
  return (
    <div style={{ display: 'flex', gap: 6, marginBottom: 8 }}>
      {btn('B', () => editor.chain().focus().toggleBold().run(), editor.isActive('bold'))}
      {btn('I', () => editor.chain().focus().toggleItalic().run(), editor.isActive('italic'))}
      {btn('H1', () => editor.chain().focus().toggleHeading({ level: 1 }).run(), editor.isActive('heading', { level: 1 }))}
      {btn('• List', () => editor.chain().focus().toggleBulletList().run(), editor.isActive('bulletList'))}
      {btn('↶', () => editor.chain().focus().undo().run())}
      {btn('↷', () => editor.chain().focus().redo().run())}
    </div>
  );
}
```

### `src/App.jsx`

```jsx
import { useState } from 'react';
import Editor from './Editor';

const colors = ['#e11d48', '#2563eb', '#16a34a', '#9333ea', '#ea580c'];

export default function App() {
  const [name] = useState(() => `User ${Math.floor(Math.random() * 1000)}`);
  const [color] = useState(() => colors[Math.floor(Math.random() * colors.length)]);
  const roomId = new URLSearchParams(location.search).get('room') ?? 'demo';

  return (
    <main style={{ maxWidth: 800, margin: '2rem auto' }}>
      <h2>Room: {roomId}</h2>
      <Editor roomId={roomId} user={{ name, color }} />
    </main>
  );
}
```

Run `npm run dev`, then open `http://localhost:5173/?room=demo` in two windows. Edits, selections, and remote cursors should sync in real time.

## 3. Production checklist

1. **Auth and authorization.** Replace the shared token with per-user tokens checked against room ACLs, both at the WebSocket upgrade and, ideally, on every update. Never trust the client's `user` object.
2. **Persistence.** Flat files are fine for development. In production, store Yjs updates in Postgres or S3 and compact them periodically with `Y.mergeUpdates` plus a snapshot. For real-time and durable writes, consider `y-redis` or Hocuspocus, which provide a server framework with database and Redis extensions.
3. **Horizontal scaling.** A single `y-websocket` process holds each room in memory. To run multiple instances, route each room to one node (sticky routing by room ID) or use a pub/sub backend such as Redis.
4. **Offline support.** Add `y-indexeddb` on the client so edits made offline persist locally and merge on reconnect.
5. **Sanitization.** Constrain the schema in StarterKit and sanitize pasted HTML with Tiptap's paste rules. Do not render stored HTML without sanitizing it.
6. **Garbage collection and size limits.** Yjs tombstones grow over time. Enable `gc`, monitor document size, and cap updates per document.
7. **Testing.** Test concurrent edits with two Playwright browser contexts editing the same room, and assert convergence on the final document JSON.
8. **Duplicate Yjs instances.** Keep a single `yjs` version across packages. Multiple copies cause "Yjs was already imported" errors and silent sync failures.

## 4. Extending the editor

- **Comments and suggestions:** store marks or a separate `Y.Map` keyed by anchor IDs. Tiptap has community extensions for comment threads.
- **Images and embeds:** upload to object storage and store only URLs in the document.
- **Version history:** save periodic snapshots with `Y.encodeStateAsUpdate` and diff them with `Y.snapshot` / `Y.createDocFromSnapshot`.
- **Shortcut:** if you need this in production quickly and don't want to operate the infrastructure, Tiptap Cloud provides the same client API with a hosted sync backend.

If you tell me your backend language, hosting target, or whether you need a specific feature (such as comments or offline mode), I can give you a more detailed design for that part.

### `baseline_off` (1045 words, invariants=4/5, missed=['snapshot compaction'])
**Exact prompt sent:**
```text
build a collaborative rich text editor
```
**Exact response received:**
Here's a working collaborative rich text editor built on **Tiptap** (ProseMirror), **Yjs** (CRDT sync), and a **y-websocket** server. Multiple users can edit the same document at once, see each other's cursors, and their edits merge automatically without conflicts.

## Project structure

```
collab-editor/
├── package.json
├── server.js          # WebSocket sync server
├── index.html
├── main.js            # Editor client
└── style.css
```

## 1. `package.json`

```json
{
  "name": "collab-editor",
  "private": true,
  "type": "module",
  "scripts": {
    "server": "node server.js",
    "dev": "vite",
    "build": "vite build"
  },
  "dependencies": {
    "@tiptap/core": "^2.11.0",
    "@tiptap/pm": "^2.11.0",
    "@tiptap/starter-kit": "^2.11.0",
    "@tiptap/extension-underline": "^2.11.0",
    "@tiptap/extension-collaboration": "^2.11.0",
    "@tiptap/extension-collaboration-cursor": "^2.11.0",
    "yjs": "^13.6.0",
    "y-websocket": "^2.1.0",
    "ws": "^8.18.0"
  },
  "devDependencies": {
    "vite": "^5.4.0"
  }
}
```

## 2. `server.js`

```js
import { WebSocketServer } from 'ws';
import { setupWSConnection } from 'y-websocket/bin/utils';

const PORT = process.env.PORT || 1234;
const wss = new WebSocketServer({ port: PORT });

// Each URL path (e.g. ws://host:1234/my-room) is a separate Yjs document.
wss.on('connection', (ws, req) => setupWSConnection(ws, req));

console.log(`Collab sync server listening on ws://localhost:${PORT}`);
```

## 3. `index.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <title>Collaborative Editor</title>
  </head>
  <body>
    <header>
      <h1>Collaborative Editor</h1>
      <span id="status">connecting…</span>
    </header>

    <div id="toolbar">
      <button data-cmd="undo" title="Undo">↶</button>
      <button data-cmd="redo" title="Redo">↷</button>
      <span class="sep"></span>
      <button data-cmd="bold"><b>B</b></button>
      <button data-cmd="italic"><i>I</i></button>
      <button data-cmd="underline"><u>U</u></button>
      <button data-cmd="strike"><s>S</s></button>
      <button data-cmd="code">{ }</button>
      <span class="sep"></span>
      <button data-cmd="h1">H1</button>
      <button data-cmd="h2">H2</button>
      <button data-cmd="bullet">• List</button>
      <button data-cmd="ordered">1. List</button>
      <button data-cmd="codeBlock">Code block</button>
    </div>

    <div id="editor"></div>
    <script type="module" src="/main.js"></script>
  </body>
</html>
```

## 4. `main.js`

```js
import './style.css';
import * as Y from 'yjs';
import { WebsocketProvider } from 'y-websocket';
import { Editor } from '@tiptap/core';
import StarterKit from '@tiptap/starter-kit';
import Underline from '@tiptap/extension-underline';
import Collaboration from '@tiptap/extension-collaboration';
import CollaborationCursor from '@tiptap/extension-collaboration-cursor';

// ---- Identity & room ----------------------------------------------------
const params = new URLSearchParams(location.search);
const room = params.get('room') || 'default';

const randomColor = () =>
  '#' + Math.floor(Math.random() * 0xffffff).toString(16).padStart(6, '0');

let userName = localStorage.getItem('collab-name');
if (!userName) {
  userName = prompt('Your name?') || `Guest ${Math.floor(Math.random() * 1000)}`;
  localStorage.setItem('collab-name', userName);
}
const user = { name: userName, color: localStorage.getItem('collab-color') || randomColor() };
localStorage.setItem('collab-color', user.color);

// ---- Shared document + network provider ---------------------------------
const ydoc = new Y.Doc();
const provider = new WebsocketProvider('ws://localhost:1234', room, ydoc);

const statusEl = document.querySelector('#status');
provider.on('status', ({ status }) => {
  statusEl.textContent = status === 'connected' ? `connected · room "${room}"` : status;
});

function updatePresence() {
  const count = provider.awareness.getStates().size;
  statusEl.textContent = `${provider.wsconnected ? 'connected' : 'offline'} · ${count} online · room "${room}"`;
}
provider.awareness.on('change', updatePresence);
provider.on('status', updatePresence);

// ---- Editor ----------------------------------------------------------------
const editor = new Editor({
  element: document.querySelector('#editor'),
  extensions: [
    // Yjs handles undo/redo, so disable ProseMirror's local history.
    StarterKit.configure({ history: false }),
    Underline,
    Collaboration.configure({ document: ydoc }),
    CollaborationCursor.configure({ provider, user }),
  ],
});

// ---- Toolbar ---------------------------------------------------------------
const commands = {
  undo:     c => c.undo(),
  redo:     c => c.redo(),
  bold:     c => c.toggleBold(),
  italic:   c => c.toggleItalic(),
  underline:c => c.toggleUnderline(),
  strike:   c => c.toggleStrike(),
  code:     c => c.toggleCode(),
  h1:       c => c.toggleHeading({ level: 1 }),
  h2:       c => c.toggleHeading({ level: 2 }),
  bullet:   c => c.toggleBulletList(),
  ordered:  c => c.toggleOrderedList(),
  codeBlock:c => c.toggleCodeBlock(),
};

document.querySelectorAll('#toolbar button').forEach(btn => {
  btn.addEventListener('mousedown', e => e.preventDefault()); // keep focus in editor
  btn.addEventListener('click', () => commands[btn.dataset.cmd](editor.chain().focus()).run());
});

// Expose for debugging in the console
window.editor = editor;
```

## 5. `style.css`

```css
body {
  font-family: system-ui, sans-serif;
  max-width: 840px;
  margin: 2rem auto;
  padding: 0 1rem;
  color: #222;
}
header { display: flex; justify-content: space-between; align-items: baseline; }
header h1 { font-size: 1.4rem; margin: 0; }
#status { font-size: 0.85rem; color: #666; }

#toolbar {
  display: flex; flex-wrap: wrap; gap: 4px; align-items: center;
  padding: 6px; margin: 1rem 0 0;
  border: 1px solid #ddd; border-bottom: none; border-radius: 6px 6px 0 0;
  background: #fafafa;
}
#toolbar button {
  border: 1px solid transparent; background: none; padding: 4px 8px;
  border-radius: 4px; cursor: pointer; font-size: 0.9rem;
}
#toolbar button:hover { background: #eee; border-color: #ccc; }
#toolbar .sep { width: 1px; height: 20px; background: #ddd; margin: 0 6px; }

#editor {
  border: 1px solid #ddd; border-radius: 0 0 6px 6px;
  min-height: 400px; padding: 1rem 1.25rem;
}
.ProseMirror { outline: none; min-height: 370px; }
.ProseMirror p { margin: 0.4em 0; }
.ProseMirror h1 { font-size: 1.8rem; }
.ProseMirror h2 { font-size: 1.4rem; }
.ProseMirror pre {
  background: #f4f4f4; padding: 0.6em 0.8em; border-radius: 4px;
  font-family: ui-monospace, monospace;
}
.ProseMirror code { background: #f4f4f4; padding: 0.1em 0.3em; border-radius: 3px; }
.ProseMirror blockquote { border-left: 3px solid #ccc; margin-left: 0; padding-left: 1em; color: #555; }

/* Remote cursors and selections from CollaborationCursor */
.collaboration-cursor__caret {
  position: relative; border-left: 1px solid; border-right: 1px solid;
  margin-left: -1px; margin-right: -1px; word-break: normal; pointer-events: none;
}
.collaboration-cursor__label {
  position: absolute; top: -1.4em; left: -1px; font-size: 11px; font-weight: 600;
  color: #fff; padding: 0 4px; border-radius: 3px 3px 3px 0;
  white-space: nowrap; user-select: none;
}
```

## Running it

```bash
npm install
npm run server      # terminal 1: sync server on :1234
npm run dev         # terminal 2: client on :5173
```

Open `http://localhost:5173/?room=demo` in two or more browser windows (use a private window for a second identity). Type in one and it appears in the others, with labeled colored cursors. Documents with the same `room` value share state.

## How it works

- **Yjs** stores the document as a CRDT. Each edit becomes an operation that commutes with concurrent operations, so edits merge without a central lock or operational transform logic.
- **Tiptap's Collaboration extension** binds the ProseMirror document to a Yjs `XmlFragment`, so rich formatting (marks, headings, lists) syncs as structured data, not HTML strings.
- **y-websocket** relays updates between clients and holds the in-memory doc for each room. **Awareness** carries presence data (names, cursor positions) without persisting it.

## Production next steps

1. **Persistence.** The server currently forgets documents when it restarts. Add `y-leveldb` or store the update blob in Postgres/S3 via `setPersistence` from `y-websocket/bin/utils`.
2. **Auth.** Verify a token in the WebSocket upgrade handler (`wss.on('connection', ...)` / `server.on('upgrade', ...)`) and check room permissions before calling `setupWSConnection`.
3. **Scaling.** Multiple server instances need a shared pub/sub layer (Redis) or a sticky-routing setup. Hocuspocus (`@hocuspocus/server`) is a production-grade alternative that includes these features.
4. **Rich text support.** For tables, images, or mentions, add the matching Tiptap extensions. Those extensions work with Collaboration unchanged.
5. **Alternatives.** If you'd rather not run infrastructure, Liveblocks and Tiptap Cloud provide managed sync. Lexical with `@lexical/yjs` is another strong option if you prefer Meta's editor framework.

---
