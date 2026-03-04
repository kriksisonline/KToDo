# K ToDo

A full-stack encrypted to-do app with JWT auth and per-user Fernet encryption.

---

## Stack

**Backend**
- Python / FastAPI
- SQLite via a lightweight custom `SQLiteDatabase` wrapper
- Fernet symmetric encryption (via `cryptography`) for task data at rest
- Argon2 password hashing (via `passlib`)
- JWT access + refresh tokens (via `python-jose`)

**Frontend**
- React (Vite)
- Native `crypto.subtle` for client-side Fernet key derivation
- Served via Nginx

**Infrastructure**
- Docker + Docker Compose

---

## How it works

Each user's tasks are encrypted with a key derived client-side from their username and password hash using SHA-256. The key never leaves the client in plaintext — the server only stores encrypted ciphertext and the Argon2 password hash.

---

## Running

Requires Docker and Docker Compose.

```bash
git clone https://github.com/kriksisonline/KToDo.git
cd KToDo
docker compose up --build
```

Frontend: http://localhost:3000
Backend: http://localhost:8000
API docs: http://localhost:8000/docs

---

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/signup` | Create account |
| POST | `/auth/login` | Login, returns JWT tokens |
| POST | `/auth/refresh` | Refresh access token |
| GET | `/tasks` | Get all tasks (decrypted) |
| POST | `/tasks` | Create task (encrypted) |
| PATCH | `/tasks/{uuid}` | Toggle completed |
| DELETE | `/tasks/{uuid}` | Delete task |
| GET | `/tasks/{uuid}/media` | Fetch task media |
