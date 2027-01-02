import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import HTTPException
from fastapi.security import HTTPBasicCredentials
import drive


class DriveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, {"DRIVE_SYNTHETIC_PILOT":"1", "DRIVE_DB_PATH":str(Path(temp.name)/"drive.sqlite3")})
        env.start()
        self.addCleanup(env.stop)

    def test_lifecycle_and_history(self):
        b=drive.create(drive.RequestBooking(pickup="A",destination="B"),"user")
        for role,action in [("manager","offer"),("driver","accept"),("driver","en_route"),("driver","arrive"),("driver","start"),("driver","complete")]:
            drive.transition(b["id"],drive.Action(action=action),role)
        self.assertEqual(drive.bookings("user")[0]["status"],"completed")
        with drive.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM drive_history").fetchone()[0],7)

    def test_negative_actions(self):
        b=drive.create(drive.RequestBooking(pickup="A",destination="B"),"user")
        self.assertEqual(drive.bookings("driver"),[])
        with self.assertRaises(HTTPException):
            drive.create(drive.RequestBooking(pickup="A",destination="B"),"user")
        with self.assertRaises(HTTPException):
            drive.transition(b["id"],drive.Action(action="offer"),"user")
        drive.transition(b["id"],drive.Action(action="offer"),"manager")
        with self.assertRaises(HTTPException):
            drive.transition(b["id"],drive.Action(action="start"),"driver")
        drive.transition(b["id"],drive.Action(action="decline"),"driver")
        self.assertEqual(drive.bookings("user")[0]["status"],"waiting")

    def test_credentials_and_gate(self):
        self.assertEqual(drive.identity(HTTPBasicCredentials(username="user",password="user")),"user")
        with self.assertRaises(HTTPException):
            drive.identity(HTTPBasicCredentials(username="user",password="wrong"))
        with patch.dict(os.environ,{"DRIVE_SYNTHETIC_PILOT":"0"}):
            with self.assertRaises(HTTPException):
                drive.identity(HTTPBasicCredentials(username="user",password="user"))
