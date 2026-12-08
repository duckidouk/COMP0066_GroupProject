from datetime import datetime, timedelta

from admin_db import (
    count_alerts_created,
    count_patients_with_mood_score,
    count_users,
    count_week_appointments,
    get_active_mhwps,
    get_active_patient_mood_entries,
    get_resolved_alert_stats,
    get_unallocated_patients,
    get_weekly_bookings_by_mhwp,
    timestamp,
)
from admin_menu import GENDERS, choose_number
from utils import clear_screen

ROLE = {"admin": "Admin", "practitioner": "MHWP", "patient": "Patient"}
GENDER_LABEL = dict(GENDERS)
GENDER_ORDER = [label for key, label in GENDERS]
BAND_ORDER = ["18-24", "25-34", "35-49", "50+"]
MIN_GROUP = 3  
TREND_STEP = 0.3  
WIDTH = 63
SLOTS_PER_MHWP = 5 * 8  


def now():
    return datetime.now()


def week_bounds():
    today = now()
    monday = (today - timedelta(days=today.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return monday, monday + timedelta(days=7)


def week_label(week_start, next_week):
    week_end = next_week - timedelta(days=1)
    return f"{week_start:%a %d %b} to {week_end:%a %d %b %Y}"


def heading(text):
    clear_screen()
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


def wait_for_back(prompt="Enter a key: "):
    while ask(prompt).lower() != "b":
        print("Please press [B] to go back.")


def line(label, value):
    return f"  {label:<36}{value}"


# ----------------------------------------------------------------------
# Menu
# ----------------------------------------------------------------------
def screen_reports(connection):
    while True:
        heading("VIEW REPORTS")
        print("  1. Clinic overview         Accounts, allocation, bookings & alerts")
        print("  2. MHWP workload           Patients & weekly bookings per MHWP")
        print("  3. Mood by gender & age    14-day comparison by group")
        print("\n  [B] Back to Admin menu\n")

        choice = choose_number(
            "Select a report [1-3], or Press [B]: ", 3, show_back_line=False
        )

        if choice == 0:
            clear_screen()
            return

        elif choice == 1:
            clinic_overview(connection)

        elif choice == 2:
            mhwp_workload(connection)

        elif choice == 3:
            mood_groups(connection)


# ----------------------------------------------------------------------
# Report calculations
# ----------------------------------------------------------------------
def mood_drop_count(connection, drop=2):
    current = now()
    rows = get_active_patient_mood_entries(connection, current - timedelta(days=7), current)

    dropped = set()
    for i in range(1, len(rows)):
        same_patient = rows[i]["patient_id"] == rows[i - 1]["patient_id"]
        if same_patient and rows[i]["score"] - rows[i - 1]["score"] >= drop:
            dropped.add(rows[i]["patient_id"])
    return len(dropped)


# ----------------------------------------------------------------------
# [1] Clinic overview
# ----------------------------------------------------------------------
def print_role_counts(connection):
    header = f"{'Role':<11}{'Active':>6}{'Disabled':>11}"
    print("  " + header)
    print("  " + "-" * len(header))
    for role in ("admin", "practitioner", "patient"):
        active = count_users(connection, role, "active")
        disabled = count_users(connection, role, "disabled")
        print(f"  {ROLE[role]:<11}{fmt(active):>6}{fmt(disabled):>11}")


def clinic_overview(connection):
    week_start, next_week = week_bounds()
    confirmed = count_week_appointments(connection, "confirmed", week_start, next_week)
    requested = count_week_appointments(connection, "requested", week_start, next_week)
    mhwps = get_active_mhwps(connection)
    capacity = len(mhwps) * SLOTS_PER_MHWP

    heading(f"CLINIC OVERVIEW  |  Week: {week_label(week_start, next_week)}")

    print("\n" + bold("USER ACCOUNTS"))
    print_role_counts(connection)

    section("PATIENT ALLOCATION")
    print(line("Patients without an MHWP:", len(get_unallocated_patients(connection))))
    if not mhwps:
        print(line("Patients per MHWP:", "no active MHWPs"))
    else:
        counts = [m["patient_count"] for m in mhwps]
        avg = sum(counts) / len(counts)
        print(line("Patients per MHWP:", f"{min(counts)} to {max(counts)} (avg {avg:.1f})"))

    section("THIS WEEK'S BOOKINGS")
    print(line("Confirmed:", confirmed))
    print(line("Requested:", requested))
    if capacity == 0:
        print(line("Slots filled:", "no active MHWPs, so no slots"))
    else:
        print(line("Slots filled:", f"{confirmed / capacity:.1%} ({confirmed:,} of {capacity:,})"))

    section("MOOD SCORES (LAST 7 DAYS)")
    current = now()
    week_ago = current - timedelta(days=7)
    print(line("Patients logging score 6:",
               count_patients_with_mood_score(connection, 6, week_ago, current)))
    print(line("Patients with a mood drop of 2+:", mood_drop_count(connection)))

    section("RISK ALERTS")
    resolved = get_resolved_alert_stats(connection, week_ago, current)
    average = "no resolved alerts"
    if resolved["average_hours"] is not None:
        average = f"{resolved['average_hours']:.1f} hours"

    print(line("Created in the last 7 days:",
               count_alerts_created(connection, week_ago, current)))
    print(line("Resolved in the last 7 days:", resolved["total"]))
    print(line("Average resolve time:", average))

    print()
    wait_for_back(" Press [B] to go back to VIEW REPORTS: ")


# ----------------------------------------------------------------------
# [2] MHWP workload
# ----------------------------------------------------------------------
def workload_sort_key(row):
    total_bookings = row["confirmed"] + row["requested"]
    return (-total_bookings, -row["patients"], row["name"])


def mhwp_workload(connection):
    week_start, next_week = week_bounds()

    rows = get_weekly_bookings_by_mhwp(connection, week_start, next_week)
    bookings = {r["mhwp_id"]: (r["confirmed"] or 0, r["requested"] or 0) for r in rows}

    table = []
    for mhwp in get_active_mhwps(connection):
        confirmed, requested = bookings.get(mhwp["user_id"], (0, 0))
        table.append({
            "name": mhwp["name"],
            "patients": mhwp["patient_count"],
            "confirmed": confirmed,
            "requested": requested,
        })

    table.sort(key=workload_sort_key)

    heading(f"MHWP WORKLOAD  |  Week: {week_label(week_start, next_week)}")
    print("  Scope:   Active MHWPs (sorted by weekly bookings, then workload)")
    print(f"  Totals:  {sum(r['patients'] for r in table)} assigned patients, "
          f"{sum(r['confirmed'] for r in table)} confirmed, "
          f"{sum(r['requested'] for r in table)} requested\n")

    if not table:
        print("  No active MHWPs found.")
    else:
        header = f"{'MHWP':<21}{'Patients':>8}{'Confirmed':>11}{'Requested':>11}"
        print("  " + header)
        print("  " + "-" * len(header))
        for r in table:
            print(f"  {r['name']:<21}{fmt(r['patients']):>8}"
                  f"{fmt(r['confirmed']):>11}{fmt(r['requested']):>11}")

    print()
    wait_for_back(" Press [B] to go back to VIEW REPORTS: ")


# ----------------------------------------------------------------------
# [3] Mood by gender & age band
# ----------------------------------------------------------------------
def age_at(dob):
    born = datetime.strptime(dob, "%Y-%m-%d")
    today = now()
    age = today.year - born.year
    if (today.month, today.day) < (born.month, born.day):
        age -= 1 
    return age


def age_band(dob):
    if not dob:
        return "Not given"
    age = age_at(dob)
    if age < 18:
        return "Under 18"
    if age <= 24:
        return "18-24"
    if age <= 34:
        return "25-34"
    if age <= 49:
        return "35-49"
    return "50+"


def mood_patients(connection):
    current = now()
    middle = timestamp(current - timedelta(days=14))
    rows = get_active_patient_mood_entries(connection, current - timedelta(days=28), current)

    patients = {}
    for row in rows:
        patient_id = row["patient_id"]

        if patient_id not in patients:
            patients[patient_id] = {
                "gender": GENDER_LABEL.get(row["gender"], "Not given"),
                "band": age_band(row["date_of_birth"]),
                "prev": [],
                "last": [],
            }

        if row["created_at"] > middle:
            patients[patient_id]["last"].append(row["score"])
        else:
            patients[patient_id]["prev"].append(row["score"])

    return patients, len(rows)


def period_average(members, period):
    averages = [sum(m[period]) / len(m[period]) for m in members if m[period]]
    if len(averages) < MIN_GROUP:
        return None
    return sum(averages) / len(averages)


def trend_word(prev, last):
    if prev is None or last is None:
        return "-"
    if last - prev >= TREND_STEP:
        return "Worse"
    if last - prev <= -TREND_STEP:
        return "Better"
    return "Stable"


def group_table(patients, col, order):
    groups = {}
    for patient in patients.values():
        key = patient[col]

        if key not in groups:
            groups[key] = []

        groups[key].append(patient)

    names = order + sorted(k for k in groups if k not in order)

    header = f"{'Group':<22}{'Patients':>8}{'Prev 14d':>10}{'Last 14d':>10}  Trend"
    print("  " + header)
    print("  " + "-" * len(header))
    for name in names:
        members = groups.get(name, [])
        if len(members) < MIN_GROUP:
            if members or name in order:
                print(f"  {name:<22}{'< ' + str(MIN_GROUP):>8}{'-':>10}{'-':>10}  -")
            continue
        prev = period_average(members, "prev")
        last = period_average(members, "last")
        prev_text = "-" if prev is None else f"{prev:.2f}"
        last_text = "-" if last is None else f"{last:.2f}"
        print(f"  {name:<22}{len(members):>8}{prev_text:>10}{last_text:>10}  {trend_word(prev, last)}")


def mood_groups(connection):
    patients, entries = mood_patients(connection)
    heading("MOOD BY GENDER & AGE  |  14-DAY COMPARISON")
    print("  Period:  Last 14 days vs previous 14 days")
    print("  Scale:   1 (best) to 6 (worst)")
    print(f"  Sample:  {entries} entries from {len(patients)} active patients")
    print(f"  Note:    Groups with fewer than {MIN_GROUP} patients are hidden to protect patient privacy")

    section("BY GENDER")
    group_table(patients, "gender", GENDER_ORDER)

    section("BY AGE BAND")
    group_table(patients, "band", BAND_ORDER)

    print()
    wait_for_back(" Press [B] to go back to VIEW REPORTS: ")
