"""Private and public workflows tested against disposable Chicago data and mocked Breeze only."""
from datetime import date, timedelta
from unittest.mock import patch
import unittest
import os
import engagement
import ministry
import planning
import pathway
import sundays
import test_ministry
from server import app


class ChicagoTools(unittest.IsolatedAsyncioTestCase):
    client = test_ministry.MinistryTests.client
    asyncSetUp = test_ministry.MinistryTests.asyncSetUp
    post = test_ministry.MinistryTests.post

    def profile(self):
        self.db.execute("INSERT INTO breeze_directory VALUES('10','Una','Example','hash','2026-01-01',NULL)")

    async def test_office_roles(self):
        paths = ["board","board?download=1","discover","audit","activity","series","deliveries",
                 "planner","resources","tag-preview?tag=1"]
        for path in paths:
            self.assertEqual((await self.member.get("/office/"+path)).status_code,303)
        for path in ("activity/refresh","board/review","resources/tag","series","discover","contact/1","deliveries"):
            self.assertEqual((await self.admin.post("/office/"+path,data={"csrf":"invalid"})).status_code,403)
        self.db.execute("UPDATE office_members SET role='leader'")
        for path in paths:
            self.assertEqual((await self.admin.get("/office/"+path)).status_code,403)
        self.assertNotIn("Breeze tools",(await self.admin.get("/office")).text)

    async def test_cohorts_and_privacy(self):
        self.profile()
        self.db.execute("INSERT INTO breeze_history VALUES('9','2026-01-11','10')")
        self.db.execute("INSERT INTO pilot_marks(day,pid,confirmed) VALUES('2026-01-11','10',1)")
        start,end=date(2026,1,1),date(2026,1,31)
        before=engagement.report(self.db,start,end)
        self.assertEqual(before["returns"][0],(30,0,0,0,1))
        self.assertEqual(before["weekly"][1][2],1)
        self.assertEqual((await self.post("board/review",day="2026-01-04",review="verified")).status_code,422)
        for day in ("04","11","18","25"):
            d="2026-01-"+day
            self.db.execute("INSERT INTO breeze_history VALUES(?,?,?)",("1"+day,d,"11"))
            self.assertEqual((await self.post("board/review",day=d,review="verified")).status_code,303)
        self.assertEqual(engagement.report(self.db,start,end)["returns"][0],(30,1,1,0,0))
        csv=(await self.admin.get("/office/board?month=2026-01&download=1")).text
        self.assertNotIn("Una",csv)
        self.assertNotIn("@",csv)
        self.assertIn("30,1,1,0,0",csv)
        self.assertIn("100%",(await self.admin.get("/office/board?month=2026-01")).text)
        self.assertEqual((await self.admin.get("/office/board?month=9999-01")).status_code,422)
        await self.post("board/review",day="2026-01-11",review="reopen")
        self.assertEqual(engagement.report(self.db,start,end)["returns"][0],(30,0,0,0,1))

    async def test_directory_and_actions(self):
        self.profile()
        self.assertIn("Una Example",(await self.admin.get("/office/discover?segment=welcome")).text)
        self.db.execute("INSERT INTO pilot_groups(name) VALUES('Community')")
        request=dict(pid="10",segment="welcome",action="join",group="2")
        self.assertEqual((await self.post("discover",**request)).status_code,422)
        self.assertEqual((await self.post("discover",approved="yes",**request)).status_code,303)
        self.assertEqual(self.db.execute("SELECT * FROM pilot_roster").fetchall(),[(2,"10")])
        self.assertEqual(self.db.execute("SELECT identity FROM pilot_people").fetchone(),("hash",))
        self.assertEqual(self.db.execute("SELECT kind FROM ministry_pathway").fetchone(),("visit",))
        for _ in range(2):
            await self.post("discover",pid="10",segment="welcome",action="task")
        self.assertEqual(self.db.execute("SELECT count(*) FROM ministry_inbox").fetchone(),(1,))
        self.assertEqual((await self.post("contact/1",revision=0,outcome="Attempted")).status_code,303)
        self.assertEqual((await self.post("contact/1",revision=0,outcome="Attempted")).status_code,422)
        self.assertIn("Tried to reach them",(await self.admin.get("/office/inbox")).text)
        self.assertEqual((await self.post("contact/1",revision=1,outcome="Declined")).status_code,303)
        self.assertIn("Declined further contact",(await self.admin.get("/office/inbox?state=complete")).text)
        self.assertIn("follow-up Declined",(await self.admin.get("/office/audit")).text)

    async def test_daily_refresh_and_care(self):
        self.profile()
        now=ministry.today()
        last=now-timedelta(days=(now.weekday()+1)%7)
        prior=last-timedelta(days=7)
        self.db.execute("INSERT INTO pilot_people VALUES('10','Una','Example','hash','','')")
        self.db.execute("INSERT INTO pilot_roster VALUES(1,'10')")
        for day in (last,prior):
            self.db.execute("INSERT INTO ministry_expected VALUES(1,?,'10')",(str(day),))
            self.db.execute("INSERT INTO ministry_coverage VALUES(1,?,1)",(str(day),))
        self.assertTrue(sundays.care_review(self.db,last))
        self.db.execute("INSERT INTO breeze_imports VALUES('abc','full',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,'Review','{}')")
        def remote(path,**params):
            if path=="forms/list_form_entries":
                return [dict(person_id="10",form_id=params["form_id"],created_on=str(prior))]
            if path=="events":
                return [dict(id=333,start_datetime=str(last),name="Sunday Service")]
            if path=="events/attendance/list":
                return [dict(instance_id=333,person_id="10")]
            raise AssertionError(path)
        with patch.dict(os.environ,BREEZE_API_KEY="test"),patch("breeze_attendance.api",side_effect=remote) as mock:
            self.assertTrue(engagement.schedule(app))
            self.assertFalse(engagement.schedule(app))
            await app.state.import_task
            self.assertFalse(engagement.schedule(app))
            self.assertEqual(mock.await_count,4)
        self.assertFalse(sundays.care_review(self.db,last))
        self.assertEqual(self.db.execute("SELECT signup FROM breeze_directory").fetchone(),(str(prior),))
        self.assertIn(str(last),(await self.admin.get("/office/activity")).text)
        with patch("breeze_attendance.api",side_effect=ValueError("Unavailable")):
            await engagement.read_activity(app)
        self.assertEqual(self.db.execute("SELECT pid FROM breeze_history").fetchone(),("10",))
        self.assertEqual(self.db.execute("SELECT signup FROM breeze_directory").fetchone(),(str(prior),))

    async def test_series_and_collision(self):
        today=ministry.today()
        args=dict(first=str(today),audience="Opted in",kind="devotional",
                  readings="Subject,Body\nFirst,Hello\nSecond,\"A reading, today\"")
        self.assertIn("A reading, today",(await self.post("series",**args)).text)
        self.assertIsNone(self.db.execute("SELECT 1 FROM ministry_messages").fetchone())
        for code in [303,422]:
            self.assertEqual((await self.post("series",**args,action="save",reviewed="yes")).status_code,code)
        self.assertEqual(self.db.execute("SELECT state FROM ministry_messages").fetchall(),[("Draft",)]*2)
        tsv="\n".join(f"Day {i}\tHello, Chicago" for i in range(31))
        self.assertEqual(len(planning.sequence(tsv,str(today),"devotional","Subscribers")),31)
        with self.assertRaises(ValueError):
            planning.sequence(tsv+"\nOne\tTwo",str(today),"devotional","Subscribers")
        self.assertIn("Preview dates",(await self.admin.get("/office/series")).text)

    async def test_calendar_and_private_events(self):
        d=ministry.today()+timedelta(days=1)
        with patch("breeze_attendance.api",return_value=[dict(id=432,name="Internal leadership",start_datetime=str(d)+" 19:45:00")]):
            response=await self.admin.get("/office/planner")
            self.assertIn("Internal leadership",response.text)
            self.assertIn("Prepare public listing",response.text)
        with patch.dict(os.environ,BREEZE_API_KEY="test"),patch("breeze_attendance.api") as mock:
            mock.side_effect=[[dict(id=432,name="Team",start_datetime=str(d))],
                              [dict(id=19,name="Hospitality",quantity=3)],[dict(instance_id=432,role_ids=["19"])]]
            self.assertIn("<td>2</td>",(await self.admin.get(f"/office/sundays/volunteers?day={d}&instance=432")).text)
        self.db.execute("INSERT INTO ministry_events VALUES(1,?,?,?,?)",("Welcome, day\r\nATTENDEE:wrong",str(d)+"T13:00","Chicago",""))
        cal=(await self.member.get("/ministry/events.ics")).text
        self.assertIn("DTSTART",cal)
        self.assertNotIn("Internal leadership",cal)
        self.assertNotIn("\nATTENDEE",cal)
        self.assertIn("events.ics",(await self.member.get("/ministry/events")).text)
        self.assertIn("Water baptism",(await self.member.get("/ministry/request/growth")).text)

    async def test_tag_creation_duplicate_guard_and_preview(self):
        self.profile()
        self.db.execute("INSERT INTO pilot_groups(name) VALUES('Connect')")
        tag=[dict(id=42,name=pathway.MILESTONES['visit'])]
        with patch("breeze_attendance.api") as mock:
            mock.side_effect=[[],tag,tag,tag,tag,tag,[dict(id=10)]]
            for _ in range(2):
                self.assertEqual((await self.post("resources/tag",kind="visit",create="yes")).status_code,303)
            self.assertEqual(sum(a.args[0]=="tags/add_tag" for a in mock.await_args_list),1)
            self.assertIn("Compare verified",(await self.admin.get("/office/resources?kind=tags")).text)
            self.assertIn("Una Example",(await self.admin.get("/office/tag-preview?tag=42&group=2")).text)
        self.assertIsNone(self.db.execute("SELECT 1 FROM pilot_roster").fetchone())
        with patch("breeze_attendance.api",return_value=[dict(id=1,name="Approved form",url_slug="form-1")]):
            self.assertIn("/form/form-1",(await self.admin.get("/office/resources")).text)

    async def test_pause_holds_queued_arrivals(self):
        import service_window
        day=str(sundays.upcoming())
        self.db.execute("INSERT INTO pilot_people VALUES('10','Una','Example','key','','')")
        self.db.execute("INSERT INTO pilot_roster VALUES(1,'10')")
        self.db.execute("INSERT INTO pilot_events VALUES(?,'952','Sunday Service')",(day,))
        self.db.execute("INSERT INTO ministry_windows VALUES(?,'09:00','12:00')",(day,))
        self.db.execute("INSERT INTO ministry_delivery VALUES(?,'10','952','Queued')",(day,))
        self.assertIn("1 of 1 people",(await self.admin.get("/office/service-window")).text)
        with patch("breeze_attendance.api") as api:
            self.assertEqual((await self.post("service-window",day=day,action="pause")).status_code,303)
            await service_window.deliver_one(self.db)
            api.assert_not_called()
        self.assertEqual(self.db.execute("SELECT state FROM ministry_delivery").fetchone(),("Needs review",))
        self.assertIsNone(self.db.execute("SELECT * FROM ministry_windows").fetchone())

    async def test_pending_is_read_only(self):
        self.db.execute("INSERT INTO pilot_people VALUES('10','Una','Example',NULL,'','')")
        self.db.execute("INSERT INTO pilot_events VALUES('2026-01-04','952','Worship')")
        self.db.execute("INSERT INTO ministry_delivery VALUES('2026-01-04','10','952','Needs review')")
        self.assertIn('Una Example',(await self.admin.get("/office/deliveries")).text)
        with patch("breeze_attendance.api") as mock:
            mock.side_effect=[[dict(instance_id=200,person_id=10)],[dict(instance_id=952,person_id=10)]]
            for code in (422,303):
                self.assertEqual((await self.post("deliveries",pid="10",day="2026-01-04")).status_code,code)
            self.assertEqual([x.args[0] for x in mock.await_args_list],["events/attendance/list"]*2)
        self.assertEqual(self.db.execute("SELECT state FROM ministry_delivery").fetchone(),("Confirmed",))
