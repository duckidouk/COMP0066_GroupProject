from datetime import datetime, timedelta
import pandas as pd

ROLE = {"admin": "admin", "practitioner": "MHWP", "patient": "patient"}
GENDER_LABEL = {
    "female": "female",
    "male": "male",
    "non_binary": "non binary",
    "prefer_not_to_say": "prefer not to say",
}
MIN_GROUP = 3
WIDTH = 63


def now():
    return datetime.now()


def ts(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def show_date(iso):
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y") if iso else "not given"


def week_bounds():
    today = now()
    monday = (today - timedelta(days=today.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return monday, monday + timedelta(days=7)


def heading(text):
    print("\n" + "=" * WIDTH)
    print(" " + text)
    print("=" * WIDTH)


def frame(conn, sql, params=()):
    cur = conn.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return pd.DataFrame([tuple(r) for r in cur.fetchall()], columns=cols)


def ask(prompt):
    return input(prompt).strip()


def ask_choice(prompt, hi):
    while True:
        answer = ask(prompt)
        if answer.lower() == "b":
            return 0
        if answer.isdecimal() and 1 <= int(answer) <= hi:
            return int(answer)
        print(f"  Please type a number from 1 to {hi}, or B to go back.")


TREND_STEP = 0.3  
# a week trend smaller than this in mood points shows "about the same"


def screen_reports(conn):
    while True:
        heading("VIEW REPORTS")
        print(
            "   1  Admin summary\n   2  Mood by gender and age band\n   3  Clinic overview\n"
            "   4  Overall mood trend\n   B  Back"
        )
        choice = ask_choice("Choose a report, or B to go back: ", 4)
        if choice == 0:
            return
        [None, summary, mood_groups, overview, overall_mood_trend][choice](conn)


def count_users(conn, role, status):
    return conn.execute("SELECT COUNT(*) FROM users WHERE role=? AND account_status=?",
                        (role, status)).fetchone()[0]   # [0] takes the first column


def print_role_counts(conn):
    print(f"  {'Role':<10}{'Active':>8}{'Disabled':>10}")
    for role in ("admin", "practitioner", "patient"):
        active = count_users(conn, role, "active")
        disabled = count_users(conn, role, "disabled")
        print(f"  {ROLE[role]:<10}{active:>8}{disabled:>10}")


def count_unallocated_patients(conn):
    return conn.execute("""
        SELECT COUNT(*) FROM users u
        JOIN patient_profiles pp ON pp.patient_id = u.user_id
        WHERE u.account_status='active' AND pp.assigned_practitioner_id IS NULL""").fetchone()[0]


# What print_mhwp_table prints:
#   MHWP         Status     Patients  Confirmed  Requested
#  Dr Smith     active            4          6          2
def print_mhwp_table(conn, week_start, next_week):
    start, end = ts(week_start), ts(next_week)
    mhwps = conn.execute("""
        SELECT u.name, u.account_status,
          (SELECT COUNT(*) FROM patient_profiles pp
           WHERE pp.assigned_practitioner_id = u.user_id) AS patients,
          (SELECT COUNT(*) FROM appointments a
           WHERE a.practitioner_id = u.user_id AND a.status='confirmed'
             AND a.scheduled_time >= :start AND a.scheduled_time < :end) AS confirmed,
          (SELECT COUNT(*) FROM appointments a
           WHERE a.practitioner_id = u.user_id AND a.status='requested'
             AND a.scheduled_time >= :start AND a.scheduled_time < :end) AS requested
        FROM users u
        WHERE u.role='practitioner'
        ORDER BY u.user_id""", {"start": start, "end": end}).fetchall()

    print(f"  {'MHWP':<20}{'Status':<10}{'Patients':>9}{'Confirmed':>11}{'Requested':>11}")
    for m in mhwps:
        print(f"  {m['name']:<20}{m['account_status']:<10}"
              f"{m['patients']:>9}{m['confirmed']:>11}{m['requested']:>11}")


def summary(conn):
    week_start, next_week = week_bounds()
    week_end = next_week - timedelta(days=1)

    heading("ADMIN SUMMARY")
    print(f"  Week: {week_start:%a %d %b} to {week_end:%a %d %b %Y}\n")
    print_role_counts(conn)
    print(f"\n  Active patients without an MHWP: {count_unallocated_patients(conn)}\n")
    print_mhwp_table(conn, week_start, next_week)


def age_at(dob):
    born = datetime.strptime(dob, "%Y-%m-%d")
    today = now()
    age = today.year - born.year
    if (today.month, today.day) < (born.month, born.day):
        age -= 1  # the birthday has not happened yet this year
    return age


def age_band(age):
    if age < 18:
        return "under 18"
    if age <= 24:
        return "18 to 24"
    if age <= 34:
        return "25 to 34"
    if age <= 49:
        return "35 to 49"
    return "50 and over"


def patient_30day_averages(conn):
    per = frame(
        conn,
        """SELECT m.patient_id AS pid, AVG(m.score) AS avg, COUNT(*) AS entries,
                  u.gender, u.date_of_birth AS dob
           FROM mood_entries m JOIN users u ON u.user_id = m.patient_id
           WHERE u.role='patient' AND u.account_status='active'
             AND m.created_at > ? AND m.created_at <= ?
           GROUP BY m.patient_id, u.gender, u.date_of_birth""",
        [ts(now() - timedelta(days=30)), ts(now())],
    ).set_index("pid")
    ages = []
    for dob in per["dob"]:
        ages.append(age_at(dob))
    per["age"] = ages

    bands = []
    for age in per["age"]:
        bands.append(age_band(age))
    per["band"] = bands

    genders = []
    for code in per["gender"]:
        genders.append(GENDER_LABEL.get(code, "not given"))
    per["gender"] = genders
    return per


def group_table(per, col):
    print(f"  {'Group':<20}{'Patients':>9}{'Average':>9}")
    for key, g in per.groupby(col):
        if len(g) < MIN_GROUP:
            print(f"  {key:<20}{'fewer than ' + str(MIN_GROUP):>18}")
        else:
            print(f"  {key:<20}{len(g):>9}{g['avg'].mean():>9.2f}")


def mood_groups(conn):
    per = patient_30day_averages(conn)
    heading("MOOD BY GENDER AND AGE BAND")
    print("  Last 30 days, active patients. Score 1 is best, 6 is worst.")
    print(f"  Groups with fewer than {MIN_GROUP} patients are hidden.\n")
    print("  By gender")
    group_table(per, "gender")
    print("\n  By age band")
    group_table(per, "band")
    print(f"\n  Based on {int(per['entries'].sum())} entries from {len(per)} patients.")
    week_group_menu(conn, per)  # 7-day chart by group


def alert_count(conn):
    df = frame(
        conn,
        """SELECT m.patient_id AS pid, m.score FROM mood_entries m
                        JOIN users u ON u.user_id=m.patient_id
                        WHERE u.account_status='active' AND m.created_at > ? AND m.created_at <= ?
                        ORDER BY m.patient_id, m.created_at""",
        [ts(now() - timedelta(days=7)), ts(now())],
    )
    n = 0
    for _, g in df.groupby("pid"):
        s = g["score"].tolist()
        rise = max(
            (s[j] - s[i] for i in range(len(s)) for j in range(i + 1, len(s))),
            default=0,
        )
        if 6 in s or rise >= 3:
            n += 1
    return n


def overview(conn):
    mon, nxt = week_bounds()
    per = patient_30day_averages(conn)
    active = frame(
        conn,
        """SELECT u.user_id AS uid, pp.assigned_practitioner_id AS mhwp FROM users u
                            JOIN patient_profiles pp ON pp.patient_id=u.user_id
                            WHERE u.account_status='active'""",
    )
    mh = frame(
        conn,
        "SELECT user_id FROM users WHERE role='practitioner' AND account_status='active'",
    )
    caseload = (
        active.dropna(subset=["mhwp"])
        .groupby("mhwp")
        .size()
        .reindex(mh["user_id"], fill_value=0)
    )
    today = conn.execute(
        """SELECT COUNT(DISTINCT patient_id) FROM mood_entries m JOIN users u ON u.user_id=m.patient_id
                            WHERE u.account_status='active' AND m.created_at >= ?""",
        (ts(now().replace(hour=0, minute=0, second=0)),),
    ).fetchone()[0]
   
    conf, req = conn.execute(
        """SELECT SUM(a.status='confirmed'), SUM(a.status='requested')
                                FROM appointments a JOIN users m ON m.user_id = a.practitioner_id
                                WHERE m.account_status='active'
                                  AND a.scheduled_time >= ? AND a.scheduled_time < ?""",
        (ts(mon), ts(nxt)),
    ).fetchone()
    capacity = len(mh) * 5 * 8 
    heading("CLINIC OVERVIEW")
    print(f"  Week: {mon:%a %d %b} to {nxt - timedelta(days=1):%a %d %b %Y}\n")
    print(f"  Active patients                       {len(active)}")
    print(f"  Active patients without an MHWP       {int(active['mhwp'].isna().sum())}")
    print(
        f"  Caseload per active MHWP              "
        f"lowest {int(caseload.min())}, average {caseload.mean():.1f}, highest {int(caseload.max())}"
    )
    print(f"  Logged a mood today                   {today} of {len(active)}")
    if len(per) >= MIN_GROUP:
        print(
            f"  Average mood, last 30 days            {per['avg'].mean():.2f} (1 best, 6 worst)"
        )
    print(f"  Patients with a mood alert, 7 days    {alert_count(conn)}")
    print(
        f"  Bookings this week                    {conf or 0} confirmed, {req or 0} requested"
    )
    print(
        f"  Slot use this week                    {(conf or 0) / capacity:.0%} of {capacity} slots"
    )
    print("  (Alert names go to the MHWP, not to the admin.)")


def overall_mood_trend(conn, days=30):
    start = (now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    daily = conn.execute(
        """SELECT date(created_at) AS day, AVG(score) AS mean, COUNT(*) AS entries
           FROM mood_entries WHERE date(created_at) >= ?
           GROUP BY day ORDER BY day""",
        (start,),
    ).fetchall()
    heading(f"MOOD TREND: LAST {days} DAYS")
    if not daily:
        print("  No mood entries in this period.")
        return
    print("  Average mood per day across all patients. 1 = best, 6 = worst,")
    print("  so a longer bar means a worse day.\n")
    print(f"  {'Day':<11}{'':<26}{'Average':>7}{'Entries':>9}")
    for d in daily:
        bar = "█" * round(d["mean"] * 4)
        print(f"  {show_date(d['day']):<11}{bar:<26}{d['mean']:>7.2f}{d['entries']:>9}")
    if len(daily) >= 14:
        means = [d["mean"] for d in daily]
        first = sum(means[:7]) / 7
        last = sum(means[-7:]) / 7
        diff = last - first
        if diff >= TREND_STEP:
            change = "worse"
        elif diff <= -TREND_STEP:
            change = "better"
        else:
            change = "about the same"
        print(f"\n  First week average {first:.2f}, last week average {last:.2f}: mood is {change}.")


# █  U+2588  FULL BLOCK                  8/8 of the cell
# ▉  U+2589  LEFT SEVEN EIGHTHS BLOCK    7/8
# ▊  U+258A  LEFT THREE QUARTERS BLOCK   6/8
# ▋  U+258B  LEFT FIVE EIGHTHS BLOCK     5/8
# ▌  U+258C  LEFT HALF BLOCK             4/8
# ▍  U+258D  LEFT THREE EIGHTHS BLOCK    3/8
# ▎  U+258E  LEFT ONE QUARTER BLOCK      2/8
# ▏  U+258F  LEFT ONE EIGHTH BLOCK       1/8
def text_bar(value, per_point=6):
    # Bar length in eighths of a character
    eighths = round(value * per_point * 8)
    # Split it into whole blocks and leftover eighths
    whole_blocks = eighths // 8
    leftover = eighths % 8
    # A thin block shows the leftover (0 shows nothing)
    partial = ("", "▏", "▎", "▍", "▌", "▋", "▊", "▉")[leftover]
    return "█" * whole_blocks + partial


def week_group_days(conn, per):
    today = now()

    days = []
    for days_ago in range(6, -1, -1):
        day = today - timedelta(days=days_ago)
        days.append(day.strftime("%Y-%m-%d"))

    # Every mood entry from those 7 days
    entries = conn.execute(
        """SELECT patient_id, date(created_at) AS day, score FROM mood_entries
           WHERE date(created_at) >= ? AND created_at <= ?""",
        (days[0], ts(today)),
    ).fetchall()

    groups = []
    for col in ("gender", "band"):  # split the patients in two ways
        for key, members in per.groupby(col):  
            ids = list(members.index)  # the patient ids in this group
            daily = {}
            for day in days:
                scores = []
                patients = set()  # a set keeps each patient only once
                for e in entries:
                    if e["day"] == day and e["patient_id"] in ids:
                        scores.append(e["score"])
                        patients.add(e["patient_id"])
                if len(patients) >= MIN_GROUP:
                    daily[day] = sum(scores) / len(scores)
                else:
                    daily[day] = None  # too few patients, so hide this day
            groups.append({"col": col, "key": key, "patients": len(ids), "daily": daily})
    return days, groups


def week_trend(daily):
    shown = [v for v in daily.values() if v is not None]
    if len(shown) < 6:
        return None
    first, last = sum(shown[:3]) / 3, sum(shown[-3:]) / 3
    word = (
        "worse"
        if last - first >= TREND_STEP
        else "better"
        if last - first <= -TREND_STEP
        else "about the same"
    )
    return first, last, word


def week_group_menu(conn, per):
    days, groups = week_group_days(conn, per)
    while True:
        heading("MOOD BY GROUP: LAST 7 DAYS")
        print("   1  By gender\n   2  By age band\n   B  Back")
        choice = ask_choice("Choose 1, 2 or B: ", 2)
        if choice == 0:
            return
        col = "gender" if choice == 1 else "band"
        week_group_list(
            days,
            [g for g in groups if g["col"] == col],
            "BY GENDER" if col == "gender" else "BY AGE BAND",
        )


def week_group_list(days, groups, title):
    visible = [g for g in groups if g["patients"] >= MIN_GROUP]
    hidden = [g["key"] for g in groups if g["patients"] < MIN_GROUP]
    while True:
        heading(f"MOOD {title}: LAST 7 DAYS")
        print("  First 3 days against last 3 days. 1 is best, 6 is worst.\n")
        if not visible:
            print(
                f"  Every group has fewer than {MIN_GROUP} patients, so all are hidden."
            )
            return
        print(
            f"{'No':>3}  {'Group':<20}{'Patients':>8}{'First 3':>9}{'Last 3':>8}  Trend"
        )
        for i, g in enumerate(visible, 1):
            t = week_trend(g["daily"])
            cells = (
                f"{t[0]:>9.2f}{t[1]:>8.2f}  {t[2]}" if t else f"{'not enough days':>25}"
            )
            print(f"{i:>3}  {g['key']:<20}{g['patients']:>8}{cells}")
        if hidden:
            print(
                f"\n  Hidden (fewer than {MIN_GROUP} patients): {', '.join(hidden)}"
            )
        n = ask_choice(
            "Choose a group to see day by day, or B to go back: ", len(visible)
        )
        if n == 0:
            return
        week_group_detail(days, visible[n - 1])


def week_group_detail(days, group):
    heading(f"{group['key'].upper()}: LAST 7 DAYS ({group['patients']} patients)")
    print(
        "  Average mood per day. 1 is best, 6 is worst, so a longer bar is a worse day."
    )
    print(f"  A day with fewer than {MIN_GROUP} patients in the group is hidden.")

    prev_avg = None    # the average of the day before
    for day in days:
        label = datetime.strptime(day, "%Y-%m-%d").strftime("%a %d/%m")
        avg = group["daily"][day]

        if avg is None:
            print(f"\n    {label}  (hidden or no entries)")
            prev_avg = None
            continue

        # Compare with the day before
        if prev_avg is None:
            change = ""
        else:
            diff = avg - prev_avg
            if diff >= 0.05:
                words = "▲ worse"
            elif diff <= -0.05:
                words = "▼ better"
            else:
                words = "  same"
            change = words + f" {diff:+.2f}"

        print(f"\n    {label}  {text_bar(avg):<37} {avg:.2f}  {change}")
        prev_avg = avg

    # Find the best and worst day
    best_day = None
    worst_day = None
    shown_count = 0
    for day in days:
        avg = group["daily"][day]
        if avg is None:
            continue
        shown_count += 1
        if best_day is None or avg < group["daily"][best_day]:
            best_day = day
        if worst_day is None or avg > group["daily"][worst_day]:
            worst_day = day

    if shown_count >= 2:
        best_avg = group["daily"][best_day]
        worst_avg = group["daily"][worst_day]
        best_name = datetime.strptime(best_day, "%Y-%m-%d").strftime("%a")
        worst_name = datetime.strptime(worst_day, "%Y-%m-%d").strftime("%a")
        print(
            f"\n    Best day {best_avg:.2f} ({best_name}), worst day {worst_avg:.2f} ({worst_name})."
        )

    ask("\nPress Enter to go back to the list: ")
