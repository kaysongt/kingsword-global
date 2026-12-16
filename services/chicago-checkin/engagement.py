"""Private Chicago operations. Refresh approved Breeze sources without writing to Breeze."""
import asyncio
import csv
import io
import logging
import os
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import Response
import breeze_attendance as api
import breeze_import as source
from ministry import today
from office import LOCAL, fields, render, redirect, require_office
from pathway import SOURCES
from pilot import audit, invalid, transaction

router = APIRouter(prefix="/office")
log = logging.getLogger("uvicorn.error")


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS tracking_runs (
          id INTEGER PRIMARY KEY, day TEXT, started TEXT DEFAULT CURRENT_TIMESTAMP,
          finished TEXT, status TEXT, forms INTEGER, services INTEGER, skipped INTEGER);
        CREATE TABLE IF NOT EXISTS tracking_forms (
          kind TEXT PRIMARY KEY, updated TEXT, total INTEGER, unlinked INTEGER, linked INTEGER);
        CREATE TABLE IF NOT EXISTS tracking_contacts (
          id INTEGER PRIMARY KEY, request INTEGER, actor TEXT, day TEXT, outcome TEXT, stamp TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS tracking_requests ON tracking_contacts(request);
        CREATE INDEX IF NOT EXISTS tracking_dates ON breeze_history(day,pid);
        CREATE TABLE IF NOT EXISTS tracking_check (
          day TEXT PRIMARY KEY, actor TEXT, stamp TEXT DEFAULT CURRENT_TIMESTAMP);
        UPDATE tracking_runs SET status='Interrupted',finished=CURRENT_TIMESTAMP WHERE status='Reading';
    """)


async def read_activity(app):
    """Only already imported profiles qualify. Keep the last successful source on an API error."""
    db = app.state.db
    now = today()
    job = db.execute("INSERT INTO tracking_runs(day,status) VALUES(?,'Reading')", (str(now),)).lastrowid
    forms = services = skipped = 0
    state = "Review"
    try:
        ids = {p for p, in db.execute("SELECT pid FROM breeze_directory")}
        if not ids:
            return
        for kind, (_, form) in SOURCES.items():
            try:
                dates, total, missing = await source.entry_dates(form, ids)
            except ValueError:
                continue
            column = "visit" if kind == "visit" else "signup"
            with transaction(db):
                # A correction or an unlinked response must not keep qualifying for a tag.
                db.executemany(f"UPDATE breeze_directory SET {column}=? WHERE pid=?",
                               [(dates.get(pid), pid) for pid in ids])
                db.execute("""DELETE FROM ministry_pathway WHERE kind=?
                            AND pid IN (SELECT pid FROM breeze_directory)""", (kind,))
                db.executemany("""INSERT INTO ministry_pathway SELECT ?,?,?
                  WHERE EXISTS(SELECT 1 FROM pilot_roster WHERE pid=?)""",
                  [(kind, pid, day, pid) for pid, day in dates.items()])
                db.execute("INSERT OR REPLACE INTO tracking_forms VALUES(?,CURRENT_TIMESTAMP,?,?,?)",
                           (kind, total, missing, len(dates)))
            forms += 1
        end = now - timedelta(days=(now.weekday()+1)%7)
        start = end - timedelta(days=21)
        options = await api.dated_events(str(start), str(end))
        for n in range(4):
            day = str(end - timedelta(weeks=n))
            events = options.get(day, {})
            selected = db.execute("SELECT instance FROM pilot_events WHERE day=?", (day,)).fetchone()
            candidates = [i for i, name in events.items() if source.identifier(i) and source.service_name(name)]
            if selected:
                candidates = [selected[0]] if selected[0] in events else []
            if len(candidates) != 1:
                skipped += 1
                continue
            instance = candidates[0]
            try:
                records = await api.api("events/attendance/list", instance_id=instance, type="person", details="false")
                people = source.attendance_ids(records, instance)
            except ValueError:
                skipped += 1
                continue
            if db.execute("SELECT instance FROM pilot_events WHERE day=?", (day,)).fetchone() != selected:
                skipped += 1
                continue
            linked = ids & people
            with transaction(db):
                # Only replace this instance on a verified read. Never erase prior visits on an empty result.
                if not people and db.execute("SELECT 1 FROM breeze_history WHERE instance=?", (instance,)).fetchone():
                    skipped += 1
                    continue
                prior = {r[0] for r in db.execute("SELECT pid FROM breeze_history WHERE instance=?",(instance,))}
                if prior != linked:
                    db.execute("DELETE FROM tracking_check WHERE day=?",(day,))
                db.execute("DELETE FROM breeze_history WHERE instance=?", (instance,))
                db.executemany("INSERT INTO breeze_history VALUES(?,?,?)", [(instance, day, p) for p in linked])
                db.execute("""INSERT OR REPLACE INTO breeze_service_reads(instance,day,result,listed,linked)
                              VALUES(?,?,'Read',?,?)""", (instance, day, len(people), len(linked)))
                if selected:
                    # Resolve uncertain sends only after seeing a positive mark in the correct event.
                    for pid, in db.execute("SELECT pid FROM pilot_outbox WHERE instance=?", (instance,)).fetchall():
                        if pid in people:
                            api.confirm(db,day,pid,instance)
            services += 1
        if forms == len(SOURCES) and not skipped:
            state = "Complete"
    except Exception as exc:
        log.warning("Chicago activity refresh stopped (%s).",type(exc).__name__)
    finally:
        db.execute("""UPDATE tracking_runs SET status=?,finished=CURRENT_TIMESTAMP,forms=?,services=?,skipped=?
                      WHERE id=?""", (state, forms, services, skipped, job))
        log.info("Chicago activity refresh %s. Forms=%d services=%d skipped=%d.", state, forms, services, skipped)


async def bootstrap(app):
    await source.startup(app)
    if ready(app):
        await read_activity(app)


def ready(app, force=False):
    db = app.state.db
    if not os.getenv("BREEZE_API_KEY") or not db.execute("SELECT 1 FROM breeze_directory").fetchone():
        return False
    if not force:
        if not db.execute("SELECT 1 FROM breeze_imports WHERE scope='full' AND state IN ('Complete','Review')").fetchone():
            return False
        if db.execute("SELECT 1 FROM tracking_runs WHERE day=? AND status!='Interrupted'",(str(today()),)).fetchone():
            return False
    return True


def schedule(app, force=False):
    if not app.state.import_task.done() or not ready(app,force):
        return False
    app.state.import_task = asyncio.create_task(read_activity(app))
    return True


@router.post("/activity/refresh")
async def refresh(request: Request):
    user = require_office(request)
    if not user:
        return redirect("/login")
    await fields(request,user)
    if not schedule(request.app,True):
        return invalid(user,"Check the Breeze connection and directory, or wait for the current import to finish.","/office/activity")
    return redirect("/activity")


@router.get("/activity")
async def activity(request: Request):
    user = require_office(request)
    if not user:
        return redirect("/login")
    db = request.app.state.db
    schedule(request.app)
    counts = db.execute("""SELECT COUNT(*),COALESCE(SUM(due<?),0),COALESCE(SUM(owner=''),0)
                         FROM ministry_inbox WHERE state!='Complete'""", (str(today()),)).fetchone()
    issue = db.execute("SELECT COUNT(*) FROM ministry_delivery WHERE state='Needs review'").fetchone()[0]
    recent = db.execute("SELECT status,finished,forms,services,skipped FROM tracking_runs ORDER BY id DESC LIMIT 1").fetchone()
    sync = {row[0]:row[1:] for row in db.execute("SELECT * FROM tracking_forms")}
    return render("activity.html", user=user, counts=counts, issue=issue, recent=recent, sync=sync,
                  sources=SOURCES, busy=not request.app.state.import_task.done(),
                  last=db.execute("SELECT MAX(day) FROM breeze_history").fetchone()[0],
                  total=db.execute("SELECT COUNT(*) FROM breeze_directory").fetchone()[0],
                  drafts=db.execute("SELECT COUNT(*) FROM ministry_messages WHERE state='Draft'").fetchone()[0])


def month_range(raw):
    now = today()
    try:
        start = date.fromisoformat(raw+"-01") if raw else now.replace(day=1)
        if start.year < 1990 or start > now:
            raise ValueError()
    except ValueError:
        raise HTTPException(422,"Choose a current or past month.") from None
    return start, min(now,(start + timedelta(days=32)).replace(day=1) - timedelta(days=1))


def report(db, start, end):
    """Report dates refer to Chicago. Unknown dates stay out of return denominators."""
    low, high = str(start), str(end)
    sundays = [str(start+timedelta(days=n)) for n in range((6-start.weekday())%7,(end-start).days+1,7)]
    people = {}
    visits = defaultdict(set)
    for pid, visit, signup, connect, training, grouped in db.execute("""
        SELECT d.pid,d.visit,d.signup,p.connect,p.training,EXISTS (
          SELECT 1 FROM pilot_roster r JOIN pilot_groups g ON g.id=r.gid WHERE r.pid=d.pid AND g.name<>?)
        FROM breeze_directory d LEFT JOIN pilot_people p ON p.pid=d.pid""", (source.PILOT,)):
        people[pid] = (visit,signup,connect,training,grouped)
    for pid, day in db.execute("""SELECT pid,day FROM breeze_history
                     UNION SELECT pid,day FROM pilot_marks WHERE confirmed=1"""):
        if pid in people:
            visits[pid].add(day)
    counts = Counter(d for days in visits.values() for d in days if low <= d <= high)
    counted = dict(db.execute("SELECT day,total FROM pilot_history WHERE day BETWEEN ? AND ?",(low,high)))
    forms = dict(db.execute("SELECT day,total FROM office_form_totals WHERE kind='attendance' AND day BETWEEN ? AND ?",(low,high)))
    verified = {d for d, in db.execute("SELECT day FROM tracking_check")}
    weekly = [(d,forms.get(d),counts.get(d),counted.get(d),d in verified) for d in sundays]
    cohort = {pid for pid,(v,*_) in people.items() if v and low<=v<=high}
    connect = {pid for pid,(_,s,*_) in people.items() if s and low<=s<=high}
    # Evaluate only complete 30/60/90-day follow-up windows, starting after the first welcome card.
    returns = []
    for days in (30,60,90):
        qualified = returned = pending = 0
        for pid in cohort:
            first = date.fromisoformat(people[pid][0])
            last = first+timedelta(days=days)
            if last>today():
                pending += 1
                continue
            required = {str(first+timedelta(days=i)) for i in range(1,days+1) if (first.weekday()+i)%7==6}
            if not required <= verified:
                continue
            qualified += 1
            returned += bool(required & visits[pid])
        returns.append((days,qualified,returned,pending,len(cohort)-pending-qualified))
    tickets = db.execute("""SELECT i.day,i.state,min(c.day) FROM ministry_inbox i
        LEFT JOIN tracking_contacts c ON i.id=c.request AND c.outcome IN ('Attempted','Reached','Introduced')
        WHERE i.day BETWEEN ? AND ? AND i.kind NOT IN ('Attendance match','Email preferences')
        GROUP BY i.id""",(low,high)).fetchall()
    attempts = sum(bool(a) for _,_,a in tickets)
    timely = sum(bool(a) and (date.fromisoformat(a)-date.fromisoformat(day)).days<=2 for day,_,a in tickets)
    totals = [
        ("Sundays reviewed by the office",sum(d in verified for d in sundays)),
        ("Current profiles with a recorded visit",sum(any(low<=d<=high for d in ds) for ds in visits.values()) or None),
        ("First linked welcome cards",len(cohort)),
        ("Welcome guests who later registered for Connect",sum(bool(people[p][1] and people[p][1]>=people[p][0]) for p in cohort)),
        ("First Connect signups",len(connect)),
        ("Signups with confirmed Connect completion",sum(people[p][2]=='yes' for p in connect)),
        ("Signups now on a ministry roster",sum(people[p][4] for p in connect)),
        ("Signups with confirmed training",sum(people[p][3]=='yes' for p in connect)),
        ("Follow-up requests received",len(tickets)),
        ("Requests with a logged contact attempt",attempts),
        ("Contact attempted within two calendar days",timely),
        ("Requests marked complete",sum(s=='Complete' for _,s,_ in tickets))]
    return dict(weekly=weekly,totals=totals,returns=returns,month=low[:7],end=high)


@router.get("/board")
async def board(request: Request, month: str="", download: bool=False):
    user = require_office(request)
    if not user:
        return redirect("/login")
    data = report(request.app.state.db,*month_range(month))
    if download:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["KingsWord Chicago", data["month"],"through",data["end"]])
        writer.writerow(["Metric","Count (blanks unknown)"])
        writer.writerows(data["totals"])
        writer.writerow(["Sunday","Website forms","Linked profiles","Headcount","Office reviewed"])
        writer.writerows(data["weekly"])
        writer.writerow(["Return window (days)","Eligible","Returned","Still open","Incomplete coverage"])
        writer.writerows(data["returns"])
        return Response(out.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition":f'attachment; filename="chicago-{data["month"]}.csv"'})
    return render("board.html",user=user,**data)


@router.post("/board/review")
async def verify_day(request: Request):
    user = require_office(request)
    if not user:
        return redirect("/login")
    data = await fields(request,user)
    db = request.app.state.db
    try:
        day = date.fromisoformat(data.get("day",""))
        if day>today() or day.weekday()!=6:
            raise ValueError()
    except ValueError:
        raise HTTPException(422,"Choose a past Sunday.") from None
    d = str(day)
    if data.get("review")=="reopen":
        db.execute("DELETE FROM tracking_check WHERE day=?",(d,))
    elif data.get("review")=="verified" and db.execute("""SELECT 1 FROM breeze_history WHERE day=?
              UNION SELECT 1 FROM pilot_marks WHERE day=? AND confirmed=1""",(d,d)).fetchone():
        db.execute("INSERT OR REPLACE INTO tracking_check(day,actor) VALUES(?,?)",(d,user["email"]))
    else:
        return invalid(user,"Check the dated event against the full church attendance records first. A group roster alone is insufficient.","/office/board")
    audit(db,user,0,d,"board review "+data["review"])
    return redirect("/board?month="+d[:7])


SEGMENTS = {
    "all":"All current profiles", "match":"Check-in details to verify", "duplicate":"Possible duplicate names",
    "welcome":"Welcome card without Connect signup", "connect":"Connect signup awaiting attendance",
    "groups":"Connect complete without a ministry group", "training":"Connect complete without training",
    "active":"Visit recorded in 28 days", "return":"Two or more Sundays in 90 days",
    "none":"No imported or confirmed visits", "unplaced":"No ministry roster", "conflict":"Roster identity conflicts",
}
TASK_LABELS = {"welcome":"Welcome follow-up", "connect":"Check Connect attendance",
               "groups":"Introduce a group leader", "training":"Offer training information",
               "match":"Check directory details", "duplicate":"Review possible duplicates", "conflict":"Resolve roster identity"}


def profiles(db):
    rows = db.execute("""SELECT d.pid,d.first,d.last,d.match_key,d.visit,d.signup,p.connect,p.training,
                      p.first,p.last,p.identity FROM breeze_directory d LEFT JOIN pilot_people p ON d.pid=p.pid
                      ORDER BY d.last COLLATE NOCASE,d.first COLLATE NOCASE""").fetchall()
    names = Counter((f.casefold(),l.casefold()) for _,f,l,*_ in rows if f and l)
    keys = Counter(row[3] for row in rows if row[3])
    membership = defaultdict(list)
    for pid, name in db.execute("SELECT pid,g.name FROM pilot_roster r JOIN pilot_groups g ON g.id=r.gid WHERE name<>?", (source.PILOT,)):
        membership[pid].append(name)
    visits = defaultdict(set)
    for pid, day in db.execute("SELECT pid,day FROM breeze_history UNION SELECT pid,day FROM pilot_marks WHERE confirmed=1"):
        visits[pid].add(day)
    end = today()
    recent, window = (str(end-timedelta(days=n)) for n in (27,89))
    for pid,first,last,key,visit,signup,connect,training,pf,pl,pk in rows:
        tags = {"all"}
        if not key or keys[key]!=1 or not first or not last:
            tags.add("match")
        if names[(first.casefold(),last.casefold())]>1:
            tags.add("duplicate")
        if pf is not None and ((pf.casefold(),pl.casefold())!=(first.casefold(),last.casefold()) or
                               (pk and key and pk!=key)):
            tags.add("conflict")
        if not membership[pid]:
            tags.add("unplaced")
        if connect=="yes":
            if not membership[pid]:
                tags.add("groups")
            if training!="yes":
                tags.add("training")
        elif signup:
            tags.add("connect")
        elif visit:
            tags.add("welcome")
        days = visits[pid]
        if not days:
            tags.add("none")
        if any(recent<=d<=str(end) for d in days):
            tags.add("active")
        if sum(window<=d<=str(end) for d in days)>=2:
            tags.add("return")
        yield dict(pid=pid, name=f"{first} {last}".strip(), first=first, last=last, key=key, tags=tags,
                   visit=visit, signup=signup, connect=connect, training=training, recent=max(days,default=None),
                   groups=membership[pid])


@router.get("/discover")
async def discover(request: Request, segment: str="all", q: str="", page: int=1):
    user = require_office(request)
    if not user:
        return redirect("/login")
    if segment not in SEGMENTS or not 1<=page<=1000 or len(q)>100:
        raise HTTPException(422)
    from urllib.parse import urlencode
    db = request.app.state.db
    people = list(profiles(db))
    summary = Counter(t for row in people for t in row["tags"])
    rows = [p for p in people if segment in p["tags"] and q.strip().casefold() in (p["name"]+" "+p["pid"]).casefold()]
    return render("discover.html",user=user,segments=SEGMENTS,summary=summary,segment=segment,
                  total=len(rows),page=page,q=q,query=urlencode(dict(segment=segment,q=q)),
                  rows=rows[(page-1)*25:page*25],task=TASK_LABELS.get(segment),
                  groups=db.execute("SELECT id,name FROM pilot_groups WHERE name<>? ORDER BY name",(source.PILOT,)).fetchall(),
                  flags=TASK_LABELS)


@router.post("/discover")
async def action(request: Request):
    user = require_office(request)
    if not user:
        return redirect("/login")
    db = request.app.state.db
    data = await fields(request,user)
    p = next((x for x in profiles(db) if x["pid"]==data.get("pid")),None)
    segment = data.get("segment")
    if not p or segment not in p["tags"] or segment not in SEGMENTS:
        return invalid(user,"The directory changed. Check this record again.","/office/discover")
    pid = p["pid"]
    if data.get("action")=="task" and segment in TASK_LABELS:
        from ministry import add_item
        # One internal request per reason and profile. A repeat click never reopens completed work.
        add_item(db,f"review-{segment}-{pid}",TASK_LABELS[segment],p["name"],"",
                 f"Breeze profile {pid}. Check current records and contact preferences first.",str(today()))
        return redirect("/inbox")
    if data.get("action")!="join" or data.get("approved")!="yes" or not source.identifier(data.get("group")):
        return invalid(user,"Confirm the person’s identity and permission to join this ministry roster.","/office/discover")
    gid = int(data["group"])
    if not db.execute("SELECT 1 FROM pilot_groups WHERE id=? AND name<>?", (gid,source.PILOT)).fetchone():
        raise HTTPException(422)
    if "conflict" in p["tags"] or not p["first"] or not p["last"]:
        return invalid(user,"Resolve the identity conflict before placing this person.","/office/discover")
    key = p["key"] if "match" not in p["tags"] else None
    with transaction(db):
        db.execute("""INSERT INTO pilot_people VALUES(?,?,?,?,'','') ON CONFLICT(pid) DO UPDATE
                   SET identity=COALESCE(pilot_people.identity,excluded.identity)""",(pid,p["first"],p["last"],key))
        db.execute("INSERT OR IGNORE INTO pilot_roster VALUES(?,?)", (gid,pid))
        for k in ("visit","signup"):
            if p[k]:
                db.execute("INSERT OR REPLACE INTO ministry_pathway VALUES(?,?,?)",("visit" if k=="visit" else "connect",pid,p[k]))
        audit(db,user,gid,pid,"verified directory placement")
    return redirect(f"/groups/{gid}")


OUTCOMES = {"Attempted":("Tried to reach them",2), "Reached":("Spoke with them",7),
            "Introduced":("Made an introduction",7), "Declined":("Declined further contact",None),
            "Resolved":("Resolved internally",None)}


@router.post("/contact/{item_id}")
async def contact(request: Request, item_id: int):
    user = require_office(request)
    if not user:
        return redirect("/login")
    data = await fields(request,user)
    db = request.app.state.db
    kind = data.get("outcome")
    if kind not in OUTCOMES:
        raise HTTPException(422)
    row = db.execute("""SELECT owner,state,(SELECT COUNT(*) FROM tracking_contacts WHERE request=i.id)
                      FROM ministry_inbox i WHERE id=?""",(item_id,)).fetchone()
    if not row or row[1]=="Complete" or str(row[2])!=data.get("revision"):
        return invalid(user,"This request changed. Reopen the inbox before logging another step.","/office/inbox")
    days = OUTCOMES[kind][1]
    day = today()
    with transaction(db):
        db.execute("INSERT INTO tracking_contacts(request,actor,day,outcome) VALUES(?,?,?,?)",
                   (item_id,user["email"],str(day),kind))
        db.execute("UPDATE ministry_inbox SET state=?,due=?,updated=?,owner=? WHERE id=?",
                   ("In progress" if days else "Complete",str(day+timedelta(days=days or 0)),str(day),
                    row[0] or user["email"],item_id))
        audit(db,user,0,str(item_id),"follow-up "+kind)
    return redirect("/inbox")


@router.get("/audit")
async def timeline(request: Request):
    user = require_office(request)
    if not user:
        return redirect("/login")
    rows = request.app.state.db.execute("""
        SELECT at,actor,action,subject FROM pilot_log ORDER BY id DESC LIMIT 150""").fetchall()
    return render("audit.html",user=user,rows=[(chicago_time(at),*rest) for at,*rest in rows])


def chicago_time(stamp):
    """pilot_log stores UTC; staff read Chicago time."""
    try:
        moment = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("UTC"))
    except (TypeError, ValueError):
        return stamp
    return moment.astimezone(LOCAL).strftime("%b %-d, %Y · %-I:%M %p")
