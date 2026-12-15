"""Chicago communications, public calendar exports and staff-only Breeze operations."""
import asyncio
import csv
from datetime import date, datetime, timedelta, timezone
import io
import sqlite3

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import Response
import breeze_attendance as breeze
from breeze_import import identifier, attendance_ids
from ministry import today, PUBLIC_FORM
from office import LOCAL, BREEZE, fields, require_office, redirect, render
from pilot import audit, invalid, transaction, MESSAGES
from pathway import MILESTONES

router = APIRouter()
resource_lock = asyncio.Lock()


def sequence(raw, first, kind, audience):
    """One CSV row per reading. Dates are generated locally, never delivered here."""
    periods = {"devotional":1,"sunday":7,"confession":0}
    if kind not in periods or not 1<=len(audience)<=180:
        raise ValueError("Choose a series and enter the opt-in audience.")
    try:
        start = date.fromisoformat(first)
        if not today() <= start <= today()+timedelta(days=730):
            raise ValueError()
    except ValueError:
        raise ValueError("Choose a starting date within the next two years.") from None
    if kind=="sunday" and start.weekday()!=6:
        raise ValueError("Start a Sunday reminder series on a Sunday.")
    if kind=="confession" and start.day>28:
        raise ValueError("Choose day 1 through 28 for a monthly series.")
    rows = []
    buf = io.StringIO(raw.lstrip("\ufeff"),newline="")
    try:
        for line in csv.reader(buf,delimiter="\t" if "\t" in raw else ",",strict=True):
            if not line or not any(cell.strip() for cell in line):
                continue
            if not rows and [s.strip().lower() for s in line]==["subject","body"]:
                continue
            if len(line)!=2 or not 1<=len(line[0].strip())<=160 or not 1<=len(line[1].strip())<=3000:
                raise ValueError(f"Check reading {len(rows)+1}. Include two columns with subject and body.")
            if len(rows)>=31:
                raise ValueError("Paste up to 31 readings at once.")
            if periods[kind]:
                day=start+timedelta(days=len(rows)*periods[kind])
            else:
                year,month=divmod(start.month-1+len(rows),12)
                day=start.replace(year=start.year+year,month=month+1)
            rows.append((str(day),kind,line[0].strip(),line[1].strip(),audience))
    except csv.Error:
        raise ValueError("Check the quotation marks in the CSV or paste two spreadsheet columns.") from None
    if not rows:
        raise ValueError("Paste at least one reading.")
    return rows


@router.get("/office/series")
async def series(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    return render("series.html",user=user,kinds=MESSAGES,values={},start=str(today()))


@router.post("/office/series")
async def prepare(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user,max_bytes=420000)
    db=request.app.state.db
    def show(**kw):
        return render("series.html",user=user,kinds=MESSAGES,values=data,start=str(today()),**kw)
    try:
        rows=sequence(*(data.get(k,"").strip() for k in ("readings","first","kind","audience")))
        existing=set(db.execute("SELECT day FROM ministry_messages WHERE kind=?",(data.get("kind"),)))
        if any((r[0],) in existing for r in rows):
            raise ValueError("A date already has this series. Choose another date or review the existing calendar. No drafts were added.")
        if data.get("action")!="save":
            return show(rows=rows)
        if data.get("reviewed")!="yes":
            raise ValueError("Review the series before adding drafts.")
        with transaction(db):
            db.executemany("""INSERT INTO ministry_messages(day,kind,subject,body,audience,state)
                           VALUES(?,?,?,?,?,'Draft')""",rows)
            audit(db,user,0,str(len(rows)),"draft series "+data["kind"])
    except ValueError as e:
        return show(status=422,error=str(e))
    except sqlite3.IntegrityError:
        return show(status=409,error="A date was already reserved. No drafts were added.")
    return redirect("/messages/calendar")


def line(value):
    plain = " ".join(value.splitlines()).replace("\\","\\\\").replace(",","\\,").replace(";","\\;")
    return plain


def fold(value):
    pieces=[""]
    for char in value:
        if len((pieces[-1]+char).encode())>75:
            pieces.append(" ")
        pieces[-1]+=char
    return "\r\n".join(pieces)


@router.get("/ministry/events.ics")
async def export(request: Request):
    """Only events that the office has published. Never fetch the internal calendar here."""
    events=request.app.state.db.execute("""SELECT id,title,starts,place,registration FROM ministry_events
                                    WHERE starts>=? ORDER BY starts""", (str(today()),))
    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//KingsWord//Chicago//EN",
           "CALSCALE:GREGORIAN","X-WR-CALNAME:KingsWord Chicago"]
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for num,title,start,place,url in events:
        d=datetime.fromisoformat(start).replace(tzinfo=LOCAL).astimezone(timezone.utc)
        lines.extend(["BEGIN:VEVENT",f"UID:chicago-{num}-{d:%Y%m%dT%H%M}@kingsword.org",
                      "DTSTAMP:"+stamp,f"DTSTART:{d:%Y%m%dT%H%M%SZ}","SUMMARY:"+line(title),"LOCATION:"+line(place)])
        if url and PUBLIC_FORM.fullmatch(url):
            lines.append("URL:"+url)
        lines.append("END:VEVENT")
    lines.extend(["END:VCALENDAR",""])
    return Response("\r\n".join(fold(x) for x in lines),media_type="text/calendar",
                    headers={"Content-Disposition":'attachment; filename="Chicago-events.ics"'})


@router.get("/office/planner")
async def planner(request: Request, start: str=""):
    user=require_office(request)
    if not user:
        return redirect("/login")
    try:
        d=date.fromisoformat(start) if start else today()
        if abs((d-today()).days)>730:
            raise ValueError()
    except ValueError:
        return invalid(user,"Choose a date within two years of today.","/office/planner")
    stop=d+timedelta(days=27)
    error=""
    rows=[]
    try:
        events=await breeze.api("events",start=str(d),end=str(stop))
        if not isinstance(events,list) or len(events)>=500:
            raise ValueError("The calendar is incomplete. Check Breeze.")
        for e in events:
            if not isinstance(e,dict) or not identifier(e.get("id")):
                raise ValueError("A Breeze event could not be verified.")
            when=str(e.get("start_datetime",""))[:16].replace(" ","T")
            try:
                day=datetime.fromisoformat(when).date()
            except ValueError:
                raise ValueError("Review the event dates in Breeze.") from None
            if d<=day<=stop:
                rows.append((when,str(e.get("name") or "Event"),str(e["id"]),str(day),day.weekday()==6))
        rows.sort()
    except ValueError as exc:
        rows=[]
        error=str(exc)
    breeze.require_current(request,user)
    return render("planner.html",user=user,rows=rows,error=error,start=d,end=stop,
                  now=str(today()),previous=d-timedelta(days=28),following=d+timedelta(days=28))


async def resources(kind):
    path={"tags":"tags/list_tags","forms":"forms/list_forms"}[kind]
    records=await breeze.api(path)
    if not isinstance(records,list):
        raise ValueError("Breeze did not return the expected list. Open Breeze to verify it.")
    output={}
    for item in records:
        if not isinstance(item,dict) or not identifier(item.get("id")) or not isinstance(item.get("name"),str):
            raise ValueError("Check the incomplete list in Breeze before proceeding.")
        key=str(item["id"])
        if key in output:
            raise ValueError("Duplicate IDs found. Check the records in Breeze.")
        slug=str(item.get("url_slug") or "")
        url=BREEZE+"/form/"+slug
        output[key]=(item["name"],url if kind=="forms" and PUBLIC_FORM.fullmatch(url) and slug else "")
    return output


@router.get("/office/resources")
async def library(request: Request, kind: str="forms", q: str=""):
    user=require_office(request)
    if not user:
        return redirect("/login")
    if kind not in ("forms","tags") or len(q)>100:
        raise HTTPException(422)
    try:
        items=await resources(kind)
    except ValueError as exc:
        return invalid(user,str(exc),"/office/activity")
    breeze.require_current(request,user)
    rows=sorted([(name,key,url) for key,(name,url) in items.items()
                 if q.casefold() in name.casefold() or q==key],key=lambda r:r[0].casefold())
    counts={k:sum(name.casefold().strip()==value.casefold() for name,_ in items.values())
            for k,value in MILESTONES.items()}
    return render("resources.html",user=user,rows=rows,kind=kind,q=q,counts=counts,milestones=MILESTONES)


@router.post("/office/resources/tag")
async def add_milestone(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    kind=data.get("kind")
    if kind not in MILESTONES or data.get("create")!="yes":
        raise HTTPException(422)
    name=MILESTONES[kind]
    async with resource_lock:
        try:
            current=await resources("tags")
            breeze.require_current(request,user)
            if any(t.casefold().strip()==name.casefold() for t,_ in current.values()):
                return redirect("/resources?kind=tags")
            db=request.app.state.db
            with transaction(db):
                if not db.execute("INSERT OR IGNORE INTO settings VALUES(?,CURRENT_TIMESTAMP)",("milestone_create_"+kind,)).rowcount:
                    raise ValueError("An earlier attempt needs review in Breeze. Check the list before creating anything manually.")
                audit(db,user,0,kind,"requested empty milestone tag")
            await breeze.api("tags/add_tag",name=name)
            check=await resources("tags")
            breeze.require_current(request,user)
            if sum(t==name for t,_ in check.values())!=1:
                raise ValueError("Breeze has not confirmed one exact tag. Verify it there before assigning anyone.")
            audit(db,user,0,kind,"confirmed empty milestone tag")
        except ValueError as exc:
            return invalid(user,str(exc),"/office/resources?kind=tags")
    return redirect("/resources?kind=tags")


@router.get("/office/deliveries")
async def deliveries(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    rows=request.app.state.db.execute("""SELECT d.day,e.name,d.state,p.first,p.last,d.pid
      FROM ministry_delivery d JOIN pilot_people p ON p.pid=d.pid
      JOIN pilot_events e ON e.day=d.day AND e.instance=d.instance
      WHERE d.state!='Confirmed' ORDER BY d.day DESC,p.last""").fetchall()
    return render("deliveries.html",user=user,rows=rows)


@router.post("/office/deliveries")
async def readback(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    db=request.app.state.db
    day,pid=data.get("day"),data.get("pid")
    row=db.execute("""SELECT d.instance FROM ministry_delivery d JOIN pilot_events e
                    ON d.day=e.day AND d.instance=e.instance WHERE d.day=? AND d.pid=?
                    AND d.state='Needs review'""",(day,pid)).fetchone()
    if not row:
        raise HTTPException(409,"Review the current delivery state.")
    try:
        records=await breeze.api("events/attendance/list",instance_id=row[0],type="person",details="false")
        if pid not in attendance_ids(records,row[0]):
            raise ValueError("No matching attendance mark was confirmed. Check the dated event in Breeze. No attendance was sent.")
        breeze.require_current(request,user)
        with transaction(db):
            breeze.confirm(db,day,pid,row[0])
            audit(db,user,0,pid,"confirmed after Breeze readback "+day)
    except ValueError as exc:
        return invalid(user,str(exc),"/office/deliveries")
    return redirect("/deliveries")


@router.get("/office/tag-preview")
async def preview_tag(request: Request, tag: str, group: int=0):
    from pathway import tagged_ids
    from breeze_import import PILOT
    user=require_office(request)
    if not user:
        return redirect("/login")
    if not identifier(tag):
        raise HTTPException(422)
    db=request.app.state.db
    groups=dict(db.execute("SELECT id,name FROM pilot_groups WHERE name<>? ORDER BY name",(PILOT,)))
    if group and group not in groups:
        raise HTTPException(422)
    try:
        tags=await resources("tags")
        if tag not in tags:
            raise ValueError("The selected tag no longer appears in Breeze.")
        remote=await tagged_ids(tag) if group else set()
    except ValueError as exc:
        return invalid(user,str(exc),"/office/resources?kind=tags")
    breeze.require_current(request,user)
    local={p for p, in db.execute("SELECT pid FROM pilot_roster WHERE gid=?",(group,))}
    names={p:f"{f} {l}" for p,f,l in db.execute("SELECT pid,first,last FROM breeze_directory")}
    return render("tag_preview.html",user=user,groups=groups,group=group,tag=tag,title=tags[tag][0],
                  both=len(remote & local),added=sorted(remote-local),other=sorted(local-remote),names=names)
