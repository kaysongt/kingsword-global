"""Read only the Breeze records needed to review Chicago's membership pathway."""
from datetime import date
import json
import os
from fastapi import APIRouter, Request
import breeze_attendance as breeze
from office import fields, redirect, render, require_office
from pilot import audit, group_for, invalid, transaction

router=APIRouter(prefix="/office")
SOURCES={"visit":("First visit","1057466"),"connect":("Connect registration","729562")}


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS ministry_pathway(kind TEXT,pid TEXT,day TEXT NOT NULL,
        PRIMARY KEY(kind,pid))""")
    db.execute("""CREATE TABLE IF NOT EXISTS ministry_sync(kind TEXT PRIMARY KEY,updated TEXT NOT NULL,
        unlinked INTEGER NOT NULL)""")


@router.get("/pathway")
async def pathway(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    db=request.app.state.db
    people=db.execute("""SELECT p.pid,p.first,p.last,v.day,c.day,p.connect,p.training,
        (SELECT group_concat(name,', ') FROM pilot_groups g JOIN pilot_roster r ON r.gid=g.id WHERE r.pid=p.pid)
        FROM pilot_people p LEFT JOIN ministry_pathway v ON v.pid=p.pid AND v.kind='visit'
        LEFT JOIN ministry_pathway c ON c.pid=p.pid AND c.kind='connect'
        WHERE EXISTS(SELECT 1 FROM pilot_roster r WHERE r.pid=p.pid) ORDER BY p.last,p.first""").fetchall()
    return render("ministry_pathway.html",user=user,people=people,sources=SOURCES,
                  synced={k:(d,n) for k,d,n in db.execute("SELECT * FROM ministry_sync")},
                  groups=db.execute("SELECT id,name FROM pilot_groups ORDER BY name").fetchall(),
                  enabled=bool(os.getenv("BREEZE_API_KEY")))


@router.post("/pathway/forms")
async def refresh_forms(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    kind=data.get("kind","")
    if kind not in SOURCES:
        return invalid(user,"Choose a pathway source.","/office/pathway")
    db=request.app.state.db
    form=SOURCES[kind][1]
    try:
        rows=await breeze.api("forms/list_form_entries",form_id=form,details=0)
        if not isinstance(rows,list):
            raise ValueError("Breeze returned an unreadable form entry list.")
        found={}
        unknown=0
        for row in rows:
            if not isinstance(row,dict) or str(row.get("form_id",""))!=form:
                raise ValueError("Could not verify the source of every entry.")
            pid=str(row.get("person_id") or "")
            if not pid.isascii() or not pid.isdigit() or pid=="0":
                unknown+=1
                continue
            d=date.fromisoformat(str(row.get("created_on",""))[:10]).isoformat()
            found[pid]=min(found.get(pid,d),d)
        breeze.require_current(request,user)
        with transaction(db):
            db.execute("DELETE FROM ministry_pathway WHERE kind=?",(kind,))
            db.executemany("""INSERT INTO ministry_pathway SELECT ?,pid,? FROM pilot_people
                WHERE pid=? AND EXISTS (SELECT 1 FROM pilot_roster r WHERE r.pid=pilot_people.pid)""",
                [(kind,d,pid) for pid,d in found.items()])
            db.execute("""INSERT INTO ministry_sync VALUES(?,CURRENT_TIMESTAMP,?)
                ON CONFLICT(kind) DO UPDATE SET updated=excluded.updated,unlinked=excluded.unlinked""",(kind,unknown))
    except ValueError as exc:
        return invalid(user,str(exc),"/office/pathway")
    return redirect("/pathway")


@router.post("/pathway/tag")
async def import_tag(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    raw=data.get("tag","").strip()
    group=data.get("group","")
    if not raw.isascii() or not raw.isdigit() or not 1<=len(raw)<=18 or not group.isdigit() or len(group)>12:
        return invalid(user,"Enter the numeric Breeze tag ID and choose a group.","/office/pathway")
    gid=int(group)
    db=request.app.state.db
    group_for(db,user,gid)
    try:
        rows=await breeze.api("people",filter_json=json.dumps({"tag_contains":"y_"+raw}),details=0)
        if not isinstance(rows,list) or len(rows)>1000:
            raise ValueError("Choose a verified Chicago group tag with up to 1,000 people.")
        people=[]
        for row in rows:
            if not isinstance(row,dict):
                raise ValueError("Invalid Breeze roster.")
            pid=str(row.get("id",""))
            first,last=row.get("first_name"),row.get("last_name")
            if not pid.isascii() or not pid.isdigit() or not isinstance(first,str) or not first.strip() or not isinstance(last,str) or not last.strip():
                raise ValueError("Breeze returned an incomplete profile. Review the tag in Breeze.")
            people.append((pid,first,last))
        breeze.require_current(request,user)
        with transaction(db):
            db.executemany("""INSERT INTO pilot_people(pid,first,last,connect,training) VALUES(?,?,?,'','')
                ON CONFLICT(pid) DO NOTHING""",people)
            db.executemany("INSERT OR IGNORE INTO pilot_roster VALUES(?,?)",[(gid,pid) for pid,_,_ in people])
            audit(db,user,gid,raw,"roster refreshed from Breeze tag")
    except ValueError as exc:
        return invalid(user,str(exc),"/office/pathway")
    return redirect(f"/groups/{gid}")

# Each audience is based on positive evidence. Tags are additive, and only these exact
# ministry milestone tags can be written. Consent, finance and pastoral-care groups are excluded.
MILESTONES={
    "visit":"Chicago · Welcome card received",
    "signup":"Chicago · Connect registered",
    "attended":"Chicago · Connect attended",
    "trained":"Chicago · Believers’ Training completed",
}


def milestones(db,kind):
    query="""SELECT p.pid,p.first,p.last FROM pilot_people p WHERE EXISTS
        (SELECT 1 FROM pilot_roster r WHERE r.pid=p.pid) AND (
          (? IN ('visit','signup') AND EXISTS(SELECT 1 FROM ministry_pathway m WHERE m.pid=p.pid AND m.kind=?))
          OR (?='attended' AND p.connect='yes') OR (?='trained' AND p.training='yes'))
        ORDER BY p.last,p.first"""
    return db.execute(query,(kind,"connect" if kind=="signup" else "visit",kind,kind)).fetchall()


async def milestone_tag(kind):
    tags=await breeze.api("tags/list_tags")
    if not isinstance(tags,list):
        raise ValueError("Breeze did not return a tag list.")
    matches=[str(t["id"]) for t in tags if isinstance(t,dict) and t.get("name")==MILESTONES[kind] and str(t.get("id","")).isdigit()]
    if len(matches)!=1:
        raise ValueError("In Breeze, create or verify exactly one tag with the displayed name, then reopen the preview.")
    return matches[0]


async def tagged_ids(tag):
    rows=await breeze.api("people",filter_json=json.dumps({"tag_contains":"y_"+tag}),details=0)
    if not isinstance(rows,list) or any(not isinstance(p,dict) or not str(p.get("id","")).isdigit() for p in rows):
        raise ValueError("Breeze could not verify the people assigned to this tag.")
    return {str(p["id"]) for p in rows}


@router.get("/milestones")
async def preview(request: Request,kind:str="visit",compare:int=0):
    user=require_office(request)
    if not user:
        return redirect("/login")
    if kind not in MILESTONES:
        return invalid(user,"Choose a milestone.","/office/milestones")
    rows=milestones(request.app.state.db,kind)
    tag=None
    existing=set()
    error=""
    if compare:
        try:
            tag=await milestone_tag(kind)
            existing=await tagged_ids(tag)
            breeze.require_current(request,user)
        except ValueError as exc:
            error=str(exc)
            tag=None
    return render("ministry_milestones.html",user=user,kind=kind,kinds=MILESTONES,rows=rows,tag=tag,
                  existing=existing,error=error,enabled=bool(os.getenv("BREEZE_API_KEY")))


@router.post("/milestones")
async def apply_milestone(request: Request):
    user=require_office(request)
    if not user:
        return redirect("/login")
    data=await fields(request,user)
    kind,pid=data.get("kind",""),data.get("pid","")
    db=request.app.state.db
    try:
        if kind not in MILESTONES or not any(p[0]==pid for p in milestones(db,kind)):
            raise ValueError("The profile has no verified record for this milestone.")
        tag=await milestone_tag(kind)
        if tag!=data.get("tag"):
            raise ValueError("The selected tag changed. Reopen the comparison.")
        existing=await tagged_ids(tag)
        breeze.require_current(request,user)
        if pid not in existing:
            if not any(p[0]==pid for p in milestones(db,kind)):
                raise ValueError("The underlying milestone changed.")
            if await breeze.api("tags/assign",person_id=pid,tag_id=tag) is not True:
                raise ValueError("Breeze did not confirm the update. Compare again before acting.")
        audit(db,user,0,pid,"verified milestone tag "+kind)
    except ValueError as exc:
        return invalid(user,str(exc),"/office/milestones")
    return redirect("/milestones?kind="+kind+"&compare=1")
