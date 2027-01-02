"""Private vehicle register and record vault. No transport API dependencies."""
import base64
import binascii
import hashlib
import ipaddress
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

STATIC = Path(__file__).parent / "static"
MAX_FILE = 8 * 1024 * 1024
MAX_BODY = 12 * 1024 * 1024
RENEWABLE = ("rc", "insurance", "puc", "fitness", "permit", "road_tax", "warranty")
CATEGORY = (*RENEWABLE, "purchase", "finance", "hypothecation", "noc", "service", "repair", "claim", "other")
IST = timezone(timedelta(hours=5, minutes=30))
SCHEMA = """
CREATE TABLE IF NOT EXISTS vehicles (
    id INTEGER PRIMARY KEY, registration TEXT NOT NULL UNIQUE,
    profile TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY, vehicle_id INTEGER NOT NULL REFERENCES vehicles(id),
    category TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL,
    filename TEXT, attachment BLOB, digest TEXT
);
CREATE INDEX IF NOT EXISTS records_vehicle ON records(vehicle_id, id DESC);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY, vehicle_id INTEGER NOT NULL REFERENCES vehicles(id),
    action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS history_vehicle ON history(vehicle_id, id DESC);
"""


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def today():
    return datetime.now(IST).date()


def local_preview():
    return os.getenv("GARAGE_LOCAL_PREVIEW", "") == "1" or os.getenv("GARAGE_LAN_PREVIEW", "") == "1"


@contextmanager
def db():
    # A no-login preview must never open the normal Garage database.
    path = Path(os.getenv("GARAGE_PREVIEW_DB_PATH", "/data/garage-preview.sqlite3")
                if local_preview() else os.getenv("GARAGE_DB_PATH", "/data/garage.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=10000")
    try:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript(SCHEMA)
        with connection:
            yield connection
    finally:
        connection.close()


app = FastAPI(title="Jayalakshmi Garage", version="0.1.0", docs_url=None,
              redoc_url=None, openapi_url=None)
basic = HTTPBasic(auto_error=False, realm="Jayalakshmi Garage")

from drive import router as drive_router
app.include_router(drive_router)


def authenticate(request: Request, credentials: HTTPBasicCredentials | None = Depends(basic)):
    if os.getenv("GARAGE_LAN_PREVIEW", "") == "1":
        # Only the explicitly trusted reverse proxy may authorize a private LAN
        # request. Uvicorn runs with --no-proxy-headers. Do not trust XFF.
        try:
            proxy = ipaddress.ip_address(os.environ["GARAGE_LAN_PROXY_IP"])
            network = ipaddress.ip_network(os.environ["GARAGE_LAN_CIDR"], strict=True)
            peer = ipaddress.ip_address(request.client.host if request.client else "")
            client = ipaddress.ip_address(request.headers.get("X-Garage-Preview-Client", ""))
        except (KeyError, ValueError):
            raise HTTPException(403, "LAN preview access denied") from None
        if (not network.is_private or not proxy.is_private or peer != proxy
                or client not in network or request.url.hostname != "fleet.jayalakshmi.in"):
            raise HTTPException(403, "LAN preview access denied")
        return "lan-preview"
    if local_preview():
        # This is deliberately limited to a direct loopback connection and a
        # loopback Host. The standalone compose binds 127.0.0.1 and disables
        # proxy headers; never publish or reverse-proxy this demo.
        if (not request.client or request.client.host not in {"127.0.0.1", "::1"}
                or request.url.hostname not in {"127.0.0.1", "::1", "localhost"}
                or any(h in request.headers for h in
                       ("forwarded", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto"))):
            raise HTTPException(403, "Local preview is accessible only directly on this server.")
        return "local-preview"
    user = os.getenv("GARAGE_ADMIN_USER", "garage-admin")
    password = os.getenv("GARAGE_ADMIN_PASSWORD", "")
    if not user or len(password) < 24 or not password.isascii() or not user.isascii():
        raise HTTPException(503, "Garage is disabled. Configure administrator credentials.")
    if not credentials or not (
        secrets.compare_digest(credentials.username.encode(), user.encode())
        & secrets.compare_digest(credentials.password.encode(), password.encode())
    ):
        raise HTTPException(401, "Authentication required",
                            headers={"WWW-Authenticate": 'Basic realm="Jayalakshmi Garage"'})
    return user


def mutation(request: Request, actor: str = Depends(authenticate)):
    # Custom same-origin request header prevents cross-origin HTML form submissions.
    # This service has no CORS middleware; cross-origin preflight is denied.
    if request.headers.get("X-Garage-Request") != "1":
        raise HTTPException(403, "Garage request header required")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site requests are not allowed")
    return actor


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; style-src 'self'; "
        "connect-src 'self'; img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    )
    return response


class Vehicle(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    registration: str = Field(min_length=1, max_length=30)
    make: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=100)
    year: int | None = Field(None, ge=1900, le=2100)
    vehicle_type: Literal["car", "suv", "van", "bus", "truck", "two_wheeler", "other"] = "car"
    fuel: Literal["petrol", "diesel", "electric", "hybrid", "cng", "other"] = "petrol"
    ownership: Literal["company", "leased", "hired", "other"] = "company"
    showroom: str = Field(default="Unassigned", min_length=1, max_length=100)
    owner: str = Field(default="", max_length=160)
    custodian: str = Field(default="", max_length=160)
    chassis_number: str = Field(default="", max_length=80)
    engine_number: str = Field(default="", max_length=80)
    status: Literal["active", "under_repair", "inactive", "disposed"] = "active"
    puc_required: bool = False
    fitness_required: bool = False
    permit_required: bool = False
    road_tax_required: bool = False
    notes: str = Field(default="", max_length=4000)

    @field_validator("registration")
    @classmethod
    def normalize(cls, value):
        value = "".join(c for c in value.upper() if c not in "- ")
        if not value.isascii() or not value.isalnum():
            raise ValueError("Use only letters, digits, spaces and hyphens")
        return value


class VehicleUpdate(Vehicle):
    revision: int = Field(ge=1)


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category: str
    title: str = Field(min_length=1, max_length=160)
    number: str = Field(default="", max_length=150)
    provider: str = Field(default="", max_length=160)
    valid_from: date | None = None
    expires_on: date | None = None
    amount: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    idv: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    notes: str = Field(default="", max_length=4000)
    filename: str | None = Field(None, min_length=1, max_length=180)
    file_base64: str | None = Field(None, max_length=(MAX_FILE + 2) // 3 * 4)

    @field_validator("category")
    @classmethod
    def category_exists(cls, value):
        if value not in CATEGORY:
            raise ValueError("Unknown record category")
        return value

    @model_validator(mode="after")
    def check_record(self):
        if self.valid_from and self.expires_on and self.expires_on < self.valid_from:
            raise ValueError("Expiry precedes the start date")
        if (self.filename is None) != (self.file_base64 is None):
            raise ValueError("Attachment filename and content must be supplied together")
        return self


async def read_model(request, model, limit):
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type != "application/json":
        raise HTTPException(415, "Expected application/json")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, "Request is too large")
        body.extend(chunk)
    try:
        return model.model_validate_json(bytes(body))
    except ValidationError as exc:
        # Never echo attachment bytes or personal fields in error responses.
        raise HTTPException(422, "; ".join(e["msg"] for e in exc.errors())) from None


def vehicle_row(c, vehicle_id):
    row = c.execute("SELECT * FROM vehicles WHERE id=?", (vehicle_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Vehicle not found")
    return row


def vehicle_json(row):
    return dict(id=row["id"], revision=row["revision"], created_at=row["created_at"],
                updated_at=row["updated_at"], **json.loads(row["profile"]))


def record_json(row):
    return dict(id=row["id"], vehicle_id=row["vehicle_id"], created_at=row["created_at"],
                filename=row["filename"], digest=row["digest"], **json.loads(row["details"]))


def records(c, vehicle_id):
    # Avoid loading file blobs when rendering lists, summaries, or history.
    return [record_json(r) for r in c.execute(
        "SELECT id,vehicle_id,category,details,created_at,filename,digest FROM records "
        "WHERE vehicle_id=? ORDER BY id DESC", (vehicle_id,))]


def compliance(vehicle, items, now):
    latest = {}
    for r in items:
        if r["category"] in RENEWABLE:
            latest.setdefault(r["category"], r)
    required = {"rc", "insurance"}
    required.update(k for k in ("puc", "fitness", "permit", "road_tax") if vehicle[k+"_required"])
    output = []
    for k in RENEWABLE:
        if k not in required and k not in latest:
            continue
        r = latest.get(k)
        if not r:
            state, days = "missing", None
        elif not r["expires_on"]:
            state, days = "unknown", None
        else:
            days = (date.fromisoformat(r["expires_on"]) - now).days
            state = "expired" if days < 0 else "due" if days <= 60 else "valid"
            if r.get("valid_from") and date.fromisoformat(r["valid_from"]) > now:
                state = "not_yet_valid"
        output.append(dict(category=k, required=k in required, state=state, days=days,
                           expires_on=r["expires_on"] if r else None,
                           record_id=r["id"] if r else None))
    return output


def spend_totals(items):
    # Amounts are operator-entered values, not accounting ledger transactions.
    groups = {"insurance": {"insurance"}, "maintenance": {"service", "repair"}}
    return {k: str(sum((Decimal(r["amount"]) for r in items
                       if r["category"] in categories and r["amount"] is not None), Decimal("0")))
            for k, categories in groups.items()}


def log(c, vehicle_id, action, details, actor):
    c.execute("INSERT INTO history(vehicle_id,action,details,created_at) VALUES(?,?,?,?)",
              (vehicle_id, action, json.dumps({"actor": actor, **details}), timestamp()))


def attachment(record):
    if record.filename is None:
        return None, None, None
    filename = record.filename
    if any(ch in filename for ch in ("/", "\\", "\r", "\n", "\x00")) or filename in (".", ".."):
        raise HTTPException(422, "Invalid attachment filename")
    try:
        raw = base64.b64decode(record.file_base64, validate=True)
    except (ValueError, binascii.Error):
        raise HTTPException(422, "Invalid attachment encoding") from None
    if not 0 < len(raw) <= MAX_FILE:
        raise HTTPException(413, "Attachment must be between 1 byte and 8 MiB")
    ext = Path(filename).suffix.lower()
    matches = (
        (ext == ".pdf" and raw.startswith(b"%PDF-"))
        or (ext == ".png" and raw.startswith(b"\x89PNG\r\n\x1a\n"))
        or (ext in (".jpg", ".jpeg") and raw.startswith(b"\xff\xd8\xff"))
    )
    if not matches:
        raise HTTPException(422, "Only PDF, PNG and JPEG attachments are supported")
    return filename, raw, hashlib.sha256(raw).hexdigest()


@app.get("/app/booking.js", include_in_schema=False)
def drive_script():
    return FileResponse(STATIC / "booking.js", media_type="text/javascript")


@app.get("/app", include_in_schema=False)
@app.get("/app/", include_in_schema=False)
def drive_preview():
    """Static interface preview only: no private data or booking mutations."""
    return FileResponse(STATIC / "drive.html", media_type="text/html")


@app.get("/health")
def health():
    with db() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
@app.get("/Garage", include_in_schema=False)
@app.get("/Garage/", include_in_schema=False)
def root_redirect():
    return RedirectResponse("/garage/", status_code=308)


@app.get("/garage/", dependencies=[Depends(authenticate)])
def home():
    if local_preview():
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        page = page.replace("<main>", '<main><p class="notice error" role="status">'
                            'Private preview — use sample data only. Do not enter real vehicle documents.</p>', 1)
        return HTMLResponse(page)
    return FileResponse(STATIC / "index.html")


@app.get("/garage/assets/{name}")
def asset(name: str):
    if name not in ("garage.js", "garage.css"):
        raise HTTPException(404)
    return FileResponse(STATIC / name)


@app.get("/garage/api/vehicles", dependencies=[Depends(authenticate)])
def list_vehicles():
    with db() as c:
        result = []
        for row in c.execute("SELECT * FROM vehicles ORDER BY registration"):
            v = vehicle_json(row)
            items = records(c, v["id"])
            v["compliance"] = compliance(v, items, today())
            v["logged_amounts"] = spend_totals(items)
            result.append(v)
    return result


@app.post("/garage/api/vehicles", status_code=201)
async def create_vehicle(request: Request, actor: str = Depends(mutation)):
    v = await read_model(request, Vehicle, 32768)
    now = timestamp()
    try:
        with db() as c:
            cursor = c.execute(
                "INSERT INTO vehicles(registration,profile,created_at,updated_at) VALUES(?,?,?,?)",
                (v.registration, v.model_dump_json(), now, now))
            vehicle_id = cursor.lastrowid
            log(c, vehicle_id, "vehicle_created", {"profile": v.model_dump(mode="json")}, actor)
            return vehicle_json(vehicle_row(c, vehicle_id))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Vehicle registration already exists") from None


@app.put("/garage/api/vehicles/{vehicle_id}")
async def update_vehicle(vehicle_id: int, request: Request, actor: str = Depends(mutation)):
    v = await read_model(request, VehicleUpdate, 32768)
    profile = v.model_dump(mode="json", exclude={"revision"})
    try:
        with db() as c:
            old = vehicle_json(vehicle_row(c, vehicle_id))
            cursor = c.execute(
                "UPDATE vehicles SET registration=?,profile=?,revision=revision+1,updated_at=? "
                "WHERE id=? AND revision=?",
                (v.registration, json.dumps(profile), timestamp(), vehicle_id, v.revision))
            if not cursor.rowcount:
                raise HTTPException(409, "Vehicle changed; reload before editing")
            changes = {k: {"before": old[k], "after": value} for k, value in profile.items() if old[k] != value}
            log(c, vehicle_id, "vehicle_updated", {"changes": changes}, actor)
            return vehicle_json(vehicle_row(c, vehicle_id))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Vehicle registration already exists") from None


@app.get("/garage/api/vehicles/{vehicle_id}", dependencies=[Depends(authenticate)])
def get_vehicle(vehicle_id: int):
    with db() as c:
        v = vehicle_json(vehicle_row(c, vehicle_id))
        items = records(c, vehicle_id)
        history = [dict(id=r["id"], action=r["action"], created_at=r["created_at"], **json.loads(r["details"]))
                   for r in c.execute("SELECT * FROM history WHERE vehicle_id=? ORDER BY id DESC", (vehicle_id,))]
        return {"vehicle": v, "records": items, "compliance": compliance(v, items, today()),
                "logged_amounts": spend_totals(items), "history": history}


@app.post("/garage/api/vehicles/{vehicle_id}/records", status_code=201)
async def add_record(vehicle_id: int, request: Request, actor: str = Depends(mutation)):
    r = await read_model(request, Record, MAX_BODY)
    filename, raw, digest = attachment(r)
    details = r.model_dump_json(exclude={"filename", "file_base64"})
    with db() as c:
        vehicle_row(c, vehicle_id)
        cursor = c.execute(
            "INSERT INTO records(vehicle_id,category,details,created_at,filename,attachment,digest) "
            "VALUES(?,?,?,?,?,?,?)", (vehicle_id, r.category, details, timestamp(), filename, raw, digest))
        log(c, vehicle_id, "record_added", {"record_id": cursor.lastrowid, "category": r.category, "title": r.title}, actor)
        row = c.execute("SELECT id,vehicle_id,category,details,created_at,filename,digest FROM records WHERE id=?",
                        (cursor.lastrowid,)).fetchone()
        return record_json(row)


@app.get("/garage/api/vehicles/{vehicle_id}/records/{record_id}/file", dependencies=[Depends(authenticate)])
def download(vehicle_id: int, record_id: int):
    with db() as c:
        row = c.execute("SELECT filename,attachment FROM records WHERE id=? AND vehicle_id=?",
                        (record_id, vehicle_id)).fetchone()
        if not row or row["attachment"] is None:
            raise HTTPException(404, "Attachment not found")
        return Response(row["attachment"], media_type="application/octet-stream",
                        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["filename"], safe="")})
