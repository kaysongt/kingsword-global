"""Role boundaries, invitations and Sunday totals use temporary data only."""
import os
import json
import re
import tempfile
import time
import unittest
from unittest.mock import patch

import httpx

from office import ORIGIN, digest, initialize_office
from server import app


class ChicagoOfficeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(os.environ, {
            "CHICAGO_BREEZE_IMPORT": "", "BREEZE_API_KEY": "", "OFFICE_SECOND_EMAIL": "", "OFFICE_INVITE_RENEWALS": "{}",
            "OFFICE_VENDOR_REFERENCE_READERS": "office@example.test",
            "CHECKIN_DATA": self.temp.name, "OFFICE_INITIAL_EMAIL": "office@example.test",
            "OFFICE_INITIAL_DIGEST": digest("test-secret"), "OFFICE_INITIAL_EXPIRY": str(int(time.time()) + 1200),
            "OFFICE_VENDOR_REFERENCE": '{"as_of":"Test","vendors":[["Example Vendor","Heating"]],"services":[]}',
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.life = app.router.lifespan_context(app)
        await self.life.__aenter__()
        self.addAsyncCleanup(self.life.__aexit__, None, None, None)
        self.admin = self.client()
        self.member = self.client()
        self.password = "temporary passphrase for testing"

    def client(self):
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN, headers={"origin": ORIGIN})
        self.addAsyncCleanup(client.aclose)
        return client

    async def test_office_forms_keep_their_same_origin(self):
        for action in ("/office/activate", "/office/login"):
            with self.subTest(action=action):
                form = await self.member.get(action)
                self.assertEqual(form.headers["referrer-policy"], "same-origin")
                opaque = await self.member.post(action, data={"email":"office@example.test"}, headers={"origin":"null"})
                self.assertEqual(opaque.status_code, 403)

    async def test_expired_launch_invitation_can_be_replaced_once(self):
        db = app.state.db
        email = "office@example.test"
        now = int(time.time())
        renewal = {"digest": digest("fresh-code"), "expires": now + 3600}
        os.environ["OFFICE_INVITE_RENEWALS"] = json.dumps({
            email: renewal, "unknown@example.test": renewal,
        })
        initialize_office(db)
        self.assertEqual(db.execute("SELECT invitation FROM office_members").fetchall(),
                         [(digest("test-secret"),)])
        db.execute("UPDATE office_members SET expires=?", (now - 1,))
        initialize_office(db)
        details = {"email": email, "code": "test-secret", "password": self.password}
        self.assertEqual((await self.admin.post("/office/activate", data=details)).status_code, 400)
        details["code"] = "fresh-code"
        self.assertEqual((await self.admin.post("/office/activate", data=details)).status_code, 303)
        initialize_office(db)
        self.assertEqual((await self.member.post("/office/activate", data=details)).status_code, 400)
        self.assertEqual((await self.admin.get("/office")).status_code, 200)
        db.execute("UPDATE office_members SET disabled=1,verifier=NULL,invitation=?,expires=?",
                   (digest("test-secret"), now - 1))
        initialize_office(db)
        self.assertEqual((await self.member.post("/office/activate", data=details)).status_code, 400)
        self.assertEqual(db.execute("SELECT disabled,invitation FROM office_members").fetchall(),
                         [(1, digest("test-secret"))])

    async def test_failed_invitation_delivery_retry_is_scoped(self):
        db = app.state.db
        now = int(time.time())
        email = "office@example.test"
        def renew(value, offset, retry=False):
            os.environ["OFFICE_INVITE_RENEWALS"] = json.dumps({email: {
                "digest": digest(value), "expires": now + offset, "retry_delivery": retry,
            }})
            with self.assertLogs("uvicorn.error", level="INFO") as logs:
                initialize_office(db)
            self.assertNotIn(email, str(logs.output))
            self.assertNotIn(digest(value), str(logs.output))
            return db.execute("SELECT invitation FROM office_members").fetchone()[0]

        self.assertEqual(renew("first", 3600, True), digest("test-secret"))
        db.execute("UPDATE office_members SET expires=?", (now - 1,))
        self.assertEqual(renew("first", 3600), digest("first"))
        self.assertEqual(renew("second", 3700), digest("first"))
        self.assertEqual(renew("second", 3700, True), digest("second"))
        self.assertEqual(renew("first", 3600, True), digest("second"))
        db.execute("UPDATE office_members SET invitation=?", (digest("staff-issued"),))
        self.assertEqual(renew("third", 3800, True), digest("staff-issued"))
        details = {"email": email, "code": "staff-issued", "password": self.password}
        self.assertEqual((await self.admin.post("/office/activate", data=details)).status_code, 303)
        self.assertIsNone(renew("fourth", 3900, True))

    async def test_initial_admin_reset_survives_restart_but_cannot_be_replayed(self):
        db = app.state.db
        now = int(time.time())
        email = "office@example.test"
        def reset(code, lifetime=3500):
            os.environ["OFFICE_INVITE_RENEWALS"] = json.dumps({
                email: {"digest": digest(code), "expires": now + lifetime, "password_reset": True},
            })
            with self.assertLogs("uvicorn.error", level="INFO") as logs:
                initialize_office(db)
            self.assertNotIn(email, str(logs.output))
            self.assertNotIn(digest(code), str(logs.output))
            return db.execute("SELECT invitation FROM office_members WHERE email=?", (email,)).fetchone()[0]

        self.assertEqual(reset("unactivated"), digest("test-secret"))
        account = {"email": email, "code": "test-secret", "password": self.password}
        self.assertEqual((await self.admin.post("/office/activate", data=account)).status_code, 303)
        self.assertIsNone(reset("unactivated"))
        self.assertIsNone(reset("too-long", 7200))
        self.assertIsNone(reset("expired", -10))
        self.assertEqual(reset("reset-secret"), digest("reset-secret"))
        self.assertEqual(reset("reset-secret"), digest("reset-secret"))
        self.assertEqual(reset("conflicting-code"), digest("reset-secret"))
        self.assertEqual((await self.admin.get("/office")).status_code, 200)
        self.assertEqual((await self.member.post("/office/login", data=account)).status_code, 303)
        account.update(code="reset-secret", password="replacement test passphrase")
        self.assertEqual((await self.member.post("/office/activate", data=account)).status_code, 303)
        self.assertEqual((await self.admin.get("/office")).status_code, 303)
        self.assertIsNone(reset("reset-secret"))
        self.assertIsNone(reset("conflicting-code"))
        self.assertEqual((await self.admin.post("/office/activate", data=account)).status_code, 400)
        self.assertEqual((await self.member.get("/office/access")).status_code, 200)
        db.execute("UPDATE office_members SET disabled=1")
        self.assertIsNone(reset("revoked"))

    async def activate_admin(self):
        await self.admin.post("/office/activate", data={
            "email": "office@example.test", "code": "test-secret", "password": self.password})
        page = await self.admin.get("/office/access")
        return re.search(r'name="csrf" value="([^"]+)"', page.text)[1]

    async def test_staff_access_changes_are_audited_without_recording_codes(self):
        csrf = await self.activate_admin()
        invite = {"action": "invite", "email": "leader@example.test", "role": "leader", "csrf": csrf}
        code = re.search(r"<code>([^<]+)</code>", (await self.admin.post("/office/access", data=invite)).text)[1]
        await self.admin.post("/office/access", data={**invite, "action": "reissue"})
        await self.admin.post("/office/access", data={**invite, "action": "revoke"})
        # Rejected or no-op requests must not be logged as changes.
        await self.admin.post("/office/access", data={**invite, "email": "nobody@example.test", "action": "revoke"})
        rows = app.state.db.execute("SELECT actor, subject, action FROM pilot_log ORDER BY id").fetchall()
        self.assertEqual([r[2] for r in rows], [
            "staff access: invited Ministry leader", "staff access: issued reset or setup code",
            "staff access: revoked"])
        self.assertTrue(all(r[0] == "office@example.test" and r[1] == "leader@example.test" for r in rows))
        self.assertNotIn(code, str(rows))
        timeline = (await self.admin.get("/office/audit")).text
        self.assertIn("staff access: revoked", timeline)
        self.assertNotIn(code, timeline)

    async def test_malformed_vendor_reference_does_not_break_the_vendors_page(self):
        await self.activate_admin()
        with patch.dict(os.environ, {"OFFICE_VENDOR_REFERENCE": "{not json"}):
            page = await self.admin.get("/office/vendors")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Open live directory", page.text)

    async def test_staff_reset_keeps_permissions_and_ends_old_sessions_on_use(self):
        await self.admin.post("/office/activate", data={
            "email": "office@example.test", "code": "test-secret", "password": self.password,
        })
        page = await self.admin.get("/office/access")
        csrf = re.search(r'name="csrf" value="([^"]+)"', page.text)[1]
        email = "leader@example.test"

        async def issue(action):
            response = await self.admin.post("/office/access", data={
                "action": action, "email": email, "role": "leader", "csrf": csrf,
            })
            return re.search(r"<code>([^<]+)</code>", response.text)[1]

        login = {"email": email, "code": await issue("invite"), "password": self.password}
        self.assertEqual((await self.member.post("/office/activate", data=login)).status_code, 303)
        reset = {"email": email, "code": await issue("reissue"), "password": "new test passphrase"}
        self.assertEqual((await self.member.get("/office")).status_code, 200)
        other = self.client()
        newest = await issue("reissue")
        self.assertEqual((await other.post("/office/activate", data=reset)).status_code, 400)
        reset["code"] = newest
        self.assertEqual((await other.post("/office/activate", data=reset)).status_code, 303)
        self.assertEqual((await other.get("/office/access")).status_code, 403)
        self.assertEqual((await self.member.get("/office")).status_code, 303)
        self.assertEqual((await self.member.post("/office/login", data=login)).status_code, 401)
        self.assertEqual((await self.member.post("/office/activate", data=reset)).status_code, 400)
        self.assertEqual((await self.member.post("/office/login", data=reset)).status_code, 303)

    async def test_chicago_portal(self):
        for path in ("/office", "/office/vendors", "/office/access"):
            response = await self.member.get(path)
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers["location"], "/office/login")
            self.assertNotIn("Example Vendor", response.text)
        entry = await self.member.get("/office/login")
        self.assertEqual(entry.status_code, 200)
        self.assertEqual(entry.headers["cache-control"], "no-store")
        self.assertNotIn("office@example.test", entry.text)
        invalid = await self.member.post("/office/login", data={"email":"other-branch@kingsword.org","password":self.password})
        self.assertEqual(invalid.status_code, 401)
        account = {"email":"office@example.test", "code":"test-secret", "password":self.password}
        response = await self.admin.post("/office/activate", data=account)
        self.assertEqual(response.status_code, 303)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("Secure", response.headers["set-cookie"])
        self.assertEqual((await self.member.post("/office/activate", data=account)).status_code, 400)
        initialize_office(app.state.db)
        self.assertEqual((await self.member.post("/office/activate", data=account)).status_code, 400)
        self.assertIn("Example Vendor", (await self.admin.get("/office/vendors")).text)
        self.assertIn("Website submissions", (await self.admin.get("/office")).text)
        directory = await self.admin.get("/office/access")
        csrf = re.search(r'name="csrf" value="([^"]+)"', directory.text)[1]
        invite = {"action":"invite","email":"leader@example.test","role":"leader","csrf":csrf}
        self.assertEqual((await self.admin.post("/office/access", data=invite, headers={"origin":"https://example.test"})).status_code,403)
        self.assertEqual((await self.admin.post("/office/access", data={**invite,"csrf":"wrong"})).status_code,403)
        code = re.search(r"<code>([^<]+)</code>", (await self.admin.post("/office/access", data=invite)).text)[1]
        self.assertEqual((await self.member.post("/office/activate",data={"email":invite["email"],"code":code,"password":self.password})).status_code,303)
        dashboard = await self.member.get("/office")
        self.assertIn("Small-group reports", dashboard.text)
        self.assertNotIn("Vendors &amp; facilities", dashboard.text)
        for path in ("/office/vendors","/office/access"):
            self.assertEqual((await self.member.get(path)).status_code,403)
        self.assertEqual((await self.member.post("/office/access", data=invite)).status_code,403)
        self.assertEqual((await self.admin.post("/office/access", data={**invite,"action":"revoke"})).status_code,303)
        self.assertEqual((await self.member.get("/office")).status_code,303)
        self.assertEqual((await self.member.post("/office/login", data={"email":invite["email"],"password":self.password})).status_code,401)
        second = self.client()
        issue = {**invite, "email":"office2@example.test", "role":"office"}
        other_code = re.search(r"<code>([^<]+)</code>", (await self.admin.post("/office/access", data=issue)).text)[1]
        details = {"email": issue["email"], "code":other_code, "password":self.password}
        self.assertEqual((await second.post("/office/activate",data=details)).status_code,303)
        setup = await second.get("/office/vendors")
        self.assertEqual(setup.status_code,200)
        self.assertIn("Open live directory", setup.text)
        self.assertNotIn("Example Vendor", setup.text)
        self.assertEqual((await self.admin.post("/office/logout",data={"csrf":csrf})).status_code,303)
        self.assertEqual((await self.admin.get("/office/vendors")).status_code,303)
        self.assertEqual((await self.admin.post("/office/login",data=account)).status_code,303)
        self.assertEqual((await self.admin.get("/office/vendors")).status_code,200)
        self.assertEqual((await self.member.post("/attendance",json={})).status_code,403)
        self.assertEqual((await self.member.get("/health")).json(),{"ok":True})
