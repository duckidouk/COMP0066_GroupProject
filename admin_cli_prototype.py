import calendar
from contextlib import contextmanager
import os
import random
import re
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd

sys.modules.setdefault("admin_cli_prototype", sys.modules[__name__])
import admin_reports as reports

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = os.path.join(HERE, "schema_stats.sql")
DB = os.environ.get("DB_PATH", os.path.join(HERE, "therapylink_demo.db"))

_fixed_now = None   # No fake time is set, for use inside this file only


def now():      # Needs no input, so that it can be faked for testing. 
    return _fixed_now or datetime.now()     # datetime.now() is the real clock
# NOW is now a function, which returns the real time unless set_now has faked it. 
# It exists so tests can control time.


def set_now(when):
    global _fixed_now
    _fixed_now = when

ROLE = {"admin": "admin", "practitioner": "MHWP", "patient": "patient"}
GENDERS = [("female", "female"), ("male", "male"),
           ("non_binary", "non binary"), ("prefer_not_to_say", "prefer not to say")]
GENDER_LABEL = dict(GENDERS)    # add a new gender to GENDERS, GENDER_LABEL updates itself
MIN_GROUP = 3   # smaller groups are hidden in the reports. Small groups are hidden to protect the privacy of the patients
WIDTH = 58


class BusinessRuleError(Exception):   
    # only to tell apart from other errors
    # inherits everything from Exception
    pass


# ---------------------------------------------------------------- tools
# SQLite has no real datetime type, so dates are stored as text.
# `ts` (timestamp) turns a datetime into text for the database
# `show` converts it back to something readable

def ts(d):
    return d.strftime("%Y-%m-%d %H:%M")


def show(t):
    return datetime.strptime(t, "%Y-%m-%d %H:%M").strftime("%a %d %b %H:%M")    
    # `strftime` turns a datetime into text
    # `strptime` turns text into a datetime 
    # show("2026-11-21 14:30")   output: "Sat 21 Nov 14:30"


def show_date(iso):
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y") if iso else "not given"  


def week_bounds():
    today = now()
    monday = (today - timedelta(days=today.weekday())).replace(hour=0, minute=0)    # weekday() gives the day of the week as a number. Monday is 0, Tuesday is 1
    return monday, monday + timedelta(days=7)


def heading(text):
    print("\n" + "=" * WIDTH)
    print(" " + text)
    print("=" * WIDTH)


def frame(conn, sql, params=()):    # `frame` runs SQL into a pandas DataFrame
    cur = conn.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return pd.DataFrame([tuple(r) for r in cur.fetchall()], columns=cols)


# ---------------------------------------------------------------- input
def ask(prompt):
    return input(prompt).strip()    # .strip() removes spaces from the start and the end of the text


def ask_number(prompt, lo, hi):
    while True:
        answer = ask(prompt)    
        if answer.isdecimal() and lo <= int(answer) <= hi:  # ask() returns a string, so we need to check if it is a number
            return int(answer)
        print(f"  Please type a number from {lo} to {hi}.")


def ask_confirm(prompt):
    while True:
        answer = ask(prompt).lower()
        if answer in ("y", "n"):
            return answer == "y"
        print("  Please type y or n (capital Y or N also work).")


def ask_valid(prompt, parser):
    while True:
        value, problem = parser(ask(prompt))
        if problem is None:
            return value
        print("  " + problem)


def parse_name(name):
    name = " ".join(name.replace("\u2019", "'").split())    # changes the curly apostrophe to the straight apostrophe
    if not 2 <= len(name) <= 60:
        return None, "The name must be 2 to 60 characters."
    if not re.fullmatch(r"[^\W\d_]+\.?(?:(?: |['\-])[^\W\d_]+\.?)*", name):
        # [^\W\d_] : a word character, but not a digit and not an underscore
        # \.? : an optional dot
        # (?: |['\-]) : a space, an apostrophe or a hyphen
        return None, "Use letters only, with spaces, hyphens or apostrophes between parts. Example: Mary-Jane O'Neil"
    return name, None


def parse_email(email):
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return None, "That is not a valid email address. Example: name@example.org"
    return email, None


def parse_dob(dob):
    parts = dob.split("/")
    if len(parts) != 3 or not all(p.isdecimal() for p in parts) or len(parts[2]) != 4:
        return None, "Use the format DD/MM/YYYY. Example: 31/12/1998"

    day, month, year = map(int, parts)

    if year < 1900:
        return None, "The year must be 1900 or later."
    if month < 1 or month > 12:
        return None, "The month must be from 1 to 12."

    days_in_month = calendar.monthrange(year, month)[1]
    if day < 1 or day > days_in_month:
        return None, f"{calendar.month_name[month]} {year} only has {days_in_month} days."

    born = datetime(year, month, day)
    if born > now():
        return None, "A date of birth cannot be in the future."

    return born.strftime("%Y-%m-%d"), None


# ---------------------------------------------------------------- database
NO_AUTO_TRANSACTION = None
# the program does not start transactions automatically, transaction() below does it
# so that the reads and the writes of one action are in the same transaction

def connect(path=DB, timeout=5):    # timeout=5: if another connection is writing, wait up to 5 seconds before "database is locked"
    conn = sqlite3.connect(path, isolation_level=NO_AUTO_TRANSACTION, timeout=timeout)
    conn.execute("PRAGMA foreign_keys = ON")    # off by default, so set it on every connection
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def transaction(conn):
    """Saves all the changes in the block together. 
    If there is an error, none are saved."""

    # Join the transaction that is already open
    # The outer one decides whether to save or undo
    if conn.in_transaction:                     
        yield   # pause the function, run the block, then resume here
        return

    # Everything from here is one group, so nobody else can 
    # change the data between checks and updates
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:                     
        conn.execute("ROLLBACK")    # Something failed, undo everything, then pass the error on
        raise
    conn.execute("COMMIT")  # No error, save the whole group


def error_text(e):
    """A user-friendly message for a database error, instead of showing the admin the raw error."""
    if isinstance(e, sqlite3.OperationalError) and "locked" in str(e):
        return "The database is busy, try again."
    return str(e)


# get_user(conn, uid) returns None when the user is missing
# require_user(conn, uid) raises BusinessRuleError with a message when the user is missing

def get_user(conn, uid):
    """The function does not decide what to do when the user is missing."""
    return conn.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
    # .fetchone() takes the next row that have not been read yet
    # .fetchall()[0] stops with an IndexError when the answer has no rows (a missing user)


def require_user(conn, uid):    # the function insists on something being true
    u = get_user(conn, uid)
    if u is None:
        raise BusinessRuleError("That patient has no profile record, so nothing was changed.")
    return u


def require_active(conn, uid, role):
    """The user must exist, have this role, and be active. 
    If all three are true, it returns the user's row. 
    If one is false, it raises an user-friendly error message for the admin."""
    u = require_user(conn, uid)
    if u["role"] != role:
        # u["role"] is the column role of the user's row
        # `role` is the desired role, the third input of require_active(conn, uid, role)
        raise BusinessRuleError(f"{u['name']} is not {'a patient' if role == 'patient' else 'an ' + ROLE[role]}.")
    if u["account_status"] != "active":
        raise BusinessRuleError(f"{u['name']} is disabled. Re enable the account first.")
    return u
# ---------------------------------------------------------------- data changes that affect live actions


def alive_rows(conn, user_id=None, patient_id=None, practitioner_id=None):   
    # All three inputs are optional 
    # If one is given, it filters the bookings to that user, patient or practitioner
    """This function returns the future bookings that are still alive: 
        the status is requested or confirmed, and the time is later than now, 
        with the names and emails of the patient and the MHWP """
    conditions = ["a.status IN ('requested', 'confirmed')", "a.scheduled_time > ?"]
    # a is the alias for the appointments table
    values = [ts(now())]

    if user_id is not None:
        # If the caller gave user_id, the function adds one condition ("the user is the patient or the MHWP")
        conditions.append("(a.patient_id = ? OR a.practitioner_id = ?)")
        values += [user_id, user_id]
    if patient_id is not None:
        conditions.append("a.patient_id = ?")
        values.append(patient_id)
    if practitioner_id is not None:
        conditions.append("a.practitioner_id = ?")
        values.append(practitioner_id)

    where = " AND ".join(conditions)
    # p = patient, m = MHWP
    query = f"""
        SELECT a.*, p.name AS pname, p.email AS pemail, m.name AS mname, m.email AS memail
        FROM appointments a
        JOIN users p ON p.user_id = a.patient_id
        JOIN users m ON m.user_id = a.practitioner_id
        WHERE {where}
        ORDER BY a.scheduled_time
    """
    return conn.execute(query, values).fetchall()
    # your Python code  ->  sqlite3 library  ->  SQLite (the database engine)  ->  the file therapylink_demo.db
    #   (text of SQL)        (sends the text)     (reads and runs the SQL)          (the data)
    # .fetchall() collects the result as a Python list of rows


def write_email(conn, to_user_id, address, subject, body):
    conn.execute("INSERT INTO emails(to_user_id,to_address,subject,body,sent_at) VALUES (?,?,?,?,?)",
                 (to_user_id, address, subject, body, ts(now())))


def cancel_and_email(conn, rows, reason):
    """Cancel each booking in rows and email both people about it."""
    with transaction(conn):
        for booking in rows:
            conn.execute("UPDATE appointments SET status='cancelled' WHERE appointment_id=?",
                         (booking["appointment_id"],))
            # For each booking, the database changes the status of that appointment to cancelled

            when = show(booking["scheduled_time"])     #Changes the stored time into a friendly form
            subject = f"Appointment cancelled: {when}"
            body = (f"The appointment on {when} between {booking['pname']} and {booking['mname']} "
                    f"was cancelled because {reason}.")

            write_email(conn, booking["patient_id"], booking["pemail"], subject, body)
            write_email(conn, booking["practitioner_id"], booking["memail"], subject, body)
            # Saves two emails with the same subject and body, to the patient and the MHWP, 
            # in the emails table of the database

    return len(rows)


def guard_admin(u):
    # The rule is written one time and has one message
    if u["role"] == "admin":
        raise BusinessRuleError("The admin account is protected. It cannot be edited, disabled or deleted.")


def allocate(conn, patient_id, mhwp_id):
    with transaction(conn):
        # First check that both users exist, have the right role, and are active. If not, raise an error.
        require_active(conn, patient_id, "patient")
        require_active(conn, mhwp_id, "practitioner")
        result = conn.execute("UPDATE patient_profiles SET assigned_practitioner_id=? WHERE patient_id=?",
                           (mhwp_id, patient_id))
        # When sends a command to the database with conn.execute(...), 
        # the database sends something back. Python keep the answer in `result`.
        if result.rowcount == 0:
            raise BusinessRuleError("That patient has no profile record, so nothing was changed.")


def current_mhwp_id(conn, patient_id):
    """The id of the patient's MHWP, or None."""
    # The function separates two cases that look alike:
    # a) The patient has no MHWP, returns None (this is a normal answer)
    # b) The patient has no profile record, raises an BusinessRuleError
    row = conn.execute("SELECT assigned_practitioner_id FROM patient_profiles WHERE patient_id=?",
                       (patient_id,)).fetchone()
    if row is None:
        raise BusinessRuleError("That patient has no profile record, so nothing was changed.")
    return row["assigned_practitioner_id"]
# Examples:
# current_mhwp_id(conn, 5)   # Sam has Dr Ray (user 7)       -> 7
# current_mhwp_id(conn, 6)   # Ana has a profile, no MHWP    -> None
# current_mhwp_id(conn, 99)  # no profile for patient 99     -> BusinessRuleError


def reallocate(conn, patient_id, new_mhwp_id):
    with transaction(conn):
        # 1. Make sure both people are still valid.
        require_active(conn, patient_id, "patient")
        require_active(conn, new_mhwp_id, "practitioner")

        # 2. Find the patient's current MHWP.
        old_mhwp_id = current_mhwp_id(conn, patient_id)

        # 3. Cancel the future bookings with that MHWP and email both sides.
        bookings = []   # Sets the list to empty first. Nothing to cancel.
        if old_mhwp_id is not None:
            bookings = alive_rows(conn, patient_id=patient_id, practitioner_id=old_mhwp_id)
        cancelled_count = cancel_and_email(conn, bookings, "the patient was reallocated to another MHWP")

        # 4. Move the patient to the new MHWP.
        conn.execute("UPDATE patient_profiles SET assigned_practitioner_id=? WHERE patient_id=?",
                     (new_mhwp_id, patient_id))
    return cancelled_count


def update_field(conn, uid, col, value):
    # col is written right into the SQL text
    # So the function first checks that col is one of four known names
    if col not in {"name", "email", "gender", "date_of_birth"}:
        raise ValueError(f"Cannot edit column: {col}")

    with transaction(conn):
        # Check that the user exists and is not an admin
        user = require_user(conn, uid)
        guard_admin(user)
        if user["account_status"] == "disabled":
            raise BusinessRuleError("A disabled user cannot be edited. Re enable first.")

        conn.execute(f"UPDATE users SET {col}=? WHERE user_id=?", (value, uid))


def delete_user(conn, uid):
    with transaction(conn):
        user = require_user(conn, uid)
        guard_admin(user)
        rows = alive_rows(conn, user_id=uid)    # Finds all future bookings that are still alive
        n = cancel_and_email(conn, rows, f"the account of {user['name']} was deleted")
        conn.execute("DELETE FROM users WHERE user_id=?", (uid,))
    return n


def disable_user(conn, uid):
    """Disable an account. Cancels the user's future bookings, 
    clears the MHWP links of that user, and marks the account as disabled with the time.
    Returns how many bookings were cancelled."""
    with transaction(conn):
        user = require_user(conn, uid)
        guard_admin(user)
        if user["account_status"] == "disabled":
            raise BusinessRuleError("This user is already disabled.")

        # 1. Cancel their future bookings and email both sides
        # `alive_rows` finds the future bookings where the user is the patient or the MHWP
        bookings = alive_rows(conn, user_id=uid)
        cancelled_count = cancel_and_email(conn, bookings, f"the account of {user['name']} was disabled")

        # 2. Clear the allocation
        if user["role"] == "patient":
            conn.execute("UPDATE patient_profiles SET assigned_practitioner_id=NULL WHERE patient_id=?", (uid,))
        else:
            conn.execute("UPDATE patient_profiles SET assigned_practitioner_id=NULL "
                         "WHERE assigned_practitioner_id=?", (uid,))

        # 3. Disable the account and record the time
        conn.execute("UPDATE users SET account_status='disabled', disabled_at=? WHERE user_id=?",
                     (ts(now()), uid))
    return cancelled_count


def reenable_user(conn, uid):
    """Re enable an account. Cancelled bookings and old allocations are not restored."""
    with transaction(conn):
        user = require_user(conn, uid)
        if user["account_status"] != "disabled":
            raise BusinessRuleError("This user is not disabled.")

        conn.execute("UPDATE users SET account_status='active', disabled_at=NULL WHERE user_id=?", (uid,))


# ---------------------------------------------------------------- seed data
def agreed_time(t):
    """Team sample data uses 2026-11-12T10:00:00. The agreed format is 2026-11-12 10:00."""
    return t.replace("T", " ")[:16]


TEAM_DAY = datetime(2026, 11, 20)   # sample_data.py is written as if today is this day


def seed(conn):
    
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        return                                    
    import sample_data as team                    # the team's sample data (sample_data.py)
    rng = random.Random(7)
    today = now()
    shift = timedelta(days=(today.date() - TEAM_DAY.date()).days)

    def team_time(t):
        return ts(datetime.strptime(agreed_time(t), "%Y-%m-%d %H:%M") + shift)

    with transaction(conn):
        # ---- part 1: the team's sample data
        uid = {}
        for username, password, name, email, role, created_at in team.SAMPLE_USERS:
            uid[username] = conn.execute(
                "INSERT INTO users(username,password,name,email,role,created_at) VALUES (?,?,?,?,?,?)",
                (username, password, name, email, role, team_time(created_at))).lastrowid
        for patient, contact, mhwp in team.SAMPLE_PATIENT_PROFILES:
            conn.execute("INSERT INTO patient_profiles(patient_id, emergency_contact_email, "
                         "assigned_practitioner_id) VALUES (?,?,?)", (uid[patient], contact, uid.get(mhwp)))
        cond = {}
        for name, description in team.SAMPLE_CONDITIONS:
            cond[name] = conn.execute("INSERT INTO conditions(name, description) VALUES (?,?)",
                                      (name, description)).lastrowid
        for patient, condition, mhwp in team.SAMPLE_PATIENT_CONDITIONS:
            conn.execute("INSERT INTO patient_conditions(patient_id, condition_id, practitioner_id) VALUES (?,?,?)",
                         (uid[patient], cond[condition], uid[mhwp]))
        # Emotions and resources moved to resources.py, which writes to its own database when imported.
        # The admin screens do not use them, so they are skipped when sample_data.py does not have them.
        conn.executemany("INSERT INTO emotions(name, description) VALUES (?,?)",
                         getattr(team, "SAMPLE_EMOTIONS", []))
        conn.executemany("INSERT INTO resources(name, url) VALUES (?,?)", getattr(team, "SAMPLE_RESOURCES", []))
        logged = set()                            # (patient id, day) pairs that have a team mood
        for patient, score, comment, created_at in team.SAMPLE_MOOD_ENTRIES:
            when = team_time(created_at)
            conn.execute("INSERT INTO mood_entries(patient_id,score,comment,created_at) VALUES (?,?,?,?)",
                         (uid[patient], score, comment, when))
            logged.add((uid[patient], when[:10]))
        for patient, content in team.SAMPLE_JOURNAL_ENTRIES:
            conn.execute("INSERT INTO journal_entries(patient_id, content, created_at) VALUES (?,?,?)",
                         (uid[patient], content, team_time("2026-11-10T10:00:00")))
        for patient, mhwp, content in team.SAMPLE_PATIENT_NOTES:
            conn.execute("INSERT INTO patient_notes(patient_id, practitioner_id, content, created_at) VALUES (?,?,?,?)",
                         (uid[patient], uid[mhwp], content, team_time("2026-11-10T10:30:00")))
        # upcoming_sample_appointments() already uses today. OR IGNORE skips a slot that is already booked.
        upcoming = team.upcoming_sample_appointments(today) if hasattr(team, "upcoming_sample_appointments") else []
        for patient, mhwp, when, status, created_at in team.SAMPLE_APPOINTMENTS:
            conn.execute("INSERT OR IGNORE INTO appointments(patient_id,practitioner_id,scheduled_time,status,"
                         "created_at) VALUES (?,?,?,?,?)",
                         (uid[patient], uid[mhwp], team_time(when), status, team_time(created_at)))
        for patient, mhwp, when, status, created_at in upcoming:
            conn.execute("INSERT OR IGNORE INTO appointments(patient_id,practitioner_id,scheduled_time,status,"
                         "created_at) VALUES (?,?,?,?,?)",
                         (uid[patient], uid[mhwp], agreed_time(when), status, agreed_time(created_at)))

        # ---- part 2: admin data added to the team's own users
        patients = [r[0] for r in conn.execute("SELECT user_id FROM users WHERE role='patient' ORDER BY user_id")]
        genders = ["female", "male", "female", "non_binary", "male", "female", "prefer_not_to_say", "male"]
        ages = [20, 23, 27, 30, 33, 38, 42, 46, 52, 58, 64]   # every age band gets patients
        for i, p in enumerate(patients):
            born = today.year - ages[i % len(ages)]
            conn.execute("UPDATE users SET gender=?, date_of_birth=? WHERE user_id=?",
                         (genders[i % len(genders)], f"{born}-{(i * 5) % 12 + 1:02d}-{(i * 7) % 27 + 1:02d}", p))

        def disable(username, unallocate):
            conn.execute("UPDATE users SET account_status='disabled', disabled_at=? WHERE user_id=?",
                         (ts((today - timedelta(days=5)).replace(hour=9, minute=0)), uid[username]))
            conn.execute(unallocate, (uid[username],))

        for username in ("patient68", "patient69"):          # unallocated patients
            conn.execute("UPDATE patient_profiles SET assigned_practitioner_id=NULL WHERE patient_id=?",
                         (uid[username],))
        disable("patient70", "UPDATE patient_profiles SET assigned_practitioner_id=NULL WHERE patient_id=?")
        # A disabled MHWP: as in disable_user, their live bookings are cancelled and their patients unallocated
        conn.execute("UPDATE appointments SET status='cancelled' WHERE practitioner_id=? AND status!='cancelled'",
                     (uid["mhwp30"],))
        disable("mhwp30", "UPDATE patient_profiles SET assigned_practitioner_id=NULL WHERE assigned_practitioner_id=?")

        # mood: one entry a day for 30 days, base 2 to 4 with noise of one point, so no accidental alerts.
        # A day that already has a team mood keeps the team's entry.
        series = {uid["patient4"]: [2, 2, 3, 3, 5, 5, 5],    # Jordan Kim: a rise of 3 inside 7 days
                  uid["patient9"]: [3, 3, 4, 4, 6, 5, 4]}    # Drew Foster: a score of 6
        for p in patients:
            if p == uid["patient70"]:                        # disabled: no new moods
                continue
            base = rng.randint(2, 4)
            for back in range(29, -1, -1):
                day = (today - timedelta(days=back)).replace(hour=8, minute=30)
                if (p, ts(day)[:10]) in logged:
                    continue
                if back == 0 and p not in series and rng.random() < 0.25:
                    continue                      # some patients have not logged today yet
                score = base + rng.choice([-1, 0, 1])
                if p in series and back <= 6:
                    score = series[p][6 - back]
                conn.execute("INSERT INTO mood_entries(patient_id,score,comment,created_at) VALUES (?,?,?,?)",
                             (p, score, None, ts(day)))
        set_data_day(conn, today)

# ---------------------------------------------------------------- moving the demo data to today
# Every date and time column, except date_of_birth: a birthday does not move.
DATE_COLUMNS = [("users", "created_at"), ("users", "disabled_at"), ("mood_entries", "created_at"),
                ("journal_entries", "created_at"), ("appointments", "created_at"),
                ("appointments", "scheduled_time"), ("patient_notes", "created_at"), ("emails", "sent_at")]


def set_data_day(conn, day):
    """Save the day that the data is up to date for. It goes in PRAGMA user_version as YYYYMMDD,
    a number SQLite keeps in the file header, so the schema does not change."""
    conn.execute(f"PRAGMA user_version = {int(day.strftime('%Y%m%d'))}")


def data_day(conn):
    """The day that the data is up to date for, or None if the database has no data."""
    n = conn.execute("PRAGMA user_version").fetchone()[0]
    if n:
        return datetime.strptime(str(n), "%Y%m%d")
    # A database seeded before this was added: the seed makes moods up to the day it ran
    last = conn.execute("SELECT MAX(date(created_at)) FROM mood_entries").fetchone()[0]
    return datetime.strptime(last, "%Y-%m-%d") if last else None


def move_dates(conn):
    """Move every date forward by the days since the data was last up to date, so the demo
    always has moods for the last 30 days and bookings around today. Changes made in the demo
    move with the rest. Returns the number of days moved."""
    day = data_day(conn)
    if day is None:
        return 0
    days = (now().date() - day.date()).days
    if days == 0:
        return 0
    with transaction(conn):
        for table, col in DATE_COLUMNS:
            # Change only the date part (first 10 characters) and keep the time as it is.
            # Step 1 marks every value with "x", step 2 writes the new date. Without step 1, a booking
            # moved onto the old slot of another booking breaks idx_no_double_booking for a moment.
            conn.execute(f"UPDATE {table} SET {col} = 'x' || {col} WHERE {col} IS NOT NULL")
            conn.execute(f"UPDATE {table} SET {col} = date(substr({col}, 2, 10), ?) || substr({col}, 12) "
                         f"WHERE {col} IS NOT NULL", (f"{days:+d} days",))
        set_data_day(conn, now())
    return days


# ---------------------------------------------------------------- screens: login and menu
def login(conn):
    heading("THERAPYLINK LOGIN")
    while True:
        username = ask("Username: ")
        password = ask("Password: ")
        row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if row and row["password"] == password:
            break
        print("  Wrong username or password. Try again.\n")
    if row["role"] != "admin":
        print("  (The patient and MHWP menus are separate screens.)")
        return None
    return row


def admin_menu(conn, admin):
    while True:
        heading("ADMIN MENU")
        print(f"  Logged in as {admin['name']} ({admin['username']})")
        print("   1  Manage allocations\n   2  Manage users\n   3  View reports\n   4  Log out")
        c = ask_number("Choose 1 to 4: ", 1, 4)
        if c == 1:
            screen_allocations(conn)
        elif c == 2:
            screen_users(conn)
        elif c == 3:
            reports.screen_reports(conn)
        else:
            heading("LOG OUT")
            print("  You have been logged out.")
            return


# ---------------------------------------------------------------- allocations (A2, A2b)
def bookings_block(rows):
    if not rows:
        print("Future bookings to cancel: none")
        return
    print(f"Future bookings to cancel, with an email to both sides: {len(rows)}")
    for r in rows:
        print(f"   {show(r['scheduled_time'])}  {r['pname']} with {r['mname']} ({r['status']})")


def pick_mhwp(conn, exclude_id=None):
    rows = conn.execute("""SELECT u.user_id, u.name,
             (SELECT COUNT(*) FROM patient_profiles pp WHERE pp.assigned_practitioner_id = u.user_id) AS n
             FROM users u WHERE u.role='practitioner' AND u.account_status='active' AND u.user_id != ?
             ORDER BY u.user_id""", (exclude_id or -1,)).fetchall()
    print("Active MHWPs (a disabled MHWP is not offered)")
    print(f"{'No':>3}  {'MHWP':<20}{'Patients':>8}")
    for i, r in enumerate(rows, 1):
        print(f"{i:>3}  {r['name']:<20}{r['n']:>8}")
    n = ask_number("Choose an MHWP number, or 0 to cancel: ", 0, len(rows))
    return rows[n - 1] if n else None


def screen_allocations(conn):
    while True:
        rows = conn.execute("""SELECT u.user_id, u.name, u.account_status, m.name AS mname
                 FROM users u LEFT JOIN patient_profiles pp ON pp.patient_id = u.user_id
                 LEFT JOIN users m ON m.user_id = pp.assigned_practitioner_id
                 WHERE u.role='patient' ORDER BY u.user_id""").fetchall()
        heading("MANAGE ALLOCATIONS")
        print(f"{'No':>3}  {'Patient':<18}{'Status':<10}{'MHWP'}")
        for i, r in enumerate(rows, 1):
            print(f"{i:>3}  {r['name']:<18}{r['account_status']:<10}{r['mname'] or 'none'}")
        n = ask_number("Choose a patient number, or 0 to go back: ", 0, len(rows))
        if n == 0:
            return
        p = rows[n - 1]
        try:
            if p["account_status"] == "disabled":
                raise BusinessRuleError(f"{p['name']} is disabled. Re enable the account first.")
            if p["mname"] is None:
                a2_allocate(conn, p)
            else:
                a2b_reallocate(conn, p)
        except (BusinessRuleError, sqlite3.Error) as e:
            print(f"\n  Nothing was changed. {error_text(e)}")
    

def a2_allocate(conn, p):
    print(f"\nALLOCATE: {p['name']} has no MHWP")
    m = pick_mhwp(conn)
    if m is None:
        print("  Cancelled.")
        return
    print(f"\nAllocating {p['name']} to {m['name']}.")
    if not ask_confirm(f"Are you sure? (y/n): "):
        print("  Nothing was changed.")
        return
    allocate(conn, p["user_id"], m["user_id"])
    print(f"\n  Done. {p['name']} is now allocated to {m['name']}.")


def a2b_reallocate(conn, p):
    row = conn.execute("SELECT assigned_practitioner_id AS a FROM patient_profiles WHERE patient_id=?",
                       (p["user_id"],)).fetchone()
    if row is None:
        raise BusinessRuleError("That patient has no profile record, so nothing was changed.")
    cur = row["a"]
    print(f"\nREALLOCATE: {p['name']} is with {p['mname']}")
    m = pick_mhwp(conn, exclude_id=cur)
    if m is None:
        print("  Cancelled.")
        return
    rows = alive_rows(conn, patient_id=p["user_id"], practitioner_id=cur)
    print(f"\nMoving {p['name']} from {p['mname']} to {m['name']}.")
    bookings_block(rows)                          # prints "none" when there are no bookings
    if not ask_confirm("Are you sure? (y/n): "):
        print("  Nothing was changed.")
        return
    n = reallocate(conn, p["user_id"], m["user_id"])
    msg = f"  Done. {p['name']} is now allocated to {m['name']}."
    if n:
        msg += f"\n  {n} booking{'s' if n != 1 else ''} cancelled, {2 * n} emails written."
    print("\n" + msg)


# ---------------------------------------------------------------- users (A1, A3, A4, A5, A6)
def screen_users(conn):
    """First choose MHWPs or patients, then work in that list."""
    while True:
        heading("MANAGE USERS")
        counts = dict(conn.execute("SELECT role, COUNT(*) FROM users GROUP BY role").fetchall())
        print(f"   1  MHWPs ({counts.get('practitioner', 0)})")
        print(f"   2  Patients ({counts.get('patient', 0)})")
        print("   0  Back")
        print("  The admin account is protected and is not listed.")      # A1
        c = ask_number("Choose 1, 2 or 0: ", 0, 2)
        if c == 0:
            return
        user_list(conn, "practitioner" if c == 1 else "patient")


def user_list(conn, role):
    """List the MHWPs or the patients, and act on the one chosen."""
    while True:
        if role == "practitioner":
            heading("MANAGE USERS: MHWPs")
            rows = conn.execute("""SELECT u.*,
                     (SELECT COUNT(*) FROM patient_profiles pp
                      WHERE pp.assigned_practitioner_id = u.user_id) AS extra
                     FROM users u WHERE u.role = 'practitioner' ORDER BY u.user_id""").fetchall()
            extra_label = "Patients"
        else:
            heading("MANAGE USERS: PATIENTS")
            rows = conn.execute("""SELECT u.*, COALESCE(m.name, 'none') AS extra
                     FROM users u
                     LEFT JOIN patient_profiles pp ON pp.patient_id = u.user_id
                     LEFT JOIN users m ON m.user_id = pp.assigned_practitioner_id
                     WHERE u.role = 'patient' ORDER BY u.user_id""").fetchall()
            extra_label = "MHWP"
        if not rows:
            print("  There is nobody in this list.")
            return
        print(f"{'No':>3}  {'Name':<18}{'Status':<10}{extra_label}")
        for i, r in enumerate(rows, 1):
            print(f"{i:>3}  {r['name']:<18}{r['account_status']:<10}{r['extra']}")
        n = ask_number("Choose a user number, or 0 to go back: ", 0, len(rows))
        if n == 0:
            return
        u = rows[n - 1]
        try:
            guard_admin(u)                         # A1: never true here, kept as a safety net
            user_actions(conn, u["user_id"])
        except (BusinessRuleError, sqlite3.Error) as e:
            print(f"\n  Nothing was changed. {error_text(e)}")


def user_actions(conn, uid):
    u = require_user(conn, uid)
    heading(f"{u['name']} ({ROLE[u['role']]}, {u['account_status']})")
    if u["account_status"] == "active":
        print("   1  Edit details\n   2  Delete user\n   3  Disable user\n   0  Back")
        c = ask_number("Choose an action: ", 0, 3)
        {0: lambda: None, 1: lambda: a3_edit(conn, uid), 2: lambda: a4_delete(conn, uid),
         3: lambda: a5_disable(conn, uid)}[c]()
    else:
        if u["disabled_at"]:
            print(f"  This account has been disabled since {show(u['disabled_at'])} and is frozen.")
        else:
            print("  This account has been disabled and frozen.")
        print("   1  Re enable user\n   2  Delete user\n   0  Back")
        c = ask_number("Choose an action: ", 0, 2)
        {0: lambda: None, 1: lambda: a6_reenable(conn, uid), 2: lambda: a4_delete(conn, uid)}[c]()


def a3_edit(conn, uid):
    u = require_user(conn, uid)
    fields = [("name", "Name"), ("email", "Email")]
    if u["role"] == "patient":
        fields += [("gender", "Gender"), ("date_of_birth", "Date of birth")]
    heading(f"EDIT USER: {u['name']} ({ROLE[u['role']]})")
    for i, (col, label) in enumerate(fields, 1):
        v = u[col]
        v = show_date(v) if col == "date_of_birth" else GENDER_LABEL.get(v, v) if col == "gender" else v
        print(f"{i:>3}  {label:<15}{v or 'not given'}")
    print("  0  Cancel")
    n = ask_number("Choose a field number: ", 0, len(fields))
    if n == 0:
        print("  Nothing was changed.")
        return
    col, label = fields[n - 1]
    old = u[col]
    if col == "gender":
        for i, (_, text) in enumerate(GENDERS, 1):
            print(f"{i:>3}  {text}")
        new = GENDERS[ask_number("Choose a gender number: ", 1, len(GENDERS)) - 1][0]
    elif col == "date_of_birth":
        new = ask_valid("New date of birth (DD/MM/YYYY): ", parse_dob)
    elif col == "email":
        new = ask_valid("New email: ", parse_email)
    else:
        new = ask_valid("New name: ", parse_name)
    update_field(conn, uid, col, new)
    fmt = (lambda v: show_date(v)) if col == "date_of_birth" else (lambda v: GENDER_LABEL.get(v, v))
    print(f"\n  Done. {label} for {u['name']} changed from {fmt(old)} to {fmt(new)}.")


def a4_delete(conn, uid):
    u = require_user(conn, uid)
    heading(f"DELETE USER: {u['name']} ({ROLE[u['role']]}, {u['account_status']})")
    q = lambda sql: conn.execute(sql, (uid,)).fetchone()[0]
    if u["role"] == "patient":
        print("This permanently removes the account and all of its data:")
        print(f"   mood entries {q('SELECT COUNT(*) FROM mood_entries WHERE patient_id=?')},"
              f" journal entries {q('SELECT COUNT(*) FROM journal_entries WHERE patient_id=?')},"
              f" notes {q('SELECT COUNT(*) FROM patient_notes WHERE patient_id=?')},"
              f" appointments {q('SELECT COUNT(*) FROM appointments WHERE patient_id=?')}")
    else:
        pats = [r["name"] for r in conn.execute(
            "SELECT u.name FROM patient_profiles pp JOIN users u ON u.user_id=pp.patient_id "
            "WHERE pp.assigned_practitioner_id=? ORDER BY u.user_id", (uid,))]
        print("This permanently removes the account.")
        print(f"   appointments with this MHWP, all dates, are deleted: "
              f"{q('SELECT COUNT(*) FROM appointments WHERE practitioner_id=?')}")
        print(f"   notes written by this MHWP stay, with the author left empty: "
              f"{q('SELECT COUNT(*) FROM patient_notes WHERE practitioner_id=?')}")
        print(f"   patients left without an MHWP ({len(pats)}): {', '.join(pats) or 'none'}")
    bookings_block(alive_rows(conn, user_id=uid))
    print("This cannot be undone.")
    if not ask_confirm("Continue? (y/n): "):
        print("  Nothing was changed.")
        return
    n = delete_user(conn, uid)
    print(f"\n  Done. {u['name']} was deleted."
          + (f"\n  {n} booking{'s' if n != 1 else ''} cancelled, {2 * n} emails written." if n else ""))


def a5_disable(conn, uid):
    u = require_user(conn, uid)
    heading(f"DISABLE USER: {u['name']} ({ROLE[u['role']]}, active)")
    print("The account is frozen. Only log in and log out stay possible.")
    if u["role"] == "patient":
        cur = conn.execute("SELECT m.name FROM patient_profiles pp JOIN users m ON m.user_id=pp.assigned_practitioner_id "
                           "WHERE pp.patient_id=?", (uid,)).fetchone()
        print(f"   allocation cleared: {cur[0] if cur else 'none'}")
    else:
        pats = [r["name"] for r in conn.execute(
            "SELECT u.name FROM patient_profiles pp JOIN users u ON u.user_id=pp.patient_id "
            "WHERE pp.assigned_practitioner_id=? ORDER BY u.user_id", (uid,))]
        print(f"   patients who lose their MHWP ({len(pats)}): {', '.join(pats) or 'none'}")
    bookings_block(alive_rows(conn, user_id=uid))
    print("Cancelled bookings are not restored if the account is re enabled.")
    if not ask_confirm("Continue? (y/n): "):
        print("  Nothing was changed.")
        return
    n = disable_user(conn, uid)
    print(f"\n  Done. {u['name']} is disabled."
          + (f"\n  {n} booking{'s' if n != 1 else ''} cancelled, {2 * n} emails written." if n else ""))


def a6_reenable(conn, uid):
    u = require_user(conn, uid)
    reenable_user(conn, uid)
    print(f"\n  Done. {u['name']} is active again.")
    if u["role"] == "patient":
        print("  Allocation: none. Allocate an MHWP under Manage allocations.")
    else:
        print("  Patients allocated: none. Allocate patients under Manage allocations.")
    print("  Cancelled bookings are not restored.")


# ---------------------------------------------------------------- run
def main():
    conn = connect(DB)
    try:
        conn.executescript(Path(SCHEMA).read_text(encoding="utf-8-sig"))   # utf-8-sig also accepts a BOM
        seed(conn)
        moved = move_dates(conn)
        if moved:
            print(f"  The demo data moved {moved} days forward, to today.")
        while True:                              # after log out, back to the login screen
            admin = login(conn)
            if admin is not None:
                admin_menu(conn, admin)
    except (KeyboardInterrupt, EOFError):         # Ctrl+C, or the end of the input: quit without an error
        print("\n  Goodbye.")
    except sqlite3.OperationalError as e:         # for example a busy database outside an action screen
        print(f"\n  {error_text(e)}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
