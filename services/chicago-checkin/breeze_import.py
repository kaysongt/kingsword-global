"""Read-only Breeze imports for the private Chicago office."""
import asyncio
from collections import defaultdict
from datetime import date, datetime, timedelta
import hashlib
import json
import logging
import os
import re

from fastapi import APIRouter, Request

import breeze_attendance as breeze
from office import LOCAL, fields, redirect, render, require_office, valid_email
from pathway import SOURCES
from pilot import identity, invalid, transaction

router = APIRouter(prefix="/office")
log = logging.getLogger("uvicorn.error")
PILOT = "Chicago office pilot"
SCOPES = {"pilot": "Chicago office pilot", "directory": "Chicago directory", "full": "Chicago directory and activity"}
PAGE = 50


def initialize(db):
    history_schema(db)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS breeze_directory (
            pid TEXT PRIMARY KEY, first TEXT NOT NULL, last TEXT NOT NULL, match_key TEXT,
            visit TEXT, signup TEXT);
        CREATE TABLE IF NOT EXISTS breeze_imports(
            job TEXT PRIMARY KEY, scope TEXT NOT NULL, started TEXT NOT NULL,
            finished TEXT, state TEXT NOT NULL, report TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS breeze_history(
            instance TEXT NOT NULL, day TEXT NOT NULL, pid TEXT NOT NULL,
            PRIMARY KEY(instance,pid));
    """)


def identifier(value):
    return str(value) if re.fullmatch(r"[1-9][0-9]{0,17}", str(value)) else None


def addresses(person):
    """Use only explicit email fields; ignore notes, emergency contacts and household data."""
    emails = set()
    def collect(item, depth=0):
        if depth > 4:
            return
        if isinstance(item, list):
            for child in item:
                collect(child, depth+1)
        if isinstance(item, dict):
            for key in ("email", "email_address", "address", "email_primary", "primary_email"):
                value = item.get(key)
                if isinstance(value, str) and valid_email(value.strip()):
                    emails.add(value.strip().casefold())
                elif key == "email" and isinstance(value, (list, dict)):
                    collect(value, depth+1)
            for key, value in item.items():
                if str(key).isdigit() or key in ("details", "emails", "email_addresses"):
                    collect(value, depth+1)
    collect(person)
    return emails


async def profiles():
    rows = {}
    for start in range(0, 5001, PAGE):
        data = await breeze.api("people", details=1, limit=PAGE, offset=start)
        if not isinstance(data, list) or len(data) > PAGE:
            raise ValueError("people response")
        for row in data:
            pid = identifier(row.get("id")) if isinstance(row, dict) else None
            if not pid or pid in rows:
                raise ValueError("people page")
            if any(str(row.get(k, "")).lower() in ("1", "yes", "true") for k in ("archived","is_archived")):
                continue
            first, last = (row.get(k) or "" for k in ("first_name", "last_name"))
            if not isinstance(first, str) or not isinstance(last, str):
                raise ValueError("people names")
            rows[pid] = (first.strip(), last.strip(), addresses(row))
        if len(data) < PAGE:
            if not rows:
                raise ValueError("empty directory")
            return rows
    raise ValueError("people limit")


def select_people(rows, targets, key, scope):
    by_email = defaultdict(set)
    for pid, (_, _, emails) in rows.items():
        for email in emails:
            by_email[email].add(pid)
    pilot = {}
    for address in targets:
        ids = by_email.get(address, set())
        if len(ids) == 1:
            pid = next(iter(ids))
            first, last, emails = rows[pid]
            if first and last and len(emails & targets) == 1:
                pilot[pid] = address
    # A verified export can disambiguate the initial administrator if the sign-in
    # address differs from the Breeze address. Never attach a new email to Breeze.
    initial = os.getenv("OFFICE_INITIAL_EMAIL", "").strip().casefold()
    expected = os.getenv("CHICAGO_PILOT_PROFILE_HASH", "")
    if initial in targets and expected and not by_email.get(initial):
        for pid, (first, last, emails) in rows.items():
            candidate = "\0".join((initial,pid,first.casefold(),last.casefold()))
            if first and last and not (emails & targets) and hashlib.sha256(candidate.encode()).hexdigest() == expected:
                pilot[pid] = None
    selected = {}
    for pid, (first, last, emails) in rows.items():
        if scope == "pilot" and pid not in pilot:
            continue
        email = pilot.get(pid) or (next(iter(emails)) if len(emails) == 1 else None)
        match = identity(key, first, last, email) if email and first and last else None
        if scope == "directory" and pid not in pilot:
            match = None
        selected[pid] = (first, last, match)
    return selected, set(pilot)


async def entry_dates(form, chosen):
    entries = await breeze.api("forms/list_form_entries", form_id=form, details=0)
    if isinstance(entries, dict) and entries and all(identifier(k) for k in entries):
        entries = list(entries.values())
    if not isinstance(entries, list):
        raise ValueError("form list")
    dates, unlinked, orphan = {}, 0, 0
    for item in entries:
        if not isinstance(item, dict) or str(item.get("form_id")) != form:
            orphan += 1
            continue
        pid = identifier(item.get("person_id"))
        if not pid:
            unlinked += 1
        elif pid in chosen:
            day = date.fromisoformat(str(item.get("created_on"))[:10]).isoformat()
            dates[pid] = min(dates.get(pid, day), day)
    if orphan:
        log.warning("Chicago Breeze import form %s unmatched source rows=%d total=%d",form,orphan,len(entries))
        raise ValueError("form source")
    return dates, len(entries), unlinked


async def attendance(chosen, end):
    start = end - timedelta(weeks=11)
    calendar = await breeze.dated_events(start.isoformat(), end.isoformat())
    results = {}
    skipped = 0
    recorded = 0
    for day, events in sorted(calendar.items()):
        d = date.fromisoformat(day)
        if d.weekday() != 6 or not start <= d <= end:
            continue
        services = [k for k, name in events.items() if identifier(k) and service_name(name)]
        if len(services) != 1:
            skipped += 1
            continue
        instance = services[0]
        records = await breeze.api("events/attendance/list", instance_id=instance, type="person", details="false")
        ids = attendance_ids(records, instance)
        recorded += len(ids)
        results[instance] = (day, ids.intersection(chosen))
    return results, skipped, recorded


def launch_addresses(db):
    accounts = set()
    for prefix in ("OFFICE_INITIAL", "OFFICE_SECOND"):
        email = os.getenv(prefix + "_EMAIL", "").strip().casefold()
        if email and db.execute("""SELECT 1 FROM office_members
            WHERE email=? AND role='office' AND disabled=0""", (email,)).fetchone():
            accounts.add(email)
    return accounts


def save_snapshot(db, job, chosen, pilot, dates, history, report, scope):
    with transaction(db):
        group = db.execute("SELECT id FROM pilot_groups WHERE name=?", (PILOT,)).fetchone()
        private = group and not db.execute("SELECT 1 FROM pilot_grants WHERE gid=?", group).fetchone()
        for pid, (first, last, match) in chosen.items():
            db.execute("""INSERT INTO breeze_directory VALUES(?,?,?,?,?,?)
                ON CONFLICT(pid) DO UPDATE SET first=excluded.first,last=excluded.last,
                match_key=excluded.match_key,visit=COALESCE(excluded.visit,visit),
                signup=COALESCE(excluded.signup,signup)""",
                (pid, first, last, match, dates.get("visit", {}).get(pid), dates.get("connect", {}).get(pid)))
            if pid in pilot and private:
                db.execute("""INSERT INTO pilot_people VALUES(?,?,?,?,'','')
                    ON CONFLICT(pid) DO UPDATE SET identity=COALESCE(identity,excluded.identity)
                    WHERE first=excluded.first AND last=excluded.last""", (pid, first, last, match))
                db.execute("""INSERT OR IGNORE INTO pilot_roster SELECT ?,pid FROM pilot_people
                    WHERE pid=? AND first=? AND last=? AND identity IS ?""", (group[0],pid,first,last,match))
            for kind, mapped in dates.items():
                if pid in mapped:
                    db.execute("""INSERT INTO ministry_pathway SELECT ?,pid,? FROM pilot_people
                        WHERE pid=? AND EXISTS(SELECT 1 FROM pilot_roster r WHERE r.pid=pilot_people.pid)
                        ON CONFLICT(kind,pid) DO UPDATE SET day=min(day,excluded.day)""",
                        (kind,mapped[pid],pid))
        if scope != "pilot":
            db.execute("CREATE TEMP TABLE IF NOT EXISTS imported_ids(pid TEXT PRIMARY KEY)")
            db.execute("DELETE FROM imported_ids")
            db.executemany("INSERT INTO imported_ids VALUES(?)", [(pid,) for pid in chosen])
            db.execute("DELETE FROM breeze_directory WHERE pid NOT IN (SELECT pid FROM imported_ids)")
            db.execute("DELETE FROM breeze_history WHERE pid NOT IN (SELECT pid FROM imported_ids)")
        for instance, (day, ids) in history.items():
            db.executemany("INSERT OR IGNORE INTO breeze_history VALUES(?,?,?)",
                           [(instance,day,pid) for pid in ids])
        report["stored"] = db.execute("SELECT count(*) FROM breeze_directory").fetchone()[0]
        report["pilot"] = sum(bool(db.execute("SELECT 1 FROM pilot_roster WHERE pid=? AND gid=?",
                                       (pid, group[0])).fetchone()) for pid in pilot) if private else 0
        state = "Review" if report["issues"] else "Complete"
        db.execute("UPDATE breeze_imports SET state=?,finished=CURRENT_TIMESTAMP,report=? WHERE job=?",
                   (state,json.dumps(report),job))


async def run(app, job, scope):
    db = app.state.db
    if scope not in SCOPES or not os.getenv("BREEZE_API_KEY"):
        return
    if not db.execute("""INSERT OR IGNORE INTO breeze_imports VALUES(?,?,CURRENT_TIMESTAMP,NULL,'Reading','{}')""",
                      (job,scope)).rowcount:
        return
    stage = "directory"
    try:
        targets = launch_addresses(db)
        rows = await profiles()
        chosen, pilot = select_people(rows, targets, app.state.key, scope)
        report = dict(available=len(rows), with_email=sum(bool(v[2]) for v in rows.values()),
                      selected=len(chosen), matches=len(pilot), targets=len(targets), issues=[])
        del rows
        if len(pilot) != len(targets):
            report["issues"].append("Some pilot profiles could not be matched. Verify their Breeze IDs before adding them to the roster.")
        dates, history = {}, {}
        activity_ids = pilot if scope == "directory" else chosen.keys()
        for kind, (_, form) in SOURCES.items():
            stage = kind
            try:
                mapped, total, unlinked = await entry_dates(form, activity_ids)
                dates[kind] = mapped
                report[kind] = dict(total=total, unlinked=unlinked, linked=len(mapped))
            except ValueError as exc:
                reason = str(exc) if str(exc) in ("form source","form list") else ("date" if "isoformat" in str(exc) else "read")
                log.warning("Chicago Breeze source %s unavailable reason=%s",kind,reason)
                report["issues"].append("Could not verify the " + SOURCES[kind][0] + " form.")
        if chosen:
            stage = "attendance"
            today = datetime.now(LOCAL).date()
            end = today - timedelta(days=(today.weekday()+1)%7)
            try:
                history, skipped, recorded = await attendance(activity_ids, end)
                report["recorded"] = recorded
                report["services"] = len(history)
                report["marks"] = sum(len(ids) for _,ids in history.values())
                report["skipped"] = skipped
                report["end"] = end.isoformat()
            except ValueError:
                report["issues"].append("Could not verify Sunday attendance.")
        stage = "storage"
        if targets != launch_addresses(db):
            raise ValueError("office accounts changed")
        save_snapshot(db, job, chosen, pilot, dates, history, report, scope)
        # Operational counts only. Never log names, emails, form answers or identifiers.
        counts = {k: v for k, v in report.items() if k != "issues"}
        log.info("Chicago Breeze import %s verified %s warnings=%d",scope,json.dumps(counts),len(report["issues"]))
    except Exception as exc:
        db.execute("""UPDATE breeze_imports SET state='Failed',finished=CURRENT_TIMESTAMP,report=?
            WHERE job=?""", (json.dumps({"issues":["Could not complete " + stage + ". Previous records are unchanged."]}),job))
        log.warning("Chicago Breeze import stopped during %s (%s).",stage,type(exc).__name__)


async def startup(app):
    config = os.getenv("CHICAGO_BREEZE_IMPORT", "")
    scope, _, key = config.partition(":")
    app.state.db.execute("""UPDATE breeze_imports SET state='Interrupted',finished=CURRENT_TIMESTAMP
        WHERE state='Reading'""")
    if re.fullmatch(r"[a-zA-Z0-9_-]{6,48}", key) and scope in SCOPES:
        job = "operator-" + key
        await run(app, job, scope)
        if scope == "full" and os.getenv("BREEZE_API_KEY"):
            row = app.state.db.execute("""SELECT report FROM breeze_imports
                WHERE job=? AND scope='full' AND state IN ('Complete','Review')""", (job,)).fetchone()
            if row:
                end = json.loads(row[0]).get("end")
                if end:
                    await backfill(app.state.db, date.fromisoformat(end))


@router.get("/breeze")
async def browse(request: Request, q: str = ""):
    user = require_office(request)
    if not user:
        return redirect("/login")
    db = request.app.state.db
    recent = db.execute("""SELECT scope,state,finished,report FROM breeze_imports
        ORDER BY rowid DESC LIMIT 1""").fetchone()
    query = q.strip().casefold()[:100]
    rows = db.execute("""SELECT d.pid,d.first,d.last,d.visit,d.signup,COUNT(DISTINCT h.day),MAX(h.day),
        EXISTS(SELECT 1 FROM pilot_roster r WHERE r.pid=d.pid)
        FROM breeze_directory d LEFT JOIN breeze_history h ON d.pid=h.pid
        GROUP BY d.pid ORDER BY d.last COLLATE NOCASE,d.first COLLATE NOCASE""").fetchall()
    filtered = [r for r in rows if not query or query in " ".join(r[0:3]).casefold()]
    visits = defaultdict(list)
    for pid, day in db.execute("SELECT DISTINCT pid,day FROM breeze_history ORDER BY day DESC"):
        visits[pid].append(day)
    services = db.execute("""WITH recorded AS (
            SELECT day,SUM(listed) AS records FROM breeze_service_reads
            WHERE result='Read' AND listed > 0 GROUP BY day),
        active AS (SELECT day, COUNT(DISTINCT pid) AS people FROM breeze_history
            WHERE pid IN (SELECT pid FROM breeze_directory) GROUP BY day)
        SELECT day,records,COALESCE(people,0) FROM recorded LEFT JOIN active USING(day)
        UNION ALL SELECT day,NULL,people FROM active WHERE day NOT IN (SELECT day FROM recorded)
        ORDER BY day DESC""").fetchall()
    other = db.execute("SELECT day,listed FROM breeze_review_days ORDER BY day DESC").fetchall()
    return render("breeze_import.html", user=user, rows=filtered, total=len(rows), q=q[:100],
                  history=history_status(db), visits=visits, services=services, other=other,
                  report=json.loads(recent[3]) if recent else {}, recent=recent, scopes=SCOPES)


@router.post("/breeze")
async def refresh(request: Request):
    user = require_office(request)
    if not user:
        return redirect("/login")
    data = await fields(request, user)
    scope = data.get("scope")
    if scope not in SCOPES or not os.getenv("BREEZE_API_KEY"):
        return invalid(user,"Choose a connected Breeze source.","/office/breeze")
    task = request.app.state.import_task
    if task and not task.done():
        return invalid(user,"An import is already running. Review the current progress before refreshing.","/office/breeze")
    from secrets import token_hex
    job = "staff-" + token_hex(12)
    request.app.state.import_task = asyncio.create_task(run(request.app, job, scope))
    return redirect("/breeze")


def history_schema(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS breeze_service_reads (
            instance TEXT PRIMARY KEY, day TEXT NOT NULL, result TEXT NOT NULL,
            listed INTEGER, linked INTEGER, updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS breeze_review_days (
            day TEXT PRIMARY KEY, listed INTEGER);
        CREATE TABLE IF NOT EXISTS breeze_years (
            start TEXT NOT NULL, finish TEXT NOT NULL, skipped INTEGER NOT NULL, services INTEGER NOT NULL,
            PRIMARY KEY(start,finish));
    """)


def history_status(db):
    total, checked, failed, listed, linked = db.execute("""SELECT COUNT(*),
        COALESCE(SUM(result='Read'),0), COALESCE(SUM(result='Review'),0),
        COALESCE(SUM(listed),0), COALESCE(SUM(linked),0) FROM breeze_service_reads""").fetchone()
    days, visits, people, first, last = db.execute("""SELECT count(DISTINCT day),count(*),
        count(DISTINCT pid),min(day),max(day) FROM (SELECT DISTINCT day,pid FROM breeze_history
        WHERE pid IN (SELECT pid FROM breeze_directory))""").fetchone()
    skipped = db.execute("SELECT COALESCE(SUM(skipped),0) FROM breeze_years").fetchone()[0]
    return dict(total=total, checked=checked, failed=failed, listed=listed, linked=linked,
                days=days, visits=visits, people=people, first=first, last=last, skipped=skipped)


def service_name(name):
    cleaned = " ".join(name.lower().split())
    return bool(re.search(r"\b(sg[ -]?sunday|sunday(?: morning)?(?: worship)? service|sunday worship|sunday celebration|sunday am)\b",cleaned)
                and not re.search(r"\b(youth|kid[s]?|children|teens?|volunteers?|rehearsal|training|test|setup|pre[- ]service)\b",cleaned))


async def calendar_range(start, end):
    try:
        return await breeze.dated_events(start.isoformat(),end.isoformat())
    except ValueError as exc:
        if (end-start).days < 10 or "complete event list" not in str(exc):
            raise
        mid = start + (end-start)//2
        return {**await calendar_range(start, mid), **await calendar_range(mid+timedelta(days=1),end)}


async def discover_services(db, end):
    ranges = [(date(year,1,1),min(end,date(year,12,31))) for year in range(end.year,2014,-1)]
    ranges.append((date(1990,1,1),date(2014,12,31)))
    for start, finish in ranges:
        if db.execute("SELECT 1 FROM breeze_years WHERE start=? AND finish=?",(str(start),str(finish))).fetchone():
            continue
        events = await calendar_range(start, finish)
        skipped = 0
        services = []
        for day, items in events.items():
            sunday = date.fromisoformat(day)
            if not start <= sunday <= finish or sunday.weekday() != 6:
                continue
            matches = [key for key,name in items.items() if identifier(key) and service_name(name)]
            skipped += int(not matches)
            services.extend((key, day) for key in matches)
        with transaction(db):
            db.executemany("INSERT OR IGNORE INTO breeze_service_reads(instance,day,result) VALUES(?,?,'Pending')",services)
            db.execute("INSERT INTO breeze_years VALUES(?,?,?,?)",(str(start),str(finish),skipped,len(services)))
        log.info("Chicago Breeze history year=%d services=%d other_dates=%d",start.year,len(services),skipped)


def attendance_ids(records, instance):
    if isinstance(records,dict) and records and all(identifier(k) for k in records):
        records = list(records.values())
    if not isinstance(records,list):
        raise ValueError("attendance list")
    people=set()
    for row in records:
        if not isinstance(row,dict) or str(row.get("instance_id")) != instance:
            raise ValueError("attendance source")
        pid=identifier(row.get("person_id"))
        if pid:
            people.add(pid)
    return people


async def review_other_dates(db):
    # Count unclassified events without attaching them to a worship service or person.
    for start, finish, skipped in db.execute("SELECT start, finish, skipped FROM breeze_years WHERE skipped>0").fetchall():
        count = db.execute("""SELECT COUNT(*) FROM breeze_review_days
            WHERE day BETWEEN ? AND ? AND listed IS NOT NULL""", (start, finish)).fetchone()[0]
        if count >= skipped:
            continue
        events = await calendar_range(date.fromisoformat(start),date.fromisoformat(finish))
        for day, items in events.items():
            if not start <= day <= finish or date.fromisoformat(day).weekday() != 6:
                continue
            if any(service_name(name) for name in items.values()):
                continue
            if db.execute("SELECT 1 FROM breeze_review_days WHERE day=? AND listed IS NOT NULL",(day,)).fetchone():
                continue
            seen = set()
            try:
                for instance in items:
                    if not identifier(instance):
                        raise ValueError("unverified event")
                    records = await breeze.api("events/attendance/list",instance_id=instance,type="person",details="false")
                    seen.update(attendance_ids(records,instance))
                listed = len(seen)
            except ValueError:
                listed = None
            db.execute("INSERT OR REPLACE INTO breeze_review_days VALUES(?,?)",(day,listed))
    result = db.execute("""SELECT COUNT(*),COUNT(listed),COALESCE(SUM(listed),0)
        FROM breeze_review_days""").fetchone()
    log.info("Chicago Breeze history other_dates=%d checked=%d records=%d",*result)


async def backfill(db, end):
    if not db.execute("SELECT 1 FROM breeze_directory").fetchone():
        return
    try:
        await discover_services(db, end)
        log.info("Chicago Breeze history inventory %s",json.dumps(history_status(db)))
        try:
            await review_other_dates(db)
        except ValueError:
            log.warning("Chicago Breeze history needs review for unclassified Sunday dates.")
        work = db.execute("""SELECT instance,day FROM breeze_service_reads WHERE result!='Read'
            ORDER BY day DESC""").fetchall()
        failures = 0
        for n,(instance,day) in enumerate(work,1):
            try:
                records = await breeze.api("events/attendance/list",instance_id=instance,type="person",details="false")
                ids = attendance_ids(records,instance)
            except ValueError as exc:
                db.execute("UPDATE breeze_service_reads SET result='Review' WHERE instance=?",(instance,))
                failures += 1
                if failures >= 3:
                    log.warning("Chicago Breeze history paused after consecutive errors (%s).",
                                str(exc) if str(exc) in ("attendance list","attendance source") else "read")
                    return
                continue
            failures = 0
            with transaction(db):
                matches = ids.intersection(r[0] for r in db.execute("SELECT pid FROM breeze_directory"))
                db.executemany("INSERT OR IGNORE INTO breeze_history VALUES(?,?,?)",[(instance,day,pid) for pid in matches])
                db.execute("""UPDATE breeze_service_reads SET result='Read', listed=?, linked=?,
                    updated=CURRENT_TIMESTAMP WHERE instance=?""",(len(ids),len(matches),instance))
            if n == 1 or n % 20 == 0:
                log.info("Chicago Breeze history progress %s",json.dumps(history_status(db)))
        log.info("Chicago Breeze history finished %s",json.dumps(history_status(db)))
    except Exception as exc:
        log.warning("Chicago Breeze history paused (%s).",type(exc).__name__)
