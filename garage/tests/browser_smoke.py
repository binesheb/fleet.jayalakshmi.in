"""Browser/Compose smoke test using only synthetic records on an ephemeral CI deployment."""
import os
import hashlib
import subprocess
import time
from datetime import datetime, timedelta, timezone

from playwright.sync_api import Error as PlaywrightError, expect, sync_playwright

base = os.environ.get("GARAGE_TEST_BASE_URL", "http://127.0.0.1:18080")
password = os.environ["GARAGE_ADMIN_PASSWORD"]
user = os.environ.get("GARAGE_ADMIN_USER", "garage-ci")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        # Verify unauthenticated access is rejected and uppercase path is redirected.
        request = p.request.new_context()
        try:
            assert request.get(base + "/garage/api/vehicles").status == 401
            assert request.get(base + "/Garage", max_redirects=0).status == 308
        finally:
            request.dispose()

        page = browser.new_page(
            viewport={"width": 1440, "height": 1000},
            http_credentials={"username": user, "password": password},
            accept_downloads=True,
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/garage/")
        expect(page.locator("#total")).to_have_text("0")

        page.get_by_role("button", name="+ Add vehicle").click()
        page.get_by_label("Registration number *", exact=True).fill("KL 99 XX 9999")
        page.get_by_label("Make *", exact=True).fill("Example")
        page.get_by_label("Model *", exact=True).fill("Electric Car")
        page.get_by_label("Fuel / powertrain").select_option("electric")
        page.get_by_label("Showroom / location *").fill("PVM")
        page.get_by_label("Custodian").fill("Sample Custodian")
        page.get_by_role("button", name="Save vehicle").click()
        expect(page.locator("#regTitle")).to_have_text("KL99XX9999")
        expect(page.locator("#total")).to_have_text("1")

        page.get_by_role("button", name="+ Add record").click()
        page.get_by_label("Category *").select_option("insurance")
        page.get_by_label("Record title *").fill("Sample insurance")
        page.get_by_label("Document / policy number").fill("DEMO-POLICY")
        day = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        page.get_by_label("Expiry date").fill((day + timedelta(days=20)).isoformat())
        page.get_by_label("Amount (₹)").fill("12345")
        page.locator('input[name="attachment"]').set_input_files(
            {"name": "test.pdf", "mimeType": "application/pdf",
             "buffer": b"%PDF-1.4\nDEMO\n%%EOF"}
        )
        page.get_by_role("button", name="Save record").click()
        expect(page.get_by_text("Sample insurance", exact=True)).to_be_visible()
        expect(page.locator("#dueCount")).to_have_text("1")
        expect(page.locator("#insuranceTotal")).to_have_text("₹12,345.00")

        with page.expect_download() as download:
            page.get_by_role("link", name="Download test.pdf").click()
        assert download.value.suggested_filename == "test.pdf"
        page.get_by_role("button", name="Edit profile").click()
        expect(page.locator("#vehicleDialog")).to_be_visible()
        page.locator('#vehicleForm select[name="status"]').select_option("under_repair")
        page.get_by_role("button", name="Save vehicle").click()
        expect(page.locator("#repairCount")).to_have_text("1")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path="garage-desktop.png", full_page=True)

        page.set_viewport_size({"width": 390, "height": 844})
        page.reload()
        expect(page.locator("#total")).to_have_text("1")
        page.locator(".vehicle-item").first.click()
        expect(page.locator("#regTitle")).to_have_text("KL99XX9999")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path="garage-mobile.png", full_page=True)
        page.get_by_role("button", name="+ Add record").click()
        expect(page.locator("#recordDialog")).to_be_visible()
        assert page.evaluate("document.querySelector('dialog[open]').getBoundingClientRect().width <= innerWidth")
        page.screenshot(path="garage-mobile-form.png")
        assert not errors, errors

        # Transport dashboard remains accessible through the original root route.
        page.goto(base + "/")
        expect(page.get_by_text("JSPL Transport Management", exact=True)).to_be_visible()
        browser.close()
        # Re-create only the specifically named, ephemeral CI Garage and dashboard services. Never do this
        # from a manual test or against a non-local production address.
        if os.environ.get("CI") == "true":
            assert os.environ.get("COMPOSE_PROJECT_NAME") == "garage-ci"
            assert base == "http://127.0.0.1:18080"
            authenticated = p.request.new_context(http_credentials={"username": user, "password": password})
            anonymous = p.request.new_context()
            try:
                listing = authenticated.get(base + "/garage/api/vehicles")
                assert listing.ok
                vehicles = listing.json()
                assert len(vehicles) == 1 and vehicles[0]["registration"] == "KL99XX9999"
                url = f"{base}/garage/api/vehicles/{vehicles[0]['id']}"
                before = authenticated.get(url).json()
                assert len(before["records"]) == 1
                assert len(before["history"]) == 3
                document = before["records"][0]
                file_url = f"{url}/records/{document['id']}/file"
                payload = b"%PDF-1.4\nDEMO\n%%EOF"
                digest = hashlib.sha256(payload).hexdigest()
                assert document["digest"] == digest
                assert hashlib.sha256(authenticated.get(file_url).body()).hexdigest() == digest
                subprocess.run(["docker", "compose", "-p", "garage-ci", "up", "-d",
                                "--no-deps", "--force-recreate", "garage", "dashboard"], check=True, timeout=120)
                for _ in range(30):
                    try:
                        if anonymous.get(base + "/garage/api/vehicles", timeout=5000).status == 401:
                            break
                    except PlaywrightError:
                        pass  # Expected while the disposable proxy restarts.
                    time.sleep(2)
                else:
                    raise AssertionError("Garage did not return after re-create")
                after = authenticated.get(url).json()
                for field in ("vehicle", "records", "history", "logged_amounts"):
                    assert after[field] == before[field], field
                assert len(authenticated.get(base + "/garage/api/vehicles").json()) == 1
                assert hashlib.sha256(authenticated.get(file_url).body()).hexdigest() == digest
                assert anonymous.get(url).status == 401
                assert anonymous.get(file_url).status == 401
                assert anonymous.post(url + "/records", data={"category": "rc", "title": "Denied"},
                                      headers={"X-Garage-Request": "1"}).status == 401
            finally:
                authenticated.dispose()
                anonymous.dispose()
            print("CI Garage re-create passed: same vehicle, record, history, attachment digest and authentication.")
    print("Browser smoke passed: proxy, authentication, CRUD, uploads, downloads, reload, responsive layout.")


if __name__ == "__main__":
    main()
