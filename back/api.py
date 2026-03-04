from fastapi import Body, FastAPI, HTTPException, Depends, UploadFile, File,Form,Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import logging
from auth import create_access_token, create_refresh_token, get_current_user
from pathlib import Path
from db import SQLiteDatabase
import uuid
from passlib.context import CryptContext
import base64
from jose import jwt, JWTError
from auth import SECRET_KEY, ALGORITHM
from encryption import encrypt_data, decrypt_data
#  logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# pass hashing
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

DBNAME = "todo"
db = SQLiteDatabase(DBNAME)
app = FastAPI(
    title="ToDo API",
    description="ToDo API service",
    version="1.0.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health", status_code=200)
async def health_check():
    return {"status": "healthy"}

@app.post("/auth/refresh")
async def refresh_token(refresh_token: str = Form(...)):

    try:
        payload = jwt.decode(
            refresh_token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")

        user_id = payload["sub"]

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    new_access_token = create_access_token(user_id)

    return {
        "access_token": new_access_token,
        "token_type": "bearer"
    }

@app.post("/auth/signup")
async def signup(username: str = Form(...), password: str = Form(...)):

    # Check if username already exists
    existing_user = db.execute(
        "SELECT uuid FROM users WHERE username = ?",
        (username,)
    ).fetchone()

    if existing_user:
        raise HTTPException(status_code=400, detail="Username already exists")

    user_uuid = str(uuid.uuid4())
    password_hash = pwd_context.hash(password)

    query = """
        INSERT INTO users (uuid, username, password_hash)
        VALUES (?, ?, ?)
    """
    db.execute(query, (user_uuid, username, password_hash))

    return {
        "uuid": user_uuid,
        "username": username,
        "status": "created"
    }

@app.post("/auth/login")
async def login(username: str = Form(...), password: str = Form(...)):

    result = db.execute(
        "SELECT uuid, password_hash FROM users WHERE username = ?",
        (username,)
    ).fetchone()

    if not result or not pwd_context.verify(password, result["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(result["uuid"])
    refresh_token = create_refresh_token(result["uuid"])

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "username": username,
        "password_hash": result["password_hash"],
        "token_type": "bearer"
    }

@app.get("/tasks")
async def get_tasks(
    fernet_key: str,
    current_user = Depends(get_current_user)
):
    user_uuid = current_user["sub"]

    tasks = db.execute("""
        SELECT uuid, task_title, task_description, completed,
               task_media IS NOT NULL as has_media, media_type, media_name
        FROM tasks
        WHERE user_uuid = ?
        ORDER BY first_seen DESC
    """, (user_uuid,)).fetchall()

    decrypted = []

    for t in tasks:
        decrypted.append({
            "uuid": t["uuid"],
            "task_title": decrypt_data(t["task_title"], fernet_key),
            "task_description": decrypt_data(t["task_description"], fernet_key)
                if t["task_description"] else "",
            "completed": t["completed"],
            "has_media": bool(t["has_media"]),
            "media_type": t["media_type"],
            "media_name": t["media_name"],
        })

    return decrypted
    
@app.get("/tasks/{task_uuid}/media")
async def get_task_media(
    task_uuid: str,
    current_user = Depends(get_current_user)
):
    user_uuid = current_user["sub"]

    row = db.execute(
        "SELECT task_media FROM tasks WHERE uuid = ? AND user_uuid = ?",
        (task_uuid, user_uuid)
    ).fetchone()

    if not row or not row["task_media"]:
        raise HTTPException(status_code=404, detail="No media found")

    return Response(content=row["task_media"], media_type="application/octet-stream")

@app.post("/tasks")
async def add_task(
    title: str = Form(...),
    description: str = Form(None),
    fernet_key: str = Form(...),
    media: UploadFile = File(None),
    current_user = Depends(get_current_user)
):
    user_uuid = current_user["sub"]
    task_uuid = str(uuid.uuid4())

    encrypted_title = encrypt_data(title, fernet_key)
    encrypted_description = (
        encrypt_data(description, fernet_key)
        if description else None
    )

    binary_data = await media.read() if media else None
    media_type = media.content_type if media else None
    media_name = media.filename if media else None

    query = """
        INSERT INTO tasks (
            uuid, user_uuid, task_title, task_description,
            task_media, media_type, media_name, completed
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 0)
    """

    db.execute(query, (
        task_uuid, user_uuid,
        encrypted_title, encrypted_description,
        binary_data, media_type, media_name
    ))

    return {"task_uuid": task_uuid, "status": "success"}

@app.patch("/tasks/{task_uuid}")
async def toggle_task(
    task_uuid: str,
    completed: int = Form(...),
    current_user = Depends(get_current_user)
):

    user_uuid = current_user["sub"]

    query = """
        UPDATE tasks 
        SET completed = ?
        WHERE uuid = ? AND user_uuid = ?
    """
    db.execute(query, (completed, task_uuid, user_uuid))
    
    return {"status": "updated"}

@app.delete("/tasks/{task_uuid}")
async def delete_task(
    task_uuid: str,
    current_user = Depends(get_current_user)
):

    user_uuid = current_user["sub"]

    existing = db.execute(
        "SELECT uuid FROM tasks WHERE uuid = ? AND user_uuid = ?",
        (task_uuid, user_uuid)
    ).fetchone()

    if not existing:
        raise HTTPException(
            status_code=404,
            detail="Task not found or does not belong to user"
        )

    db.execute(
        "DELETE FROM tasks WHERE uuid = ? AND user_uuid = ?",
        (task_uuid, user_uuid)
    )

    return {
        "status": "deleted",
        "task_uuid": task_uuid
    }