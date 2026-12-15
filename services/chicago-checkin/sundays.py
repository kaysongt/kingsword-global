"""Prepare dated services and review attendance only for covered group rosters."""
from datetime import date, timedelta
import os
from collections import Counter

from fastapi import APIRouter, Request

import breeze_attendance as breeze
from ministry import today
from office import fields, redirect, render, require_office
from pilot import audit, group_for, invalid, service_day, transaction

router=APIRouter(prefix="/office")
DEFAULT_ORDER = """Welcome and opening prayer
Praise and worship
Confession and Scripture
Teaching
Prayer and response
Announcements and dismissal"""


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS ministry_desks(day TEXT PRIMARY KEY,room TEXT NOT NULL,
            paired INTEGER NOT NULL,station INTEGER NOT NULL,pickup INTEGER NOT NULL,actor TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS ministry_plans(day TEXT PRIMARY KEY, outline TEXT NOT NULL, actor TEXT NOT NULL);
    """)


def upcoming():
    current=today()
    return current+timedelta(days=(6-current.weekday())%7)


@router.get("/sundays")
async def sundays(request: Request, day: str|None=None):
    user=require_office(request)
    if not user:
        return redirect("/login")
    db=request.app.state.db
    try:
        selected=date.fromisoformat(day) if day else upcoming()
        if selected.weekday()!=6:
            raise ValueError()
    except ValueError:
        return invalid(user,"Choose a Sunday.","/office/sundays")
    day=selected.isoformat()
    groups=db.execute("""SELECT g.id,g.name,c.closed,(SELECT COUNT(*) FROM ministry_expected e WHERE
        e.gid=g.id AND e.day=?) FROM pilot_groups g LEFT JOIN ministry_coverage c ON c.gid=g.id AND c.day=?
        ORDER BY g.name""",(day,day)).fetchall()
    plans=dict(db.execute("SELECT day,outline FROM ministry_plans WHERE day IN (?, 'template')",(day,)))
    return render("ministry_sunday.html",user=user,day=day,groups=groups,calendar=today().isoformat(),
                  upcoming=upcoming().isoformat(),plan=plans.get(day,plans.get("template",DEFAULT_ORDER)),
                  saved=day in plans,desk=db.execute("SELECT room,paired,station,pickup FROM ministry_desks WHERE day=?",(day,)).fetchone())


@router.post("/sundays/plan")
async def save_plan(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user,max_bytes=16000)
    try:
        selected=date.fromisoformat(data.get("day",""))
        outline=data.get("outline","").strip()
        if selected.weekday()!=6 or not 1<=len(outline)<=3000 or data.get("save") not in {"day","template"}:
            raise ValueError()
    except ValueError:
        return invalid(user,"Choose a Sunday and enter a service outline of up to 3,000 characters.","/office/sundays")
    key=selected.isoformat() if data["save"]=="day" else "template"
    request.app.state.db.execute("""INSERT INTO ministry_plans VALUES(?,?,?) ON CONFLICT(day)
        DO UPDATE SET outline=excluded.outline,actor=excluded.actor""",(key,outline,user["email"]))
    return redirect("/sundays?day="+selected.isoformat())


@router.post("/sundays/coverage/{gid}")
async def coverage(request: Request,gid:int):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    db=request.app.state.db
    group_for(db,user,gid)
    try:
        day=date.fromisoformat(data.get("day",""))
        if day.weekday()!=6:
            raise ValueError()
    except ValueError:
        return invalid(user,"Choose a Sunday.","/office/sundays")
    d=day.isoformat()
    action=data.get("action")
    with transaction(db):
        existing=db.execute("SELECT closed FROM ministry_coverage WHERE gid=? AND day=?",(gid,d)).fetchone()
        if action=="prepare" and not existing and today()<=day<=upcoming():
            members=db.execute("SELECT pid FROM pilot_roster WHERE gid=?",(gid,)).fetchall()
            if not members:
                return invalid(user,"Add the expected roster before preparing coverage.","/office/sundays")
            db.execute("INSERT INTO ministry_coverage VALUES(?,?,0)",(gid,d))
            db.executemany("INSERT INTO ministry_expected VALUES(?,?,?)",[(gid,d,pid) for pid, in members])
        elif action in {"close","reopen"} and existing and day<=today():
            if action=="close" and data.get("verified")!="yes":
                return invalid(user,"Confirm you checked the entire expected roster against this service.","/office/sundays")
            db.execute("UPDATE ministry_coverage SET closed=? WHERE gid=? AND day=?",(int(action=="close"),gid,d))
        else:
            return invalid(user,"Prepare a roster before or on this Sunday. Close it only after verifying the service.","/office/sundays")
        audit(db,user,gid,d,"Sunday coverage "+action)
    return redirect("/sundays?day="+d)


def care_review(db,day):
    previous=(day-timedelta(days=7)).isoformat()
    current=day.isoformat()
    return db.execute("""SELECT DISTINCT p.pid,p.first,p.last FROM ministry_expected e
        JOIN ministry_expected prior ON prior.gid=e.gid AND prior.pid=e.pid AND prior.day=?
        JOIN ministry_coverage c ON c.gid=e.gid AND c.day=e.day AND c.closed=1
        JOIN ministry_coverage pc ON pc.gid=e.gid AND pc.day=prior.day AND pc.closed=1
        JOIN pilot_roster active ON active.pid=e.pid AND active.gid=e.gid JOIN pilot_people p ON p.pid=e.pid
        WHERE e.day=? AND NOT EXISTS(SELECT 1 FROM pilot_marks m WHERE m.pid=e.pid AND m.day IN (?,?)
            AND (m.web OR m.observed OR m.confirmed))
        AND NOT EXISTS(SELECT 1 FROM breeze_history h WHERE h.pid=e.pid AND h.day IN (?,?))
        AND NOT EXISTS(SELECT 1 FROM ministry_delivery d WHERE d.pid=e.pid AND d.day IN (?,?))
        ORDER BY p.last,p.first""",(previous,current,previous,current,previous,current,previous,current)).fetchall()


@router.get("/briefing")
async def briefing(request: Request,day: str|None=None):
    user=require_office(request)
    if not user:
        return redirect("/login")
    try:
        end=service_day(day)
    except ValueError as exc:
        return invalid(user,str(exc),"/office/briefing")
    db=request.app.state.db
    start=(end-timedelta(days=6)).isoformat()
    d=end.isoformat()
    totals=dict(db.execute("SELECT kind,SUM(total) FROM office_form_totals WHERE day BETWEEN ? AND ? GROUP BY kind",(start,d)))
    sources=db.execute("""SELECT COUNT(*),COALESCE(SUM(confirmed),0),COALESCE(SUM((web OR observed) AND NOT confirmed),0)
        FROM pilot_marks WHERE day=?""",(d,)).fetchone()
    covers=db.execute("SELECT COUNT(*) FROM ministry_coverage WHERE day=? AND closed=1",(d,)).fetchone()[0]
    inbox=db.execute("""SELECT kind,COUNT(*) FROM ministry_inbox WHERE state!='Complete' AND day BETWEEN ? AND ?
        GROUP BY kind ORDER BY kind""",(start,d)).fetchall()
    duplicates=db.execute("""SELECT p.first,p.last,COUNT(*) FROM pilot_people p WHERE p.identity IS NOT NULL
        AND EXISTS(SELECT 1 FROM pilot_roster r WHERE r.pid=p.pid) GROUP BY p.identity HAVING COUNT(*)>1""").fetchall()
    return render("ministry_briefing.html",user=user,day=d,start=start,totals=totals,sources=sources,
                  covers=covers,care=care_review(db,end),inbox=inbox,duplicates=duplicates)


@router.get("/sundays/volunteers")
async def volunteer_roles(request: Request,day: str,instance: str=""):
    user=require_office(request)
    if not user:
        return redirect("/login")
    try:
        selected=date.fromisoformat(day)
        if abs((selected-today()).days)>730:
            raise ValueError()
    except ValueError:
        return invalid(user,"Choose a date within two years.","/office/sundays")
    events={}
    roles=[]
    loaded=False
    error=""
    if os.getenv("BREEZE_API_KEY"):
        try:
            events=await breeze.events_on(selected.isoformat())
            if instance:
                if instance not in events:
                    raise ValueError("Choose a Breeze event on this date.")
                targets=await breeze.api("volunteers/list_roles",instance_id=instance,show_quantity=1)
                people=await breeze.api("volunteers/list",instance_id=instance)
                if not isinstance(targets,list) or not isinstance(people,list):
                    raise ValueError("Breeze did not return the volunteer roster.")
                counts=Counter()
                for volunteer in people:
                    if not isinstance(volunteer,dict) or str(volunteer.get("instance_id",instance))!=instance or not isinstance(volunteer.get("role_ids") or [],list):
                        raise ValueError("Breeze returned an unreadable volunteer assignment.")
                    counts.update(set(map(str,volunteer.get("role_ids") or [])))
                for row in targets:
                    if not isinstance(row,dict) or not str(row.get("quantity","")).isdigit() or not row.get("name"):
                        raise ValueError("Breeze returned an unreadable volunteer role.")
                    roles.append((row["name"],int(row["quantity"]),counts[str(row.get("id"))]))
                loaded=True
            breeze.require_current(request,user)
        except ValueError as exc:
            error=str(exc)
    else:
        error="Direct access is awaiting the Chicago Breeze API key. Open the event in Breeze to view volunteers and availability."
    return render("ministry_volunteers.html",user=user,day=day,events=events,instance=instance,staffing=roles,loaded=loaded,error=error)


@router.post("/sundays/children")
async def desk(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    try:
        selected=date.fromisoformat(data.get("day",""))
        room=data.get("room","").strip()
        if selected.weekday()!=6 or not 1<=len(room)<=120:
            raise ValueError()
    except ValueError:
        return invalid(user,"Choose the service date and identify the classroom or staffed desk.","/office/sundays")
    checks=[int(data.get(k)=="yes") for k in ("paired","station","pickup")]
    request.app.state.db.execute("""INSERT INTO ministry_desks VALUES(?,?,?,?,?,?)
        ON CONFLICT(day) DO UPDATE SET room=excluded.room,paired=excluded.paired,
        station=excluded.station,pickup=excluded.pickup,actor=excluded.actor""",
        (selected.isoformat(),room,*checks,user["email"]))
    return redirect("/sundays?day="+selected.isoformat())
