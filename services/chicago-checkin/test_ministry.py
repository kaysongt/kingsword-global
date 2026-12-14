"""Exercise Chicago's public and office workflows against a disposable database."""
import os
import re
import unittest
from datetime import date,datetime,timedelta
from unittest.mock import patch,AsyncMock

import ministry
import pilot
import service_window
import sundays
import test_office
from server import app

class MinistryTests(unittest.IsolatedAsyncioTestCase):
    client=test_office.ChicagoOfficeTests.client

    async def asyncSetUp(self):
        await test_office.ChicagoOfficeTests.asyncSetUp(self)
        await self.admin.post("/office/activate",data={"email":"office@example.test","code":"test-secret","password":self.password})
        self.db=app.state.db
        self.csrf=re.search(r'name="csrf" value="([^"]+)"',(await self.admin.get("/office")).text)[1]
        self.gid=self.db.execute("SELECT id FROM pilot_groups").fetchone()[0]

    async def post(self,path,**data):
        return await self.admin.post("/office/"+path,data={"csrf":self.csrf,**data})

    async def test_calendar_readiness_is_private_and_never_writes_attendance(self):
        self.assertEqual((await self.member.post("/office/calendar-check")).status_code, 303)
        sunday = sundays.upcoming()
        previous = sunday - timedelta(days=7)
        with patch.dict(os.environ, BREEZE_API_KEY="test"), patch("breeze_attendance.api") as api:
            api.return_value = [{"id": "105", "start_datetime": f"{sunday} 10:00:00",
                                 "name": "Private service name"}]
            self.assertEqual((await self.post("calendar-check")).status_code, 303)
            api.assert_awaited_once_with("events", start=str(previous), end=str(sunday))
            result = await self.admin.get("/office")
            self.assertIn("1 Sunday event found", result.text)
            self.assertNotIn("Private service name", result.text)
            api.return_value = []
            await self.post("calendar-check")
            self.assertIn("No events found", (await self.admin.get("/office")).text)
            api.return_value = {"error": "unauthorized"}
            with self.assertLogs("uvicorn.error", level="WARNING"):
                await self.post("calendar-check")
            self.assertIn("event list was unavailable", (await self.admin.get("/office")).text)
            self.assertEqual(self.db.execute("SELECT COUNT(*) FROM ministry_delivery").fetchone()[0], 0)

    async def test_requests_permissions_and_publication(self):
        for kind in ministry.REQUESTS:
            self.assertEqual((await self.member.get("/ministry/request/"+kind)).status_code,200)
        for path in ["inbox","sundays","ministry","pathway","briefing","finance","messages/calendar","service-window"]:
            self.assertEqual((await self.member.get("/office/"+path)).status_code,303)
        contact={"name":"Fictional Guest","email":"guest@example.test","choice":"Online","consent":"yes"}
        self.assertEqual((await self.member.post("/ministry/request/group",data={**contact,"consent":""})).status_code,422)
        self.assertEqual((await self.member.post("/ministry/request/group",data=contact,headers={"origin":"null"})).status_code,403)
        for i in range(2):
            self.assertEqual((await self.member.post("/ministry/request/group",data=contact)).status_code,303)
        row=self.db.execute("SELECT id,owner,due FROM ministry_inbox").fetchall()
        self.assertEqual(len(row),1)
        item,owner,due=row[0]
        self.assertEqual(owner,"office@example.test")
        self.assertIn("Fictional Guest",(await self.admin.get("/office/inbox")).text)
        self.assertEqual((await self.post(f"inbox/{item}",owner=owner,state="Complete",due=due)).status_code,303)
        self.assertNotIn("Fictional Guest",(await self.admin.get("/office/inbox")).text)
        self.assertIn("Fictional Guest",(await self.admin.get("/office/inbox?state=complete")).text)
        self.assertEqual((await self.post("ministry/form",kind="group",url="https://different.example/form/g")).status_code,422)
        native="https://kingswordchicago.breezechms.com/form/abc"
        self.assertEqual((await self.post("ministry/form",kind="group",url=native)).status_code,303)
        self.assertEqual((await self.member.get("/ministry/request/group")).headers["location"],native)
        starts=(ministry.today()+timedelta(days=1)).isoformat()+"T18:00"
        self.assertEqual((await self.post("ministry/event",title="Sample class",place="Office",url=native,starts=starts)).status_code,303)
        html=(await self.member.get("/ministry/events")).text
        self.assertIn("Sample class",html)
        self.assertNotIn("Fictional Guest",html)
        self.assertIn(native,html)
        self.assertEqual((await self.post("ministry/event",unpublish="1")).status_code,303)
        self.assertNotIn("Sample class",(await self.member.get("/ministry/events")).text)

    async def test_roles_and_finance(self):
        await self.post("access",action="invite",email="leader@example.test",role="leader")
        invite=await self.post("access",action="invite",email="leader@example.test",role="leader")
        code=re.search("<code>(.+?)</code>",invite.text)[1]
        await self.member.post("/office/activate",data={"email":"leader@example.test","code":code,"password":self.password})
        for path in ("inbox","ministry","briefing","finance","pathway","sundays","messages/calendar"):
            self.assertEqual((await self.member.get("/office/"+path)).status_code,403)
        self.assertEqual((await self.admin.get("/office/finance")).status_code,403)
        with patch.dict(os.environ,CHICAGO_FINANCE_READERS="office@example.test"):
            self.assertEqual((await self.post("finance",source="Sample collection",fund="General",verified="yes")).status_code,303)
            self.assertIn("Sample collection",(await self.admin.get("/office/finance")).text)
        self.assertNotIn("Sample collection",(await self.admin.get("/office")).text)

    async def test_sundays_and_retries(self):
        first=date(2026,11,15)
        second=first+timedelta(days=7)
        who=pilot.identity(app.state.key,"Sample","Person","person@example.test")
        self.db.execute("INSERT INTO pilot_people VALUES('100','Sample','Person',?,'','')",(who,))
        self.db.execute("INSERT INTO pilot_roster VALUES(?,'100')",(self.gid,))
        for d in (first,second):
            with patch("sundays.today",return_value=d):
                where=f"sundays/coverage/{self.gid}"
                self.assertEqual((await self.post(where,day=str(d),action="prepare")).status_code,303)
                self.assertEqual((await self.post(where,day=str(d),action="close")).status_code,422)
                self.assertEqual((await self.post(where,day=str(d),action="close",verified="yes")).status_code,303)
        self.assertEqual(len(sundays.care_review(self.db,second)),1)
        self.assertEqual(sundays.care_review(self.db,second+timedelta(days=7)),[])
        pilot.match_submission(self.db,str(second),who)
        self.assertEqual(sundays.care_review(self.db,second),[])
        self.db.execute("INSERT INTO pilot_events VALUES(?, '875','Sample service')",(str(second),))
        self.db.execute("INSERT INTO ministry_windows VALUES(?,'09:00','12:00')",(str(second),))
        service_window.enqueue(self.db,datetime.combine(second,datetime.strptime("08:59","%H:%M").time()),who)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM ministry_delivery").fetchone()[0],0)
        service_window.enqueue(self.db,datetime.combine(second,datetime.strptime("10:00","%H:%M").time()),who)
        with patch("breeze_attendance.api",new_callable=AsyncMock) as api:
            api.side_effect=[[],{"id":"100","first_name":"Sample","last_name":"Person"},ValueError("timeout")]
            await service_window.deliver_one(self.db)
            await service_window.deliver_one(self.db)
            self.assertEqual(api.await_count,3)
            self.assertEqual(self.db.execute("SELECT state FROM ministry_delivery").fetchone()[0],"Needs review")
        self.assertEqual((await self.post("sundays/plan",day=str(second),save="day",outline="Worship and word")).status_code,303)
        self.assertIn("Worship and word",(await self.admin.get("/office/sundays?day="+str(second))).text)

    async def test_pathway_drafts_and_dates(self):
        with patch("breeze_attendance.api",new_callable=AsyncMock) as api:
            api.return_value=[{"id":"42","first_name":"Local","last_name":"Example"}]
            self.assertEqual((await self.post("pathway/tag",tag="4",group=str(self.gid))).status_code,303)
            api.return_value=[{"person_id":"42","form_id":"729562","created_on":"2026-11-22 14:00:00"},
                              {"person_id":None,"form_id":"729562"}]
            self.assertEqual((await self.post("pathway/forms",kind="connect")).status_code,303)
            self.assertEqual(self.db.execute("SELECT kind,pid,day FROM ministry_pathway").fetchall(),[("connect","42","2026-11-22")])
            self.assertEqual(self.db.execute("SELECT connect FROM pilot_people").fetchone()[0],"")
            self.assertIn("1 entries",(await self.admin.get("/office/pathway")).text)
        args=dict(kind="devotional",day="2026-12-06",subject="A reading",body="Read together.",audience="Consenting adults")
        self.assertEqual((await self.post("messages/calendar",**args)).status_code,303)
        self.assertEqual((await self.post("messages/calendar",id="1",state="Scheduled in Breeze")).status_code,303)
        self.assertEqual((await self.post("messages/calendar",**args)).status_code,422)
        self.assertIn("A reading",(await self.admin.get("/office/messages/calendar")).text)

    async def test_milestones_and_children_desk(self):
        self.db.execute("INSERT INTO pilot_people VALUES('81','Test','Person',NULL,'yes','')")
        self.db.execute("INSERT INTO pilot_roster VALUES(?,'81')",(self.gid,))
        self.assertIn("Test Person",(await self.admin.get("/office/milestones?kind=attended")).text)
        self.assertNotIn("Test Person",(await self.admin.get("/office/milestones?kind=trained")).text)
        with patch("breeze_attendance.api",new_callable=AsyncMock) as api:
            api.side_effect=[[{"id":"921","name":"Chicago · Connect attended"}],[],True]
            self.assertEqual((await self.post("milestones",kind="attended",tag="921",pid="81")).status_code,303)
            self.assertEqual(api.await_args_list[-1].kwargs,{"person_id":"81","tag_id":"921"})
            self.assertEqual((await self.post("milestones",kind="trained",tag="921",pid="81")).status_code,422)
            self.assertEqual(api.await_count,3)
        day="2026-12-06"
        self.assertEqual((await self.post("sundays/children",day=day,room="Desk A",paired="yes",station="yes")).status_code,303)
        self.assertEqual(self.db.execute("SELECT room,paired,station,pickup FROM ministry_desks").fetchone(),("Desk A",1,1,0))
        self.assertIn("Desk A",(await self.admin.get("/office/sundays?day="+day)).text)
