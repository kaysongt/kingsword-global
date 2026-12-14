"""Run the public Chicago API against a temporary database and simulated Breeze."""
from datetime import datetime
import unittest
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import pilot
import server
import test_office


class ArrivalTests(unittest.IsolatedAsyncioTestCase):
    client = test_office.ChicagoOfficeTests.client

    async def asyncSetUp(self):
        await test_office.ChicagoOfficeTests.asyncSetUp(self)
        self.db = server.app.state.db
        self.person = dict(first="Test", last="Guest", email="guest@example.test", device=str(uuid4()))
        self.clock = self.enterContext(patch("server.datetime"))
        self.clock.now.return_value = datetime(2026, 12, 20, 10, 0, tzinfo=server.CHICAGO)
        browser = self.enterContext(patch("server.get_browser", new_callable=AsyncMock))
        self.page = browser.return_value.new_context.return_value.new_page.return_value
        self.page.set_default_timeout = Mock()
        self.prepare = self.enterContext(patch("server.prepare_form", new_callable=AsyncMock))
        self.click = self.prepare.return_value.click

    async def send(self, path="attendance", **extra):
        return await self.member.post("/" + path, json={**self.person, **extra},
                                      headers={"origin": "https://kaysongt.github.io"})

    async def test_first_visit_retries_and_optional_welcome(self):
        saved = await self.send()
        self.assertEqual(saved.status_code, 200)
        self.assertTrue(saved.json()["saved"])
        self.assertEqual(saved.headers["access-control-allow-origin"], "https://kaysongt.github.io")
        self.assertEqual((await self.send()).json()["marker"], saved.json()["marker"])
        self.click.assert_awaited_once()
        receipt = saved.json()["receipt"]
        details = {"interest": "Yes - Expressed Interest"}
        self.assertEqual((await self.send("welcome", details=details, receipt=receipt,
                                         device=str(uuid4()))).status_code, 403)
        self.assertEqual((await self.send("welcome", receipt=receipt)).status_code, 422)
        for _ in range(2):
            self.assertEqual((await self.send("welcome", receipt=receipt, details=details)).json(),
                             {"saved": True})
        self.assertEqual(self.click.await_count, 2)
        self.assertEqual([c.args[1] for c in self.prepare.await_args_list], ["attendance", "welcome"])
        self.assertEqual(dict(self.db.execute("SELECT kind,total FROM office_form_totals")),
                         {"attendance": 1, "welcome": 1})
        self.assertEqual(set(self.db.execute("SELECT kind FROM ministry_inbox")),
                         {("Attendance match",), ("Welcome card review",)})
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM ministry_delivery").fetchone(), (0,))

    async def test_uncertain_confirmation_holds_duplicate_for_review(self):
        self.page.wait_for_url.side_effect = TimeoutError()
        for _ in range(2):
            self.assertEqual((await self.send()).status_code, 409)
        self.click.assert_awaited_once()
        self.assertIsNone(self.db.execute("SELECT total FROM office_form_totals").fetchone())
        self.assertIsNone(self.db.execute("SELECT pid FROM pilot_marks").fetchone())

    async def test_only_matched_sunday_arrival_creates_one_event_job(self):
        self.clock.now.return_value = datetime(2026, 12, 14, 10, 0, tzinfo=server.CHICAGO)
        self.assertEqual((await self.send()).status_code, 422)
        self.prepare.assert_not_awaited()
        self.clock.now.return_value = datetime(2026, 12, 20, 10, 0, tzinfo=server.CHICAGO)
        who = pilot.identity(server.app.state.key, "Test", "Guest", "guest@example.test")
        self.db.execute("INSERT INTO pilot_people VALUES('100','Test','Guest',?,'','')", (who,))
        self.db.execute("INSERT INTO pilot_roster SELECT id,'100' FROM pilot_groups")
        self.db.execute("INSERT INTO pilot_events VALUES('2026-12-20','123','Test service')")
        self.db.execute("INSERT INTO ministry_windows VALUES('2026-12-20','09:00','12:00')")
        for _ in range(2):
            self.assertTrue((await self.send()).json()["saved"])
        self.click.assert_awaited_once()
        self.assertEqual(self.db.execute("SELECT * FROM ministry_delivery").fetchall(),
                         [("2026-12-20", "100", "123", "Queued")])
        self.assertIsNone(self.db.execute("SELECT id FROM ministry_inbox").fetchone())
