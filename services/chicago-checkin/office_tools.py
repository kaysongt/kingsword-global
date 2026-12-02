"""Office communication calendar and finance-only fund crosswalk."""
import os
from datetime import date
from fastapi import APIRouter, HTTPException, Request
from office import fields, redirect, render, require_office
from pilot import MESSAGES, invalid

router=APIRouter(prefix="/office")


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS ministry_messages(id INTEGER PRIMARY KEY,day TEXT NOT NULL,kind TEXT NOT NULL,
            subject TEXT NOT NULL,body TEXT NOT NULL,audience TEXT NOT NULL,state TEXT NOT NULL,
            UNIQUE(day,kind));
        CREATE TABLE IF NOT EXISTS ministry_funds(source TEXT PRIMARY KEY COLLATE NOCASE,fund TEXT NOT NULL,
            verified TEXT NOT NULL,actor TEXT NOT NULL);
    """)


@router.get("/messages/calendar")
async def messages(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    db=request.app.state.db
    rows=db.execute("SELECT id,day,kind,subject,body,audience,state FROM ministry_messages ORDER BY day DESC,id DESC").fetchall()
    return render("ministry_messages.html",user=user,rows=rows,kinds=MESSAGES)


@router.post("/messages/calendar")
async def message(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user,max_bytes=20000)
    db=request.app.state.db
    if data.get("id","").isdigit():
        state=data.get("state")
        if state not in ("Draft","Scheduled in Breeze","Sent in Breeze"):
            raise HTTPException(422)
        if not db.execute("UPDATE ministry_messages SET state=? WHERE id=?",(state,data["id"])).rowcount:
            raise HTTPException(404)
    else:
        try:
            day=date.fromisoformat(data.get("day","")).isoformat()
            kind=data.get("kind")
            subject,body,audience=(data.get(k,"").strip() for k in ("subject","body","audience"))
            if kind not in MESSAGES or not 1<=len(subject)<=160 or not 1<=len(body)<=3000 or not 1<=len(audience)<=180:
                raise ValueError()
        except ValueError:
            return invalid(user,"Choose a date and include the subject, approved wording and opt-in audience.","/office/messages/calendar")
        if not db.execute("""INSERT INTO ministry_messages(day,kind,subject,body,audience,state) VALUES(?,?,?,?,?,'Draft')
            ON CONFLICT(day,kind) DO UPDATE SET subject=excluded.subject,body=excluded.body,audience=excluded.audience
            WHERE ministry_messages.state='Draft'""",(day,kind,subject,body,audience)).rowcount:
            return invalid(user,"Return this entry to Draft before changing its wording.","/office/messages/calendar")
    return redirect("/messages/calendar")


def can_finance(user):
    readers={x.strip().casefold() for x in os.getenv("CHICAGO_FINANCE_READERS","").split(",") if x.strip()}
    return user and user["role"]=="office" and user["email"].casefold() in readers


@router.get("/finance")
async def finance(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    if not can_finance(user):
        raise HTTPException(403,"Chicago finance access required.")
    return render("ministry_finance.html",user=user,funds=request.app.state.db.execute(
        "SELECT source,fund,verified FROM ministry_funds ORDER BY source").fetchall())


@router.post("/finance")
async def fund_map(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    if not can_finance(user):
        raise HTTPException(403,"Chicago finance access required.")
    data=await fields(request,user)
    source,fund=(data.get(k,"").strip() for k in ("source","fund"))
    if not all(1<=len(x)<=100 for x in (source,fund)) or data.get("verified")!="yes":
        return invalid(user,"Confirm the source category and the exact fund in Breeze.","/office/finance")
    request.app.state.db.execute("""INSERT INTO ministry_funds VALUES(?,?,CURRENT_DATE,?) ON CONFLICT(source)
        DO UPDATE SET fund=excluded.fund,verified=excluded.verified,actor=excluded.actor""",(source,fund,user["email"]))
    return redirect("/finance")
