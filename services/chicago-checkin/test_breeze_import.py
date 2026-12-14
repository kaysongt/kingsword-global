from datetime import datetime, timedelta
import json
import os
import re
import unittest
from unittest.mock import patch
import breeze_import as sync
import test_office
from server import app


class ImportTests(unittest.IsolatedAsyncioTestCase):
    client = test_office.ChicagoOfficeTests.client

    async def asyncSetUp(self):
        await test_office.ChicagoOfficeTests.asyncSetUp(self)
        self.db = app.state.db
        self.assertEqual((await self.admin.post("/office/activate", data={
            "email": "office@example.test", "code": "test-secret", "password": self.password})).status_code,303)
        csrf = re.search('name="csrf" value="([^"]+)"',(await self.admin.get("/office/access")).text)[1]
        self.action = {"csrf":csrf,"scope":"pilot"}
        self.profiles = [
            dict(id="11", first_name="Office",last_name="Person",details={"71":[{"address":"OFFICE@example.test"}]}),
            dict(id="12", first_name="Group",last_name="Guest",email="other@example.test"),
            dict(id="13", first_name="Former",last_name="Contact",archived=True)]
        day = datetime.now(sync.LOCAL).date()
        self.date = str(day-timedelta(days=(day.weekday()+1)%7))
        async def response(resource, **kwargs):
            if resource == 'people':
                return self.profiles
            if resource == 'forms/list_form_entries':
                self.assertEqual(kwargs['details'],0)
                return [dict(form_id=kwargs['form_id'],person_id='11',created_on=d) for d in
                        ('2025-06-06 04:05:06','2025-01-01 04:05:06')] + [dict(form_id=kwargs['form_id'],person_id=None)]
            if resource == 'events':
                return [{"name":"SG-Sunday", "start_datetime":self.date+" 10:00:00","id":"91"}]
            if resource == 'events/attendance/list':
                return [dict(person_id=pid,instance_id="91") for pid in ("11","11","12")]
            self.fail("Unexpected Breeze request")
        self.api = self.enterContext(patch("breeze_attendance.api", side_effect=response))
        self.enterContext(patch.dict(os.environ, BREEZE_API_KEY="test"))

    async def test_pilot_private_and_repeatable(self):
        with self.assertLogs("uvicorn.error",level="INFO") as log:
            await sync.run(app,"sample1","pilot")
        self.assertNotIn("office@example.test",str(log.output))
        self.assertNotIn("Group Guest",str(log.output))
        self.assertEqual(self.db.execute("SELECT pid,visit,signup FROM breeze_directory").fetchall(),
                         [("11","2025-01-01","2025-01-01")])
        self.assertEqual(self.db.execute("SELECT pid FROM pilot_roster").fetchall(),[("11",)])
        self.assertEqual(self.db.execute("SELECT pid,connect,training FROM pilot_people").fetchall(),[("11","","")])
        self.assertIsNone(self.db.execute("SELECT * FROM pilot_marks").fetchone())
        self.assertEqual(self.db.execute("SELECT * FROM breeze_history").fetchall(),[("91",self.date,"11")])
        self.assertEqual(self.api.await_count,5)
        await sync.run(app,"sample1","pilot")
        self.assertEqual(self.api.await_count,5)
        self.db.execute("UPDATE pilot_people SET connect='yes'")
        await sync.run(app,"sample2","pilot")
        self.assertEqual(self.db.execute("SELECT connect FROM pilot_people").fetchall(),[("yes",)])
        self.assertEqual(self.db.execute("SELECT count(*) FROM breeze_history").fetchone(),(1,))
        result = await self.admin.get("/office/breeze")
        self.assertEqual(result.status_code,200)
        self.assertIn("Office Person",result.text)
        self.assertNotIn("Group Guest",result.text)
        self.assertEqual((await self.member.get("/office/breeze")).status_code,303)
        self.assertEqual((await self.member.post("/office/breeze",data=self.action)).status_code,303)
        self.assertEqual((await self.admin.post("/office/breeze",data={"scope":"full"})).status_code,403)
        self.db.execute("UPDATE office_members SET role='leader'")
        self.assertEqual((await self.admin.get("/office/breeze")).status_code,403)
        self.assertEqual((await self.admin.post("/office/breeze",data=self.action)).status_code,403)

    async def test_directory_separate_and_invalid_response_preserves_data(self):
        self.assertEqual((await self.admin.post("/office/breeze",data={**self.action,"scope":"full"})).status_code,303)
        await app.state.import_task
        self.assertEqual(self.db.execute("SELECT count(*) FROM breeze_directory").fetchone(),(2,))
        self.assertEqual(self.db.execute("SELECT count(*) FROM pilot_roster").fetchone(),(1,))
        self.assertNotIn("Group Guest",(await self.admin.get("/office/breeze?q=office")).text)
        self.assertIn("Group Guest",(await self.admin.get("/office/breeze?q=Guest")).text)
        self.profiles.append(self.profiles[0])
        with self.assertLogs("uvicorn.error",level="WARNING"):
            await sync.run(app,"failed1","full")
        self.assertEqual(self.db.execute("SELECT state FROM breeze_imports WHERE job='failed1'").fetchone(),("Failed",))
        self.assertEqual(self.db.execute("SELECT count(*) FROM breeze_directory").fetchone(),(2,))

    async def test_nonunique_emails_and_unlinked_entries(self):
        self.profiles[1]["email"] = "office@example.test"
        await sync.run(app,"sample3","pilot")
        self.assertIsNone(self.db.execute("SELECT * FROM pilot_roster").fetchone())
        self.assertIsNone(self.db.execute("SELECT * FROM breeze_directory").fetchone())
        report = json.loads(self.db.execute("SELECT report FROM breeze_imports").fetchone()[0])
        self.assertEqual(report["visit"],dict(total=3,unlinked=1,linked=0))
        self.assertEqual(report["matches"],0)
        self.assertTrue(report["issues"])

    async def test_verified_pilot_id_and_name_do_not_change_signin_or_invent_email(self):
        import hashlib
        self.profiles[0].pop("details")
        expected = hashlib.sha256("\0".join(("office@example.test","11","office","person")).encode()).hexdigest()
        with patch.dict(os.environ,CHICAGO_PILOT_PROFILE_HASH=expected):
            await sync.run(app,"named1","directory")
            self.assertEqual(self.db.execute("SELECT pid,identity FROM pilot_people").fetchall(),[("11",None)])
            self.assertEqual(self.db.execute("SELECT pid FROM pilot_roster").fetchall(),[("11",)])
            self.assertEqual(self.db.execute("SELECT count(*) FROM office_members").fetchone(),(1,))
            self.assertEqual(self.db.execute("SELECT count(*) FROM breeze_directory").fetchone(),(2,))
            self.assertIsNone(self.db.execute("SELECT match_key FROM breeze_directory WHERE pid='12'").fetchone()[0])
            self.assertEqual(self.db.execute("SELECT pid FROM breeze_history").fetchall(),[("11",)])
            self.assertEqual(sync.select_people({"11": ("Someone","Else",set())},{"office@example.test"},b"x","pilot")[1],set())

    async def test_history_resumes_and_deduplicates_people_per_sunday(self):
        from datetime import date
        await sync.run(app, "recent", "full")
        async def history(resource, **kwargs):
            if resource=="events":
                if kwargs["start"]=="2023-01-01":
                    return [dict(id=k,name=name,start_datetime="2023-10-01 10:00:00") for k,name in
                            (("72","SG-Sunday"),("73","Sunday Service"),("74","Children's Sunday Service"))]
                return []
            if resource=="events/attendance/list":
                self.assertIn(kwargs["instance_id"],("72","73"))
                return [dict(instance_id=kwargs["instance_id"],person_id=pid) for pid in ("11","11","999")]
            self.fail("Must only read Breeze")
        self.api.side_effect = history
        self.api.reset_mock()
        with self.assertLogs("uvicorn.error",level="INFO"):
            await sync.backfill(self.db,date(2025,2,9))
        count = self.api.await_count
        self.assertEqual(count,14)
        await sync.backfill(self.db,date(2025,2,9))
        self.assertEqual(self.api.await_count,count)
        report = sync.history_status(self.db)
        self.assertEqual((report["checked"],report["visits"],report["days"],report["listed"]),(2,3,2,4))
        page = await self.admin.get("/office/breeze")
        self.assertIn("2023-10-01",page.text)
        self.assertIn("2 of 2 services read",page.text)
        self.assertNotIn("999",page.text.split("<table>")[-1].split("</table>")[0])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM pilot_marks").fetchone(),(0,))

    async def test_other_events_are_not_worship_attendance(self):
        self.db.execute("INSERT INTO breeze_years VALUES('2023-01-01','2023-12-31',1,0)")
        self.api.side_effect = [[{"id":"123","start_datetime":"2023-04-02 13:00:00","name":"Volunteer meeting"}],
                                [{"instance_id":"123","person_id":"99"}]]
        await sync.review_other_dates(self.db)
        await sync.review_other_dates(self.db)
        self.assertEqual(self.api.await_count,2)
        self.assertEqual(self.db.execute("SELECT * FROM breeze_review_days").fetchall(),[("2023-04-02",1)])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM breeze_history").fetchone(),(0,))
