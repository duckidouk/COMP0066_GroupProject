from datetime import datetime, timedelta

ROLE = {"admin": "Admin", "practitioner": "MHWP", "patient": "Patient"}
WIDTH = 63
SLOTS_PER_MHWP = 5 * 8  # 5 days a week, 8 slots a day


def now():
    return datetime.now()


def ts(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def week_bounds():
    today = now()
    monday = (today - timedelta(days=today.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return monday, monday + timedelta(days=7)


def week_label(week_start, next_week):
    week_end = next_week - timedelta(days=1)
    return f"{week_start:%a %d %b} – {week_end:%a %d %b %Y}"


def heading(text):
    print("\n" + "=" * WIDTH)
    print(" " + text)
    print("=" * WIDTH)


def bold(text):
    return f"\033[1m{text}\033[0m"


def section(title):
    print("\n\n" + bold(title))


def fmt(n):
    return "-" if n == 0 else str(n)


def ask(prompt):
    return input(prompt).strip()


def ask_choice(prompt, hi):
    while True:
        answer = ask(prompt)
        if answer.lower() == "b":
            return 0
        if answer.isdecimal() and 1 <= int(answer) <= hi:
            return int(answer)
        print(f"  Please type a number from 1 to {hi}, or press [B] to go back.")


def wait_for_back(prompt="Enter a key: "):
    while ask(prompt).lower() != "b":
        print("Please press [B] to go back.")


def line(label, value):
    # one "label   value" row; values start in the same column
    return f"  {label:<30}{value}"


# ----------------------------------------------------------------------
# Menu
# ----------------------------------------------------------------------
def screen_reports(conn):
    while True:
        heading("VIEW REPORTS")
        print("  1. Clinic overview         Accounts, allocation, bookings & alerts")
        print("  2. MHWP workload           Patients & weekly bookings per MHWP")
        print("\n  [B] Back to Admin menu\n")
        choice = ask_choice("Select a report [1-2], or Press [B]: ", 2)
        if choice == 0:
            return
        [None, clinic_overview, mhwp_workload][choice](conn)


# ----------------------------------------------------------------------
# Shared queries
# ----------------------------------------------------------------------
def count_users(conn, role, status):
    return conn.execute(
        "SELECT COUNT(*) FROM users WHERE role=? AND account_status=?",
        (role, status),
    ).fetchone()[0]  # [0] takes the first column


def workloads(conn):
    # One row per ACTIVE MHWP: name and the number of active patients assigned to them
    return conn.execute(
        """SELECT u.user_id AS mhwp_id, u.name,
             (SELECT COUNT(*) FROM patient_profiles pp
              JOIN users pu ON pu.user_id = pp.patient_id
              WHERE pp.assigned_practitioner_id = u.user_id
                AND pu.account_status='active') AS patients
           FROM users u
           WHERE u.role='practitioner' AND u.account_status='active'"""
    ).fetchall()


def count_unallocated_patients(conn):
    return conn.execute("""
        SELECT COUNT(*) FROM users u
        JOIN patient_profiles pp ON pp.patient_id = u.user_id
        WHERE u.account_status='active' AND pp.assigned_practitioner_id IS NULL""").fetchone()[0]


def count_week_appointments(conn, status, week_start, next_week):
    return conn.execute(
        """SELECT COUNT(*) FROM appointments a
           JOIN users m ON m.user_id = a.practitioner_id
           WHERE m.account_status='active' AND a.status=?
             AND a.scheduled_time >= ? AND a.scheduled_time < ?""",
        (status, ts(week_start), ts(next_week)),
    ).fetchone()[0]


def alert_count(conn):
    return conn.execute(
        """SELECT COUNT(DISTINCT m.patient_id)
           FROM mood_entries m
           JOIN users u ON u.user_id = m.patient_id
           WHERE u.role = 'patient' AND u.account_status = 'active'
             AND m.score = 6
             AND m.created_at > ? AND m.created_at <= ?""",
        (ts(now() - timedelta(days=7)), ts(now())),
    ).fetchone()[0]


# ----------------------------------------------------------------------
# [1] Clinic overview
# ----------------------------------------------------------------------
def print_role_counts(conn):
    header = f"{'Role':<11}{'Active':>6}{'Disabled':>11}"
    print("  " + header)
    print("  " + "-" * len(header))
    for role in ("admin", "practitioner", "patient"):
        active = count_users(conn, role, "active")
        disabled = count_users(conn, role, "disabled")
        print(f"  {ROLE[role]:<11}{fmt(active):>6}{fmt(disabled):>11}")


def clinic_overview(conn):
    week_start, next_week = week_bounds()
    confirmed = count_week_appointments(conn, "confirmed", week_start, next_week)
    requested = count_week_appointments(conn, "requested", week_start, next_week)
    mhwps = workloads(conn)
    capacity = len(mhwps) * SLOTS_PER_MHWP

    heading(f"CLINIC OVERVIEW  |  Week: {week_label(week_start, next_week)}")

    print("\n" + bold("USER ACCOUNTS"))
    print_role_counts(conn)

    section("PATIENT ALLOCATION")
    print(line("Patients without an MHWP:", count_unallocated_patients(conn)))
    if not mhwps:
        print(line("Patients per MHWP:", "no active MHWPs"))
    else:
        counts = [m["patients"] for m in mhwps]
        avg = sum(counts) / len(counts)
        print(line("Patients per MHWP:", f"{min(counts)} to {max(counts)} (avg {avg:.1f})"))

    section("THIS WEEK'S BOOKINGS")
    print(line("Confirmed:", confirmed))
    print(line("Requested:", requested))
    if capacity == 0:
        print(line("Slots filled:", "no active MHWPs, so no slots"))
    else:
        print(line("Slots filled:", f"{confirmed / capacity:.1%} ({confirmed:,} of {capacity:,})"))

    section("RISK ALERTS (LAST 7 DAYS)")
    print(line("Patients logging score 6:", alert_count(conn)))
    print("  Note: Alert names are sent to MHWPs only.")

    print()
    wait_for_back(" Press [B] to go back to VIEW REPORTS: ")


# ----------------------------------------------------------------------
# [2] MHWP workload
# ----------------------------------------------------------------------
def mhwp_workload(conn):
    week_start, next_week = week_bounds()
    start, end = ts(week_start), ts(next_week)

    rows = conn.execute(
        """SELECT a.practitioner_id AS mhwp_id,
                  SUM(a.status='confirmed') AS confirmed,
                  SUM(a.status='requested') AS requested
           FROM appointments a
           WHERE a.scheduled_time >= ? AND a.scheduled_time < ?
           GROUP BY a.practitioner_id""",
        (start, end),
    ).fetchall()
    bookings = {r["mhwp_id"]: (r["confirmed"] or 0, r["requested"] or 0) for r in rows}

    table = []
    for m in workloads(conn):
        confirmed, requested = bookings.get(m["mhwp_id"], (0, 0))
        table.append((m["name"], m["patients"], confirmed, requested))
    # most weekly bookings first, then biggest workload, then name
    table.sort(key=lambda r: (-(r[2] + r[3]), -r[1], r[0]))

    heading(f"MHWP WORKLOAD  |  Week: {week_label(week_start, next_week)}")
    print("  Scope:   Active MHWPs (sorted by weekly bookings, then workload)")
    print(f"  Totals:  {sum(r[1] for r in table)} assigned patients, "
          f"{sum(r[2] for r in table)} confirmed, {sum(r[3] for r in table)} requested\n")

    if not table:
        print("  No active MHWPs found.")
    else:
        header = f"{'MHWP':<21}{'Patients':>8}{'Confirmed':>11}{'Requested':>11}"
        print("  " + header)
        print("  " + "-" * len(header))
        for name, patients, confirmed, requested in table:
            print(f"  {name:<21}{fmt(patients):>8}{fmt(confirmed):>11}{fmt(requested):>11}")

    print()
    wait_for_back(" Press [B] to go back to VIEW REPORTS: ")