import hashlib
import hmac
import json
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from threading import Lock

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from backend.limits import BodyLimit
from backend.throttle import attempts, forget, limit, limit_visitor  # noqa: F401
from pydantic import BaseModel, Field, field_validator
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import ConnectionFailure, DuplicateKeyError, PyMongoError

app = FastAPI(title="Titan Documents", version="0.1.0")
origins = os.getenv("APP_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(
    ","
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-Workspace"],
)
app.add_middleware(BodyLimit)
client = None
lock = Lock()
logger = logging.getLogger("titan")
KEEP_RECENT = 20
KEEP_TOTAL = 50


def ensure_indexes(database):
    """Lookups the app makes on every visit. Safe to run on each start."""
    for collection, keys, options in (
        ("documents", [("owner", 1), ("updated", -1)], {}),
        ("document_permissions", [("email", 1)], {}),
        ("document_permissions", [("doc", 1)], {}),
        ("document_revisions", [("doc_id", 1), ("snapshot.revision", -1)], {}),
        ("comments", [("doc", 1)], {}),
        ("folders", [("owner", 1), ("name", 1)], {}),
        ("sessions", [("expires", 1)], {"expireAfterSeconds": 0}),
        ("sessions", [("user", 1)], {}),
    ):
        try:
            database[collection].create_index(keys, **options)
        except ConnectionFailure:
            # Not reachable yet. The next request tries again.
            raise
        except PyMongoError as error:
            logger.warning("Index on %s skipped: %s", collection, error)


def db():
    global client
    name = os.getenv("MONGODB_DATABASE", "akasha_docs")
    if client is None:
        with lock:
            if client is None:
                opened = MongoClient(
                    os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017"),
                    serverSelectionTimeoutMS=5000,
                    tz_aware=True,
                )
                try:
                    ensure_indexes(opened[name])
                except ConnectionFailure:
                    opened.close()
                    raise
                client = opened
    return client[name]


@app.middleware("http")
async def protect(request: Request, call_next):
    from fastapi.responses import JSONResponse

    if request.method in {"POST", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        if request.headers.get("x-workspace") != "editor" or (
            origin and origin not in origins
        ):
            return JSONResponse({"detail": "Request origin rejected"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(PyMongoError)
async def database_failure(request, error):
    from fastapi.responses import JSONResponse

    return JSONResponse(
        {"detail": "Database unavailable. Retry in a moment."}, status_code=503
    )


def now():
    return datetime.now(timezone.utc)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def user(session: str | None = Cookie(None), database=Depends(db)):
    if not session:
        raise HTTPException(401, "Sign in to continue")
    record = database.sessions.find_one(
        {"_id": digest(session or ""), "expires": {"$gt": now()}}
    )
    if not record:
        raise HTTPException(401, "Sign in to continue")
    return record["user"]


class Credentials(BaseModel):
    email: str = Field(
        min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    )
    password: str = Field(min_length=10, max_length=256)


def password_hash(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024
    ).hex()


@app.post("/api/auth/{action}")
def authenticate(
    action: str,
    body: Credentials,
    request: Request,
    response: Response,
    database=Depends(db),
):
    limit_visitor(request, "sign-in", 20)
    email = body.email.strip().lower()
    if action == "register":
        salt = secrets.token_bytes(16)
        try:
            database.users.insert_one(
                {
                    "_id": email,
                    "salt": salt.hex(),
                    "hash": password_hash(body.password, salt),
                }
            )
        except DuplicateKeyError:
            raise HTTPException(409, "Email already registered")
    elif action == "login":
        # Guesses on one account count together, wherever they come from.
        limit("account:" + email, 10)
        row = database.users.find_one({"_id": email})
        candidate = password_hash(
            body.password, bytes.fromhex(row["salt"]) if row else bytes(16)
        )
        if not row or not hmac.compare_digest(candidate, row["hash"]):
            raise HTTPException(401, "Incorrect email or password")
        forget("account:" + email)
    else:
        raise HTTPException(404)
    token = secrets.token_urlsafe(32)
    database.sessions.insert_one(
        {"_id": digest(token), "user": email, "expires": now() + timedelta(days=7)}
    )
    response.set_cookie(
        "session",
        token,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "1") == "1",
        samesite="lax",
        max_age=604800,
        path="/api",
    )
    return {"email": email}


@app.get("/api/me")
def me(email=Depends(user)):
    return {"email": email}


@app.delete("/api/session")
def logout(
    response: Response, session: str | None = Cookie(None), database=Depends(db)
):
    database.sessions.delete_one({"_id": digest(session or "")})
    response.delete_cookie("session", path="/api")
    return {"ok": True}


class PasswordChange(BaseModel):
    current: str = Field(min_length=1, max_length=256)
    new: str = Field(min_length=10, max_length=256)


@app.post("/api/account/password")
def change_password(
    body: PasswordChange,
    session: str | None = Cookie(None),
    email=Depends(user),
    database=Depends(db),
):
    limit("account:" + email, 10)
    row = database.users.find_one({"_id": email})
    if not row or not hmac.compare_digest(
        password_hash(body.current, bytes.fromhex(row["salt"])), row["hash"]
    ):
        raise HTTPException(422, "Your current password is not correct")
    salt = secrets.token_bytes(16)
    database.users.update_one(
        {"_id": email},
        {"$set": {"salt": salt.hex(), "hash": password_hash(body.new, salt)}},
    )
    # Sign out every other device.
    database.sessions.delete_many({"user": email, "_id": {"$ne": digest(session)}})
    forget("account:" + email)
    return {"ok": True}


class Document(BaseModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9-]{1,64}$")
    title: str = Field(min_length=1, max_length=180)
    content: dict
    revision: int = Field(ge=0)
    favorite: bool = False
    deleted: bool = False
    folder: str = Field(default="", max_length=120)
    settings: dict = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def valid_tree(cls, value):
        nodes = [(value, 0)]
        count = 0
        while nodes:
            node, level = nodes.pop()
            count += 1
            if (
                level > 60
                or count > 80000
                or not isinstance(node, dict)
                or not isinstance(node.get("type"), str)
            ):
                raise ValueError("Document exceeds the supported structure")
            if node["type"] == "text" and not isinstance(node.get("text"), str):
                raise ValueError("Invalid text")
            children = node.get("content", [])
            if not isinstance(children, list) or not isinstance(
                node.get("attrs", {}), dict
            ):
                raise ValueError("Invalid node")
            marks = node.get("marks", [])
            if not isinstance(marks, list) or any(
                not isinstance(m, dict) or not isinstance(m.get("type"), str)
                for m in marks
            ):
                raise ValueError("Invalid marks")
            nodes.extend((child, level + 1) for child in children)
        return value


def validated(body):
    data = body.model_dump()
    if data["content"].get("type") != "doc" or not isinstance(
        data["content"].get("content"), list
    ):
        raise HTTPException(422, "Expected a structured editor document")
    if len(json.dumps(data).encode()) > 4_500_000:
        raise HTTPException(413, "Document too large")
    data["updated"] = now().isoformat()
    data["excerpt"] = excerpt(data["content"])
    return data


def excerpt(content, most=220):
    """First words after the title, shown on the document card."""
    blocks = content.get("content") or []
    if blocks and blocks[0].get("type") == "heading":
        blocks = blocks[1:]
    text = ""
    stack = list(reversed(blocks))
    while stack and len(text) < most:
        node = stack.pop()
        if node is None:
            text += "\n"
            continue
        if node.get("type") == "text":
            text += node.get("text", "")
        if node.get("type") in ("paragraph", "heading"):
            stack.append(None)
        stack.extend(reversed(node.get("content") or []))
    return text.strip()[:most]


def trim_history(database, doc_id):
    """Keep the newest saves, then one for every ten minutes, 50 in all."""
    rows = database.document_revisions.find(
        {"doc_id": doc_id}, {"snapshot.updated": 1}
    ).sort("snapshot.revision", -1)
    kept, seen, extra = 0, set(), []
    for index, row in enumerate(rows):
        slot = str(row.get("snapshot", {}).get("updated", row["_id"]))[:15]
        if kept < KEEP_TOTAL and (index < KEEP_RECENT or slot not in seen):
            kept += 1
        else:
            extra.append(row["_id"])
        seen.add(slot)
    if extra:
        database.document_revisions.delete_many({"_id": {"$in": extra}})


@app.get("/api/documents")
def documents(email=Depends(user), database=Depends(db)):
    grants = {
        p["doc"]: p["role"]
        for p in database.document_permissions.find({"email": email})
    }
    rows = list(
        database.documents.find(
            {
                "$or": [
                    {"owner": email},
                    {"_id": {"$in": list(grants)}, "live": True, "deleted": False},
                ]
            },
            {"_id": 0, "crdt": 0, "content": 0},
        ).sort("updated", -1)
    )
    for row in rows:
        if "excerpt" not in row:
            # Saved before cards had previews. Work it out once.
            full = database.documents.find_one({"_id": row["id"]}, {"content": 1})
            row["excerpt"] = excerpt((full or {}).get("content") or {})
            database.documents.update_one(
                {"_id": row["id"]}, {"$set": {"excerpt": row["excerpt"]}}
            )
        row["role"] = "owner" if row["owner"] == email else grants[row["id"]]
    return rows


@app.post("/api/documents", status_code=201)
def create(body: Document, email=Depends(user), database=Depends(db)):
    data = validated(body)
    data.update(owner=email, created=data["updated"], revision=1)
    try:
        database.documents.insert_one({"_id": body.id, **data})
    except DuplicateKeyError:
        raise HTTPException(409, "Document already exists")
    database.audit_logs.insert_one(
        {"user": email, "doc": body.id, "action": "create", "at": now()}
    )
    return data


@app.patch("/api/documents/{doc_id}")
def save(doc_id: str, body: Document, email=Depends(user), database=Depends(db)):
    if doc_id != body.id:
        raise HTTPException(422, "Document ID mismatch")
    old = database.documents.find_one({"_id": doc_id, "owner": email})
    if not old:
        raise HTTPException(404, "Document missing")
    if old.get("live"):
        if (
            body.deleted != old["deleted"]
            or body.favorite != old["favorite"]
            or body.folder != old["folder"]
            or body.title != old["title"]
        ):
            fields = {
                key: getattr(body, key)
                for key in ("deleted", "favorite", "folder", "title")
            }
            row = database.documents.find_one_and_update(
                {"_id": doc_id, "owner": email, "revision": body.revision},
                {"$set": fields, "$inc": {"revision": 1}},
                return_document=ReturnDocument.AFTER,
                projection={"crdt": 0, "_id": 0},
            )
            if row:
                return row
        raise HTTPException(409, "Open the live workspace for shared edits")
    if old["revision"] != body.revision:
        raise HTTPException(409, "A newer revision exists")
    # Archive before the conditional write. Concurrent writers archive the same prior state.
    database.document_revisions.update_one(
        {"_id": f"{doc_id}:{body.revision}"},
        {
            "$setOnInsert": {
                "doc_id": doc_id,
                "snapshot": {k: v for k, v in old.items() if k != "_id"},
            }
        },
        upsert=True,
    )
    data = validated(body)
    if body.folder:
        database.folders.update_one(
            {"owner": email, "name": body.folder},
            {"$setOnInsert": {"created": now()}},
            upsert=True,
        )
    data["revision"] += 1
    result = database.documents.find_one_and_update(
        {
            "_id": doc_id,
            "owner": email,
            "revision": body.revision,
            "live": {"$ne": True},
        },
        {"$set": data},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(409, "A newer revision exists")
    result.pop("_id")
    trim_history(database, doc_id)
    if result["deleted"] != old.get("deleted", False):
        database.audit_logs.insert_one(
            {
                "user": email,
                "doc": doc_id,
                "action": "trash" if result["deleted"] else "restore",
                "at": now(),
            }
        )
    return result


def erase(database, email, doc_ids):
    """Remove documents that are already in the owner's trash, with their history."""
    found = [
        row["_id"]
        for row in database.documents.find(
            {"_id": {"$in": doc_ids}, "owner": email, "deleted": True}, {"_id": 1}
        )
    ]
    if found:
        database.documents.delete_many(
            {"_id": {"$in": found}, "owner": email, "deleted": True}
        )
        database.document_revisions.delete_many({"doc_id": {"$in": found}})
        for name in ("document_permissions", "comments", "collaboration_sessions"):
            database[name].delete_many({"doc": {"$in": found}})
        database.audit_logs.insert_many(
            {"user": email, "doc": doc_id, "action": "delete", "at": now()}
            for doc_id in found
        )
    return len(found)


@app.delete("/api/trash")
def empty_trash(email=Depends(user), database=Depends(db)):
    ids = [
        row["_id"]
        for row in database.documents.find({"owner": email, "deleted": True}, {"_id": 1})
    ]
    return {"deleted": erase(database, email, ids)}


@app.delete("/api/documents/{doc_id}")
def delete_forever(doc_id: str, email=Depends(user), database=Depends(db)):
    if not erase(database, email, [doc_id]):
        raise HTTPException(404, "Move the document to trash first")
    return {"deleted": 1}


@app.get("/api/documents/{doc_id}/versions")
def versions(doc_id: str, email=Depends(user), database=Depends(db)):
    if not database.documents.find_one({"_id": doc_id, "owner": email}):
        raise HTTPException(404)
    return [
        r["snapshot"]
        for r in database.document_revisions.find({"doc_id": doc_id})
        .sort("snapshot.revision", -1)
        .limit(50)
    ]


@app.post("/api/export/docx")
def export_docx(body: Document, request: Request):
    limit_visitor(request, "word-export", 20)
    from backend.export import build_docx

    validated(body)
    try:
        binary = build_docx(body)
    except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        raise HTTPException(422, "Unsupported document structure") from exc
    return Response(
        binary,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


from backend.live import router as live_router

app.include_router(live_router)


@app.post("/api/export/pdf")
def export_pdf(body: Document, email=Depends(user)):
    from backend.pdf_export import pdf_bytes

    limit("pdf-export:" + email, 20)
    validated(body)
    try:
        binary = pdf_bytes(body)
    except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        raise HTTPException(422, "Unsupported document structure") from exc
    return Response(binary, media_type="application/pdf")


class Folder(BaseModel):
    name: str = Field(min_length=1, max_length=120)


@app.get("/api/folders")
def folders(email=Depends(user), database=Depends(db)):
    return list(database.folders.find({"owner": email}, {"_id": 0}))


@app.post("/api/folders")
def create_folder(body: Folder, email=Depends(user), database=Depends(db)):
    database.folders.update_one(
        {"owner": email, "name": body.name},
        {"$setOnInsert": {"created": now()}},
        upsert=True,
    )
    return {"name": body.name}


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: str, email=Depends(user), database=Depends(db)):
    from backend.live import role

    row = database.documents.find_one({"_id": doc_id}, {"crdt": 0})
    permission = role(database, row, email) if row else None
    if not permission or row["deleted"] and permission != "owner":
        raise HTTPException(404)
    row.pop("_id")
    return {**row, "role": permission}


@app.get("/api/templates")
def templates(email=Depends(user), database=Depends(db)):
    from pathlib import Path

    definitions = json.loads(
        (Path(__file__).resolve().parents[1] / "src" / "templates.json").read_text(
            encoding="utf-8"
        )
    )
    for title, content in definitions.items():
        database.templates.update_one(
            {"_id": title},
            {
                "$setOnInsert": {
                    "title": title,
                    "content": {"type": "doc", "content": content},
                }
            },
            upsert=True,
        )
    return list(database.templates.find({}, {"_id": 0}))

