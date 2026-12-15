"""Chicago-only ministry intake, staff routing and manually published events."""
import hashlib
import hmac
import os
import re
from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import RedirectResponse

from office import LOCAL, fields, redirect, render, require_office, valid_email
from pilot import invalid, transaction

router = APIRouter()
# These are requests for a staff response. Only the church can activate an audience or a placement.
REQUESTS = {
    "welcome": ("Meet the welcome team", "Ask someone from the welcome team to contact you.", ()),
    "growth": ("Take a next step", "What would you like to learn more about? The Chicago team will get in touch about available dates.", ("Believers’ Training", "Water baptism", "Child dedication", "Discipleship and mentoring", "Help me choose")),
    "group": ("Find a small group", "How would you prefer to meet?", ("In person", "Online", "Either")),
    "availability": ("Volunteer availability", "Which Sundays normally work for you? The coordinator will confirm dates with you before scheduling.", ("First Sunday", "Second Sunday", "Third Sunday", "Fourth Sunday", "Fifth Sunday", "Flexible", "Request time off")),
    "serve": ("Join a serving team", "Which area would you like to explore?", ("Welcome and hospitality", "Worship", "Media and production", "Children’s ministry", "Church office", "Help me choose")),
    "care": ("Request a private conversation", "Leave your contact details. A Chicago office administrator can arrange a conversation with the pastoral team. Share personal details directly with the pastor.", ()),
    "preferences": ("Email preferences", "Choose one update per request. The office will verify your preference before changing the Breeze audience.", ("Daily devotional", "Monthly confession", "Sunday reminder", "Stop all three emails")),
    "household": ("Member and household access", "The office can help you access your household profile and directory preferences in Breeze.", ("Request member access", "Update my household", "Opt in to the directory", "Remove me from the directory")),
    "children": ("Plan a children’s ministry visit", "An adult can request information here. Bring your child to the staffed check-in desk on Sunday.", ()),
}
STATUSES = ("Open", "In progress", "Complete")
PUBLIC_FORM = re.compile(r"https://kingswordchicago\.breezechms\.com/form/[a-zA-Z0-9_-]+/?")
def today():
    return datetime.now(LOCAL).date()


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS ministry_inbox(
          id INTEGER PRIMARY KEY, source TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
          email TEXT NOT NULL, choice TEXT NOT NULL, day TEXT NOT NULL, due TEXT NOT NULL,
          owner TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT 'Open', updated TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS ministry_due ON ministry_inbox(state,due);
        CREATE TABLE IF NOT EXISTS ministry_rate(bucket INTEGER PRIMARY KEY, count INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS ministry_events(id INTEGER PRIMARY KEY, title TEXT NOT NULL,
          starts TEXT NOT NULL, place TEXT NOT NULL, registration TEXT NOT NULL, UNIQUE(title,starts));
        CREATE TABLE IF NOT EXISTS ministry_forms(kind TEXT PRIMARY KEY,url TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS ministry_coverage(gid INTEGER NOT NULL,day TEXT NOT NULL,
          closed INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(gid,day));
        CREATE TABLE IF NOT EXISTS ministry_expected(gid INTEGER NOT NULL,day TEXT NOT NULL,pid TEXT NOT NULL,
          PRIMARY KEY(gid,day,pid));
    """)


def add_item(db, source, kind, name, email, choice, day):
    due = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    # Prefer the second launch office account (welcome coordination), then any active office admin.
    owner = db.execute("""SELECT email FROM office_members WHERE role='office' AND disabled=0 AND verifier IS NOT NULL
        ORDER BY (email=?) DESC,email LIMIT 1""",(os.getenv("OFFICE_SECOND_EMAIL","").strip().lower(),)).fetchone()
    db.execute("""INSERT OR IGNORE INTO ministry_inbox
        (source,kind,name,email,choice,day,due,updated,owner) VALUES (?,?,?,?,?,?,?,?,?)""",
        (source,kind,name,email,choice,day,due,day,owner[0] if owner else ""))


def record_card(db, who, name, day):
    add_item(db, "card-"+who, "Welcome card review", name, "", "Review the original card in Breeze.", day)


def record_exception(db, delivery, name, day, matches):
    if matches != 1:
        detail = "Multiple roster profiles match" if matches else "No matching roster profile"
        add_item(db,"check-"+delivery,"Attendance match",name,"",detail,day)


@router.get("/ministry/request/{kind}")
async def public_form(request: Request, kind: str):
    if kind not in REQUESTS:
        raise HTTPException(404)
    native = request.app.state.db.execute("SELECT url FROM ministry_forms WHERE kind=?", (kind,)).fetchone()
    if native and PUBLIC_FORM.fullmatch(native[0]):
        return RedirectResponse(native[0], 303)
    return render("ministry_form.html", kind=kind, item=REQUESTS[kind])


@router.post("/ministry/request/{kind}")
async def submit_request(request: Request, kind: str):
    if kind not in REQUESTS:
        raise HTTPException(404)
    data = await fields(request)
    name,email = data.get("name","").strip(),data.get("email","").strip().lower()
    choice = data.get("choice","")
    allowed = REQUESTS[kind][2]
    if not (1 <= len(name) <= 160 and valid_email(email) and data.get("consent")=="yes"
            and (choice in allowed if allowed else choice=="")):
        return render("ministry_form.html",422,kind=kind,item=REQUESTS[kind],error="Check your name, email and selections.",values=data)
    db=request.app.state.db
    day=today().isoformat()
    stamp=datetime.now(LOCAL)
    source=hmac.new(request.app.state.key,"\0".join((kind,email,name.casefold(),choice,day)).encode(),hashlib.sha256).hexdigest()
    bucket=int(stamp.timestamp())//600
    with transaction(db):
        db.execute("DELETE FROM ministry_rate WHERE bucket<?",(bucket,))
        count=db.execute("""INSERT INTO ministry_rate VALUES(?,1) ON CONFLICT(bucket)
            DO UPDATE SET count=count+1 RETURNING count""",(bucket,)).fetchone()[0]
        if count>180:
            raise HTTPException(429,"Please try again later.")
        add_item(db,source,REQUESTS[kind][0],name,email,choice,day)
    return RedirectResponse("/ministry/received",303)


@router.get("/ministry/received")
async def receipt():
    return render("ministry_form.html",received=True)


@router.get("/ministry/events")
async def calendar(request: Request):
    now=datetime.now(LOCAL)
    events=request.app.state.db.execute("""SELECT title,starts,place,registration FROM ministry_events
        WHERE starts>=? ORDER BY starts,title""",(now.date().isoformat(),)).fetchall()
    return render("ministry_calendar.html",events=events)


@router.get("/office/inbox")
async def inbox(request: Request, state: str="open"):
    user=require_office(request)
    if not user:
        return redirect("/login")
    if state not in ("open","complete","mine","overdue","unassigned","preferences"):
        raise HTTPException(422,"Choose an inbox filter.")
    db=request.app.state.db
    rows=db.execute("""SELECT id,kind,name,email,choice,day,due,owner,state FROM ministry_inbox
        WHERE (state='Complete')=? AND (?!='mine' OR owner=?) ORDER BY due,id""",
        (state=="complete",state,user["email"])).fetchall()
    staff=db.execute("SELECT email FROM office_members WHERE role='office' AND disabled=0 ORDER BY email").fetchall()
    from engagement import OUTCOMES
    day=today().isoformat()
    if state=="overdue":
        rows=[row for row in rows if row[6]<day]
    elif state=="unassigned":
        rows=[row for row in rows if not row[7]]
    elif state=="preferences":
        rows=[row for row in rows if row[1]==REQUESTS["preferences"][0]]
    steps={}
    for row,stamp,outcome,actor in db.execute("SELECT request,day,outcome,actor FROM tracking_contacts ORDER BY id"):
        steps.setdefault(row,[]).append((stamp,outcome,actor))
    return render("ministry_inbox.html",user=user,rows=rows,staff=staff,states=STATUSES,state=state,
                  contacts=steps,outcomes=OUTCOMES,day=day)


@router.post("/office/inbox/{item_id}")
async def update_item(request: Request,item_id: int):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    db=request.app.state.db
    owner,state=data.get("owner",""),data.get("state","")
    try:
        due=date.fromisoformat(data.get("due","")).isoformat()
    except ValueError:
        return invalid(user,"Choose a due date.","/office/inbox")
    if state not in STATUSES or (state!="Open" and not owner) or (owner and not db.execute(
        "SELECT 1 FROM office_members WHERE role='office' AND disabled=0 AND email=?",(owner,)).fetchone()):
        return invalid(user,"Choose an office owner and status.","/office/inbox")
    if not db.execute("UPDATE ministry_inbox SET owner=?,state=?,due=?,updated=? WHERE id=?",
                      (owner,state,due,today().isoformat(),item_id)).rowcount:
        raise HTTPException(404)
    from pilot import audit
    audit(db,user,0,str(item_id),"inbox status "+state)
    return redirect("/inbox")


@router.get("/office/ministry")
async def ministry_setup(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    db=request.app.state.db
    return render("ministry_setup.html",user=user,kinds=REQUESTS,forms=dict(db.execute("SELECT * FROM ministry_forms")),
                  events=db.execute("SELECT id,title,starts FROM ministry_events WHERE starts>=? ORDER BY starts",(today().isoformat(),)).fetchall())


@router.post("/office/ministry/form")
async def set_form(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    kind,url=data.get("kind",""),data.get("url","").strip()
    if kind not in REQUESTS or (url and not PUBLIC_FORM.fullmatch(url)):
        return invalid(user,"Use the public form link from KingsWord Chicago’s Breeze account.","/office/ministry")
    db=request.app.state.db
    if url:
        db.execute("INSERT INTO ministry_forms VALUES(?,?) ON CONFLICT(kind) DO UPDATE SET url=excluded.url",(kind,url))
    else:
        db.execute("DELETE FROM ministry_forms WHERE kind=?",(kind,))
    return redirect("/ministry")


@router.post("/office/ministry/event")
async def publish_event(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    db=request.app.state.db
    if data.get("unpublish","").isdigit():
        db.execute("DELETE FROM ministry_events WHERE id=?",(int(data["unpublish"]),))
        return redirect("/ministry")
    title,place,url=(data.get(k,"").strip() for k in ("title","place","url"))
    try:
        starts=datetime.strptime(data.get("starts",""),"%Y-%m-%dT%H:%M")
        if starts.date()<today() or not 1<=len(title)<=120 or not 1<=len(place)<=180 or (url and not PUBLIC_FORM.fullmatch(url)):
            raise ValueError()
    except ValueError:
        return invalid(user,"Enter the event title, Chicago date, time and location. Registration links must be published Chicago Breeze forms.","/office/ministry")
    db.execute("""INSERT INTO ministry_events(title,starts,place,registration) VALUES(?,?,?,?)
        ON CONFLICT(title,starts) DO UPDATE SET place=excluded.place,registration=excluded.registration""",
        (title,starts.isoformat(timespec="minutes"),place,url))
    return redirect("/ministry")
