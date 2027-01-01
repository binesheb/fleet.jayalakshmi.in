import base64
import hashlib
import sqlite3
from contextlib import closing
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import app, compliance, MAX_FILE


class GarageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_path = str(Path(self.temp.name) / "garage.sqlite3")
        self.password = "unit-tests-only-password-27"
        self.env = patch.dict(os.environ, {
            "GARAGE_DB_PATH": self.db_path,
            "GARAGE_ADMIN_USER": "test-admin",
            "GARAGE_ADMIN_PASSWORD": self.password,
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.auth = ("test-admin", self.password)
        self.headers = {"X-Garage-Request": "1"}
        self.v = {"registration": "KL-01 AB 1234", "make": "Example", "model": "EV",
                  "fuel": "electric", "showroom": "PVM", "ownership": "company"}

    def post(self, url, data):
        return self.client.post(url, json=data, auth=self.auth, headers=self.headers)

    def create(self, registration=None):
        data = {**self.v, **({"registration": registration} if registration else {})}
        result = self.post("/garage/api/vehicles", data)
        self.assertEqual(result.status_code, 201, result.text)
        return result.json()

    def test_disabled_and_authentication(self):
        self.assertEqual(self.client.get("/garage/").status_code, 401)
        self.assertEqual(self.client.get("/garage/api/vehicles", auth=("test-admin", "bad")).status_code, 401)
        self.assertEqual(self.client.post("/garage/api/vehicles", json=self.v, auth=self.auth).status_code, 403)
        self.assertEqual(self.client.post("/garage/api/vehicles", json=self.v, auth=self.auth,
                                         headers={**self.headers, "Sec-Fetch-Site":"cross-site"}).status_code,403)
        self.assertEqual(self.client.options("/garage/api/vehicles", headers={
            "Origin": "https://untrusted.invalid",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Garage-Request"
        }).status_code,405)
        with patch.dict(os.environ, {"GARAGE_ADMIN_PASSWORD": ""}):
            self.assertEqual(self.client.get("/garage/api/vehicles",auth=self.auth).status_code,503)
        self.assertEqual(self.client.get("/health").status_code,200)

    def test_local_preview_is_loopback_only_and_separate(self):
        from fastapi.testclient import TestClient
        preview_path = str(Path(self.temp.name) / "garage-preview.sqlite3")
        self.create()
        with patch.dict(os.environ, {"GARAGE_LOCAL_PREVIEW": "1", "GARAGE_PREVIEW_DB_PATH": preview_path}):
            with TestClient(app, base_url="http://localhost:3007", client=("127.0.0.1", 32000)) as local:
                self.assertEqual(local.get("/garage/").status_code, 200)
                self.assertIn("Private preview", local.get("/garage/").text)
                self.assertEqual(local.get("/garage/api/vehicles").json(), [])
                self.assertEqual(local.post("/garage/api/vehicles", json=self.v, headers=self.headers).status_code, 201)
                self.assertEqual(local.get("/garage/api/vehicles", headers={"Host": "fleet.jayalakshmi.in"}).status_code, 403)
                self.assertEqual(local.get("/garage/api/vehicles", headers={"X-Forwarded-For": "127.0.0.1"}).status_code, 403)
            with TestClient(app, base_url="http://localhost:3007", client=("192.0.2.2", 32000)) as external:
                self.assertEqual(external.get("/garage/api/vehicles").status_code, 403)
        self.assertEqual(self.client.get("/garage/api/vehicles").status_code, 401)
        self.assertEqual(len(self.client.get("/garage/api/vehicles", auth=self.auth).json()), 1)

    def test_lan_preview_requires_trusted_proxy_and_lan(self):
        from fastapi.testclient import TestClient
        preview_path = str(Path(self.temp.name) / "garage-lan-preview.sqlite3")
        env = {"GARAGE_LAN_PREVIEW":"1", "GARAGE_PREVIEW_DB_PATH":preview_path,
               "GARAGE_LAN_PROXY_IP":"172.22.1.8", "GARAGE_LAN_CIDR":"192.168.160.0/24"}
        with patch.dict(os.environ, env):
            with TestClient(app, base_url="https://fleet.jayalakshmi.in", client=("172.22.1.8", 32000)) as proxy:
                allowed = {"X-Garage-Preview-Client":"192.168.160.20"}
                self.assertEqual(proxy.get("/garage/", headers=allowed).status_code, 200)
                self.assertEqual(proxy.get("/garage/api/vehicles", headers=allowed).json(), [])
                self.assertEqual(proxy.post("/garage/api/vehicles",json=self.v,headers={**allowed,**self.headers}).status_code,201)
                for headers in ({}, {"X-Garage-Preview-Client":"8.8.8.8"},
                                {"X-Garage-Preview-Client":"192.168.160.20,8.8.8.8"},
                                {"X-Forwarded-For":"192.168.160.20"},
                                {**allowed,"Host":"wrong.example"}):
                    self.assertEqual(proxy.get("/garage/api/vehicles", headers=headers).status_code,403)
            with TestClient(app, base_url="https://fleet.jayalakshmi.in", client=("172.22.1.9", 32000)) as other:
                self.assertEqual(other.get("/garage/api/vehicles",headers=allowed).status_code,403)
        self.assertEqual(self.client.get("/garage/api/vehicles",auth=self.auth).json(), [])

    def test_lifecycle_validation_and_persistence(self):
        v = self.create()
        self.assertEqual(v["registration"], "KL01AB1234")
        self.assertEqual(v["revision"], 1)
        self.assertEqual(self.post("/garage/api/vehicles",{**self.v,"registration":"kl01ab1234"}).status_code,409)
        self.assertEqual(self.post("/garage/api/vehicles",{**self.v,"registration":"----"}).status_code,422)
        self.assertEqual(self.post("/garage/api/vehicles",{**self.v,"unexpected":"value"}).status_code,422)
        path = f"/garage/api/vehicles/{v['id']}"
        empty = self.client.get(path, auth=self.auth).json()
        self.assertEqual({c["category"]:c["state"] for c in empty["compliance"]},
                         {"rc":"missing","insurance":"missing"})
        changed = {**self.v, "status":"under_repair", "revision":1,"puc_required":True}
        self.assertEqual(self.client.put(path,json=changed,auth=self.auth,headers=self.headers).status_code,200)
        self.assertEqual(self.client.put(path,json=changed,auth=self.auth,headers=self.headers).status_code,409)
        with TestClient(app) as another_client:
            saved = another_client.get(path,auth=self.auth).json()
        self.assertEqual(saved["vehicle"]["status"],"under_repair")
        self.assertEqual(saved["vehicle"]["revision"],2)
        self.assertEqual(saved["history"][0]["changes"]["status"],{"before":"active","after":"under_repair"})
        self.assertEqual(len(saved["compliance"]),3)

    def test_record_renewal_and_download(self):
        v = self.create()
        path = f"/garage/api/vehicles/{v['id']}"
        r = {"category":"insurance","title":"Old policy","expires_on":"2020-01-01","amount":"1000.25"}
        old = self.post(path+"/records",r)
        self.assertEqual(old.status_code,201,old.text)
        raw = b"%PDF-1.4\nexample\n%%EOF"
        record = {**r,"title":"Renewed policy","expires_on":"2099-01-01",
                  "filename":"insurance.pdf","file_base64":base64.b64encode(raw).decode()}
        new = self.post(path+"/records",record)
        self.assertEqual(new.status_code,201,new.text)
        self.assertEqual(new.json()["amount"],"1000.25")
        self.assertNotIn("file_base64",new.json())
        data = self.client.get(path,auth=self.auth).json()
        self.assertEqual(len(data["records"]),2)
        self.assertEqual(data["logged_amounts"]["insurance"],"2000.50")
        policy = next(c for c in data["compliance"] if c["category"]=="insurance")
        self.assertEqual(policy["state"],"valid")
        self.assertEqual(policy["record_id"],new.json()["id"])
        endpoint = f"{path}/records/{new.json()['id']}/file"
        self.assertEqual(self.client.get(endpoint).status_code,401)
        response = self.client.get(endpoint,auth=self.auth)
        self.assertEqual(response.content,raw)
        self.assertIn("attachment;",response.headers["Content-Disposition"])
        self.assertEqual(response.headers["X-Content-Type-Options"],"nosniff")
        self.assertEqual(response.headers["Cache-Control"],"no-store")
        other = self.create("KL01AB9999")
        self.assertEqual(self.client.get(endpoint.replace(path,f"/garage/api/vehicles/{other['id']}"),auth=self.auth).status_code,404)

    def test_sqlite_backup_restore_preserves_records_and_attachment(self):
        vehicle = self.create()
        url = f"/garage/api/vehicles/{vehicle['id']}"
        changes = {**self.v, "status": "under_repair", "revision": 1}
        self.assertEqual(self.client.put(url, json=changes, auth=self.auth,
                                         headers=self.headers).status_code, 200)
        raw = b"%PDF-1.4\nSYNTHETIC RC\n%%EOF"
        record = self.post(url + "/records", {
            "category": "rc", "title": "Synthetic RC", "filename": "rc.pdf",
            "file_base64": base64.b64encode(raw).decode()
        })
        self.assertEqual(record.status_code, 201, record.text)
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(record.json()["digest"], digest)
        download = f"{url}/records/{record.json()['id']}/file"
        expected = self.client.get(url, auth=self.auth).json()
        self.assertEqual(expected["vehicle"]["registration"], "KL01AB1234")
        self.assertEqual(expected["vehicle"]["revision"], 2)
        self.assertEqual(len(expected["records"]), 1)
        self.assertEqual(len(expected["history"]), 3)
        self.assertEqual(hashlib.sha256(self.client.get(download, auth=self.auth).content).hexdigest(), digest)

        # Use the online backup API rather than copying a live WAL database file.
        restored = str(Path(self.temp.name) / "restored.sqlite3")
        with closing(sqlite3.connect(self.db_path)) as source, closing(sqlite3.connect(restored)) as target:
            source.backup(target)
            self.assertEqual(target.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.create("KL99XX8888")  # proves the two stores are independent after backup.
        with patch.dict(os.environ, {"GARAGE_DB_PATH": restored}):
            with TestClient(app) as reopened:
                self.assertEqual(reopened.get(url).status_code, 401)
                self.assertEqual(reopened.post(url + "/records", json={"category": "rc", "title": "Denied"},
                                               headers=self.headers).status_code, 401)
                self.assertEqual(reopened.get(download).status_code, 401)
                saved = reopened.get(url, auth=self.auth).json()
                for field in ("vehicle", "records", "history", "logged_amounts"):
                    self.assertEqual(saved[field], expected[field])
                self.assertEqual(len(reopened.get("/garage/api/vehicles", auth=self.auth).json()), 1)
                response = reopened.get(download, auth=self.auth)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(hashlib.sha256(response.content).hexdigest(), digest)

    def test_record_and_upload_validation(self):
        v = self.create()
        path = f"/garage/api/vehicles/{v['id']}/records"
        r = {"category":"insurance","title":"Test","filename":"file.pdf","file_base64":base64.b64encode(b"not a pdf").decode()}
        for invalid in (r,{**r,"filename":"../file.pdf"},{**r,"file_base64":"?"},
                        {"category":"fake","title":"test"},
                        {"category":"rc","title":"test","valid_from":"2030-01-01","expires_on":"2029-01-01"},
                        {"category":"rc","title":"test","amount":"-1"},
                        {"category":"rc","title":"test","filename":"file.pdf"}):
            self.assertEqual(self.post(path,invalid).status_code,422,invalid)
        too_big = base64.b64encode(b"%PDF-"+b"x"*MAX_FILE).decode()
        self.assertIn(self.post(path,{**r,"file_base64":too_big}).status_code,(413,422))
        saved = self.client.get(f"/garage/api/vehicles/{v['id']}",auth=self.auth).json()
        self.assertFalse(saved["records"])

    def test_compliance_boundary(self):
        day = date(2026,12,31)
        v = {"puc_required":True,"fitness_required":False,"permit_required":False,"road_tax_required":False}
        def row(status_date, start=None):
            return {"id":1,"category":"insurance","expires_on":status_date,"valid_from":start}
        for days,state in ((-1,"expired"),(0,"due"),(60,"due"),(61,"valid")):
            test = compliance(v,[row((day+timedelta(days=days)).isoformat())],day)
            self.assertEqual(next(c for c in test if c["category"]=="insurance")["state"],state)
        unknown = compliance(v,[row(None)],day)
        self.assertEqual(next(c for c in unknown if c["category"]=="insurance")["state"],"unknown")
        future = compliance(v,[row("2028-01-01","2027-01-01")],day)
        self.assertEqual(next(c for c in future if c["category"]=="insurance")["state"],"not_yet_valid")

    def test_page_and_assets(self):
        page = self.client.get("/garage/",auth=self.auth)
        self.assertEqual(page.status_code,200)
        self.assertIn("Vehicle register and document vault",page.text)
        self.assertIn("script-src 'self'",page.headers["Content-Security-Policy"])
        for name in ("garage.js","garage.css"):
            self.assertEqual(self.client.get("/garage/assets/"+name).status_code,200)
        self.assertEqual(self.client.get("/garage/assets/app.py").status_code,404)
        self.assertEqual(self.client.get("/garage/api/vehicles/99999",auth=self.auth).status_code,404)


if __name__ == "__main__":
    unittest.main()
