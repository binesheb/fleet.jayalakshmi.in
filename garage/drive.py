"""Isolated synthetic pilot. Defaults are disabled unless explicitly enabled."""
import os
import secrets
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

router = APIRouter(prefix="/app/api")
security = HTTPBasic()


def identity(credentials: HTTPBasicCredentials = Depends(security)):
    if os.getenv("DRIVE_SYNTHETIC_PILOT") != "1":
        raise HTTPException(503, "Synthetic pilot is not enabled")
    username = credentials.username
    valid = username in {"user", "manager", "driver"}
    if not valid or not secrets.compare_digest(credentials.password.encode(), username.encode()):
        raise HTTPException(401, "Invalid login", headers={"WWW-Authenticate": "Basic"})
    return username


@contextmanager
def database():
    path = Path(os.getenv("DRIVE_DB_PATH", "/data/drive-pilot.sqlite3"))
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE IF NOT EXISTS drive_bookings (id INTEGER PRIMARY KEY, pickup TEXT NOT NULL, destination TEXT NOT NULL, owner TEXT NOT NULL, status TEXT NOT NULL, driver TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS drive_history (id INTEGER PRIMARY KEY, booking INTEGER NOT NULL, actor TEXT NOT NULL, status TEXT NOT NULL, timestamp TEXT NOT NULL)")
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        yield db


def record(db, booking, actor, status):
    db.execute("INSERT INTO drive_history(booking,actor,status,timestamp) VALUES (?,?,?,?)",
               (booking, actor, status, datetime.now(timezone.utc).isoformat()))


class RequestBooking(BaseModel):
    pickup: str = Field(min_length=1, max_length=300)
    destination: str = Field(min_length=1, max_length=300)


class Action(BaseModel):
    action: str


@router.get("/me")
def me(actor: str = Depends(identity)):
    return {"role": actor, "synthetic_only": True}


@router.get("/bookings")
def bookings(actor: str = Depends(identity)):
    with database() as db:
        rows = db.execute("SELECT * FROM drive_bookings ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows if actor == "manager" or row["owner"] == actor or row["driver"] == actor]


@router.post("/bookings", status_code=201)
def create(payload: RequestBooking, actor: str = Depends(identity)):
    if actor != "user":
        raise HTTPException(403, "Only the user can book")
    pickup, destination = payload.pickup.strip(), payload.destination.strip()
    if not pickup or not destination:
        raise HTTPException(422, "Pickup and destination are required")
    with database() as db:
        # One open request per pilot user also makes accidental retries harmless.
        if db.execute("SELECT 1 FROM drive_bookings WHERE owner=? AND status NOT IN ('completed','cancelled')", (actor,)).fetchone():
            raise HTTPException(409, "An open booking already exists")
        cursor = db.execute("INSERT INTO drive_bookings(pickup,destination,owner,status) VALUES (?,?,?,'waiting')", (pickup, destination, actor))
        record(db, cursor.lastrowid, actor, "waiting")
        return dict(db.execute("SELECT * FROM drive_bookings WHERE id=?", (cursor.lastrowid,)).fetchone())


@router.post("/bookings/{booking_id}")
def transition(booking_id: int, payload: Action, actor: str = Depends(identity)):
    with database() as db:
        row = db.execute("SELECT * FROM drive_bookings WHERE id=?", (booking_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Booking not found")
        if actor == "manager" and payload.action == "offer" and row["status"] == "waiting":
            busy = db.execute("SELECT 1 FROM drive_bookings WHERE driver='driver' AND status NOT IN ('completed','cancelled','waiting')").fetchone()
            if busy:
                raise HTTPException(409, "Driver already has a booking")
            target, driver = "offered", "driver"
        elif actor == "driver" and row["driver"] == actor:
            allowed = {("offered", "accept"): "assigned", ("offered", "decline"): "waiting", ("assigned", "en_route"): "en_route", ("en_route", "arrive"): "arrived", ("arrived", "start"): "in_trip", ("in_trip", "complete"): "completed"}
            target = allowed.get((row["status"], payload.action))
            if not target:
                raise HTTPException(409, "Invalid or duplicate action")
            driver = None if target == "waiting" else actor
        else:
            raise HTTPException(403, "Action not permitted")
        db.execute("UPDATE drive_bookings SET status=?,driver=? WHERE id=?", (target, driver, booking_id))
        record(db, booking_id, actor, target)
        return dict(db.execute("SELECT * FROM drive_bookings WHERE id=?", (booking_id,)).fetchone())
