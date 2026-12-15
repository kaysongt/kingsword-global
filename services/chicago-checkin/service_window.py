"""Queue matched check-ins only for an office-selected, dated Breeze service."""
import asyncio
import os
import logging
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Request
import breeze_attendance as breeze
from office import LOCAL, fields, redirect, render, require_office
from pilot import audit, invalid, transaction
from sundays import upcoming

router=APIRouter(prefix="/office")
log = logging.getLogger("uvicorn.error")


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS ministry_windows(day TEXT PRIMARY KEY, opens TEXT, closes TEXT);
        CREATE TABLE IF NOT EXISTS ministry_delivery(day TEXT,pid TEXT,instance TEXT,state TEXT NOT NULL,
        PRIMARY KEY(day,pid));
    """)


async def check_calendar(app):
    """Keep a dated, read-only calendar check for the office overview."""
    if not os.getenv("BREEZE_API_KEY"):
        return
    sunday = upcoming()
    previous = (sunday - timedelta(days=7)).isoformat()
    day = sunday.isoformat()
    try:
        events = await breeze.dated_events(previous, day)
    except ValueError:
        count = None
        log.warning("Chicago Breeze calendar check failed for %s through %s.", previous, day)
    else:
        count = len(events.get(day, {}))
        log.info("Chicago Breeze calendar read succeeded. %s: %d events, %s: %d events.",
                 previous, len(events.get(previous, {})), day, count)
    app.state.calendar_check = (day, count, datetime.now(LOCAL))


def overview(request):
    db = request.app.state.db
    day = upcoming().isoformat()
    check = request.app.state.calendar_check
    roster = db.execute("SELECT COUNT(DISTINCT pid) FROM pilot_roster").fetchone()[0]
    window = db.execute("""SELECT e.name,w.opens,w.closes FROM ministry_windows w
        JOIN pilot_events e ON e.day=w.day WHERE w.day=?""", (day,)).fetchone()
    return {
        "day": day, "window": window, "roster": roster,
        "configured": bool(os.getenv("BREEZE_API_KEY")),
        "check": check if check and check[0] == day else None,
    }


@router.post("/calendar-check")
async def refresh_calendar(request: Request):
    user = require_office(request)
    if not user:
        return redirect("/login")
    await fields(request, user)
    await check_calendar(request.app)
    return redirect("")


@router.get("/service-window")
async def window(request: Request,day:str|None=None):
    user=require_office(request)
    if not user:
        return redirect("/login")
    try:
        selected=date.fromisoformat(day) if day else upcoming()
        if selected.weekday()!=6:
            raise ValueError()
    except ValueError:
        return invalid(user,"Choose a Sunday.","/office/sundays")
    db=request.app.state.db
    d=selected.isoformat()
    saved=db.execute("""SELECT e.name,w.opens,w.closes FROM ministry_windows w
        JOIN pilot_events e ON w.day=e.day WHERE w.day=?""",(d,)).fetchone()
    error=""
    options={}
    if not saved:
        try:
            options=await breeze.events_on(d)
            breeze.require_current(request,user)
        except ValueError as exc:
            error=str(exc)
    counts=db.execute("SELECT state,COUNT(*) FROM ministry_delivery WHERE day=? GROUP BY state",(d,)).fetchall()
    total,ready=db.execute("""WITH roster AS (SELECT pid,identity FROM pilot_people p
        WHERE EXISTS(SELECT 1 FROM pilot_roster r WHERE r.pid=p.pid))
        SELECT (SELECT COUNT(*) FROM roster),COUNT(*) FROM
        (SELECT identity FROM roster WHERE identity IS NOT NULL GROUP BY identity HAVING COUNT(*)=1)""").fetchone()
    linked=db.execute("SELECT instance FROM pilot_events WHERE day=?",(d,)).fetchone()
    if linked and not saved:
        options={k:v for k,v in options.items() if k==linked[0]}
    return render("ministry_window.html",user=user,day=d,saved=saved,options=options,error=error,
                  counts=counts,total=total,ready=ready,linked=linked)


@router.post("/service-window")
async def link_window(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    try:
        d=date.fromisoformat(data.get("day",""))
        if d.weekday()!=6 or d<datetime.now(LOCAL).date():
            raise ValueError("Choose today or a future Sunday.")
        day=d.isoformat()
        if data.get("action")=="pause":
            db=request.app.state.db
            with transaction(db):
                db.execute("DELETE FROM ministry_windows WHERE day=?",(day,))
                db.execute("UPDATE ministry_delivery SET state='Needs review' WHERE day=? AND state='Queued'",(day,))
                audit(db,user,0,day,"paused automatic attendance")
            return redirect("/service-window?day="+day)
        start=time.fromisoformat(data.get("opens",""))
        end=time.fromisoformat(data.get("closes",""))
        if start>=end or start.tzinfo or end.tzinfo:
            raise ValueError("Choose a start and end time on this Sunday in Chicago.")
        options=await breeze.events_on(day)
        event=data.get("instance","")
        if event not in options:
            raise ValueError("Select a dated Breeze event for this Sunday.")
        breeze.require_current(request,user)
        db=request.app.state.db
        with transaction(db):
            db.execute("INSERT OR IGNORE INTO pilot_events VALUES(?,?,?)",(day,event,options[event]))
            if db.execute("SELECT instance FROM pilot_events WHERE day=?",(day,)).fetchone()[0]!=event:
                raise ValueError("This Sunday is already linked to another Breeze event.")
            db.execute("INSERT INTO ministry_windows VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET opens=excluded.opens,closes=excluded.closes",
                       (day,start.isoformat(timespec="minutes"),end.isoformat(timespec="minutes")))
            audit(db,user,0,day,"enabled automatic attendance")
    except ValueError as exc:
        return invalid(user,str(exc),"/office/sundays")
    return redirect("/service-window?day="+day)


def enqueue(db, instant, who):
    day=instant.date().isoformat()
    clock=instant.strftime("%H:%M")
    row=db.execute("""SELECT p.pid,e.instance FROM pilot_people p JOIN pilot_marks m ON m.pid=p.pid
        JOIN pilot_events e ON e.day=m.day JOIN ministry_windows w ON w.day=e.day
        WHERE p.identity=? AND m.web=1 AND m.confirmed=0 AND m.day=? AND w.opens<=? AND ?<w.closes
        AND EXISTS(SELECT 1 FROM pilot_roster r WHERE r.pid=p.pid) LIMIT 2""",(who,day,clock,clock)).fetchall()
    if len(row)==1:
        pid,instance=row[0]
        db.execute("INSERT OR IGNORE INTO ministry_delivery VALUES(?,?,?,'Queued')",(day,pid,instance))


async def deliver_one(db):
    row=db.execute("""SELECT d.day,d.pid,d.instance,p.first,p.last FROM ministry_delivery d
        JOIN pilot_people p ON p.pid=d.pid WHERE d.state='Queued' ORDER BY d.day,d.pid LIMIT 1""").fetchone()
    if not row:
        return
    day,pid,instance,first,last=row
    def update(state):
        db.execute("UPDATE ministry_delivery SET state=? WHERE day=? AND pid=?",(state,day,pid))
    def eligible():
        if not db.execute("""SELECT 1 FROM ministry_delivery d JOIN ministry_windows w ON w.day=d.day
                              WHERE d.day=? AND pid=? AND d.state='Queued'""", (day,pid)).fetchone():
            return None
        return db.execute("""SELECT m.confirmed FROM pilot_marks m JOIN pilot_people p ON p.pid=m.pid
            JOIN pilot_events e ON e.day=m.day WHERE m.web AND m.pid=? AND m.day=? AND e.instance=?
            AND p.first=? AND p.last=? AND EXISTS(SELECT 1 FROM pilot_roster r WHERE r.pid=m.pid)
            AND 1=(SELECT COUNT(*) FROM pilot_people x WHERE x.identity=p.identity
            AND EXISTS(SELECT 1 FROM pilot_roster r WHERE r.pid=x.pid))""",(pid,day,instance,first,last)).fetchone()
    if not eligible():
        update("Needs review")
        return
    try:
        present=await breeze.present_ids(instance)
        if pid not in present:
            profile=await breeze.api("people/"+pid,details=0)
            if not isinstance(profile,dict) or str(profile.get("id"))!=pid or any(
                str(profile.get(k,"")).strip().casefold()!=v.strip().casefold() for k,v in (("first_name",first),("last_name",last))):
                update("Needs review")
                return
            if eligible()!=(0,):
                update("Needs review")
                return
            # Shared with manual reconciliation. Never repeat a write after an uncertain result.
            if not db.execute("INSERT OR IGNORE INTO pilot_outbox VALUES(?,?)",(instance,pid)).rowcount:
                update("Needs review")
                return
            update("Needs review")
            if await breeze.api("events/attendance/add",instance_id=instance,person_id=pid,direction="in") is not True:
                return
        with transaction(db):
            breeze.confirm(db,day,pid,instance)
            update("Confirmed")
    except ValueError:
        update("Needs review")


async def worker(db):
    while True:
        if os.getenv("BREEZE_API_KEY"):
            try:
                await deliver_one(db)
            except Exception:
                # A subsequent pass can recover local work. Ambiguous upstream writes have an outbox lock.
                logging.getLogger(__name__).error("Chicago attendance worker could not finish its pass.")
        await asyncio.sleep(10)
