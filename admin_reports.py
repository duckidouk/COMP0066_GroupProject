from datetime import datetime, timedelta
import pandas as pd
import admin_cli_prototype as core


TREND_STEP = 0.3  
# a week trend smaller than this in mood points shows "about the same"


def screen_reports(conn):
    while True:
        core.heading("VIEW REPORTS")
        print(
            "   1  Admin summary\n   2  Mood by gender and age band\n   3  Clinic overview\n"
            "   4  Overall mood trend\n   0  Back"
        )
        choice = core.ask_number("Choose a report: ", 0, 4)
        if choice == 0:
            return
        [None, summary, mood_groups, overview, overall_mood_trend][choice](conn)


# ---------------------------------------------------------------- Summary
def count_users(conn, role, status):
    return conn.execute("SELECT COUNT(*) FROM users WHERE role=? AND account_status=?",
                        (role, status)).fetchone()[0]   # [0] takes the first column


def print_role_counts(conn):
    print(f"  {'Role':<10}{'Active':>8}{'Disabled':>10}")   # The header
    for role in ("admin", "practitioner", "patient"):
        active = count_users(conn, role, "active")
        disabled = count_users(conn, role, "disabled")
        print(f"  {core.ROLE[role]:<10}{active:>8}{disabled:>10}")


def count_unallocated_patients(conn):
    """Active patients who have no MHWP."""
    return conn.execute("""
        SELECT COUNT(*) FROM users u
        JOIN patient_profiles pp ON pp.patient_id = u.user_id
        WHERE u.account_status='active' AND pp.assigned_practitioner_id IS NULL""").fetchone()[0]


def print_mhwp_table(conn, week_start, next_week):
    start, end = core.ts(week_start), core.ts(next_week)
    mhwps = conn.execute("""
        SELECT u.name, u.account_status,
          (SELECT COUNT(*) FROM patient_profiles pp
           WHERE pp.assigned_practitioner_id = u.user_id) AS patients,
          (SELECT COUNT(*) FROM appointments a
           WHERE a.practitioner_id = u.user_id AND a.status='confirmed'
             AND a.scheduled_time >= ? AND a.scheduled_time < ?) AS confirmed,
          (SELECT COUNT(*) FROM appointments a
           WHERE a.practitioner_id = u.user_id AND a.status='requested'
             AND a.scheduled_time >= ? AND a.scheduled_time < ?) AS requested
        FROM users u
        WHERE u.role='practitioner'
        ORDER BY u.user_id""", (start, end, start, end)).fetchall()

    print(f"  {'MHWP':<18}{'Status':<10}{'Patients':>9}{'Confirmed':>11}{'Requested':>11}")
    for m in mhwps:
        print(f"  {m['name']:<18}{m['account_status']:<10}"
              f"{m['patients']:>9}{m['confirmed']:>11}{m['requested']:>11}")


def summary(conn):
    week_start, next_week = core.week_bounds()
    week_end = next_week - timedelta(days=1)

    core.heading("ADMIN SUMMARY")
    print(f"  Week: {week_start:%a %d %b} to {week_end:%a %d %b %Y}\n")
    print_role_counts(conn)
    print(f"\n  Active patients without an MHWP: {count_unallocated_patients(conn)}\n")
    print_mhwp_table(conn, week_start, next_week)
# ----------------------------------------------------------------


def age_at(dob):
    if (
        not isinstance(dob, str) or not dob
    ):  # None, or NaN from pandas when no date of birth is given
        return None
    y, m, d = map(int, dob.split("-"))
    today = core.now()
    return today.year - y - ((today.month, today.day) < (m, d))


def patient_30day_averages(conn):
    """One row per active patient: their own 30 day average. Used by A8 and A8b."""
    df = core.frame(
        conn,
        """SELECT m.patient_id AS pid, m.score, u.gender, u.date_of_birth AS dob
                        FROM mood_entries m JOIN users u ON u.user_id = m.patient_id
                        WHERE u.role='patient' AND u.account_status='active'
                          AND m.created_at > ? AND m.created_at <= ?""",
        [core.ts(core.now() - timedelta(days=30)), core.ts(core.now())],
    )
    per = df.groupby("pid").agg(
        avg=("score", "mean"),
        entries=("score", "count"),
        gender=("gender", "first"),
        dob=("dob", "first"),
    )
    per["age"] = per["dob"].map(age_at)
    per["band"] = (
        pd.cut(
            per["age"],
            bins=[17, 24, 34, 49, 200],
            labels=["18 to 24", "25 to 34", "35 to 49", "50 and over"],
        )
        .astype(object)
        .fillna("not given")
    )
    per["gender"] = per["gender"].map(lambda g: core.GENDER_LABEL.get(g, "not given"))
    return per


def group_table(per, col):
    print(f"  {'Group':<20}{'Patients':>9}{'Average':>9}")
    for key, g in per.groupby(col):
        if len(g) < core.MIN_GROUP:
            print(f"  {key:<20}{'fewer than ' + str(core.MIN_GROUP):>18}")
        else:
            print(f"  {key:<20}{len(g):>9}{g['avg'].mean():>9.2f}")


def mood_groups(conn):
    per = patient_30day_averages(conn)
    core.heading("MOOD BY GENDER AND AGE BAND")
    print("  Last 30 days, active patients. Score 1 is best, 6 is worst.")
    print("  Each patient counts once, using their own 30 day average.")
    print(f"  Groups with fewer than {core.MIN_GROUP} patients are hidden.\n")
    print("  By gender")
    group_table(per, "gender")
    print("\n  By age band")
    group_table(per, "band")
    print(f"\n  Based on {int(per['entries'].sum())} entries from {len(per)} patients.")
    week_group_menu(conn, per)  # 7-day chart by group


def alert_count(conn):
    df = core.frame(
        conn,
        """SELECT m.patient_id AS pid, m.score FROM mood_entries m
                        JOIN users u ON u.user_id=m.patient_id
                        WHERE u.account_status='active' AND m.created_at > ? AND m.created_at <= ?
                        ORDER BY m.patient_id, m.created_at""",
        [core.ts(core.now() - timedelta(days=7)), core.ts(core.now())],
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
    mon, nxt = core.week_bounds()
    per = patient_30day_averages(conn)
    active = core.frame(
        conn,
        """SELECT u.user_id AS uid, pp.assigned_practitioner_id AS mhwp FROM users u
                            JOIN patient_profiles pp ON pp.patient_id=u.user_id
                            WHERE u.account_status='active'""",
    )
    mh = core.frame(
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
        (core.ts(core.now().replace(hour=0, minute=0)),),
    ).fetchone()[0]
    # only bookings of active MHWPs, so the numerator matches the capacity below
    conf, req = conn.execute(
        """SELECT SUM(a.status='confirmed'), SUM(a.status='requested')
                                FROM appointments a JOIN users m ON m.user_id = a.practitioner_id
                                WHERE m.account_status='active'
                                  AND a.scheduled_time >= ? AND a.scheduled_time < ?""",
        (core.ts(mon), core.ts(nxt)),
    ).fetchone()
    capacity = len(mh) * 5 * 8  # Monday to Friday, 8 one hour slots a day
    core.heading("CLINIC OVERVIEW")
    print(f"  Week: {mon:%a %d %b} to {nxt - timedelta(days=1):%a %d %b %Y}\n")
    print(f"  Active patients                       {len(active)}")
    print(f"  Active patients without an MHWP       {int(active['mhwp'].isna().sum())}")
    print(
        f"  Caseload per active MHWP              "
        f"lowest {int(caseload.min())}, average {caseload.mean():.1f}, highest {int(caseload.max())}"
    )
    print(f"  Logged a mood today                   {today} of {len(active)}")
    if len(per) >= core.MIN_GROUP:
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
    """Text bar chart of the average mood per day over the last `days` days."""
    start = (core.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    df = core.frame(
        conn,
        "SELECT date(created_at) AS day, score FROM mood_entries WHERE date(created_at) >= ?",
        (start,),
    )
    core.heading(f"MOOD TREND: LAST {days} DAYS")
    if df.empty:
        print("  No mood entries in this period.")
        return
    daily = df.groupby("day")["score"].agg(["mean", "count"])
    print("  Average mood per day across all patients. 1 = best, 6 = worst,")
    print("  so a longer bar means a worse day.\n")
    print(f"  {'Day':<11}{'':<26}{'Average':>7}{'Entries':>9}")
    for day, r in daily.iterrows():
        bar = "█" * round(r["mean"] * 4)  # 4 characters per point, at most 24
        print(
            f"  {core.show_date(day):<11}{bar:<26}{r['mean']:>7.2f}{int(r['count']):>9}"
        )
    if len(daily) >= 14:  # compare whole weeks, so one odd day does not decide it
        first, last = daily["mean"].iloc[:7].mean(), daily["mean"].iloc[-7:].mean()
        change = (
            "worse"
            if last - first >= TREND_STEP
            else "better"
            if last - first <= -TREND_STEP
            else "about the same"
        )
        print(
            f"\n  First week average {first:.2f}, last week average {last:.2f}: mood is {change}."
        )


def text_bar(value, per_point=6):
    """A bar of value * per_point characters, drawn to 1/8 of a character so small changes show."""
    eighths = round(value * per_point * 8)
    return "█" * (eighths // 8) + ("", "▏", "▎", "▍", "▌", "▋", "▊", "▉")[eighths % 8]


def week_group_days(conn, per):
    """Last 7 days for each gender and age band group, using the same patients as the tables above.
    Returns (days, groups). Each group is a dict: col, key, patients, daily {day: average or None}.
    A day is None when fewer than MIN_GROUP patients in the group logged a mood that day."""
    today = core.now()
    days = [(today - timedelta(days=d)).strftime("%Y-%m-%d") for d in range(6, -1, -1)]
    df = core.frame(
        conn,
        """SELECT patient_id AS pid, date(created_at) AS day, score FROM mood_entries
                        WHERE date(created_at) >= ? AND created_at <= ?""",
        [days[0], core.ts(today)],
    )
    df = df[df["pid"].isin(per.index)].join(per[["gender", "band"]], on="pid")
    groups = []
    for col in ("gender", "band"):
        for key, members in per.groupby(col):
            g = df[df[col] == key]
            avg, n = g.groupby("day")["score"].mean(), g.groupby("day")["pid"].nunique()
            daily = {
                d: (avg[d] if n.get(d, 0) >= core.MIN_GROUP else None) for d in days
            }
            groups.append(
                {"col": col, "key": key, "patients": len(members), "daily": daily}
            )
    return days, groups


def week_trend(daily):
    """(first 3 days average, last 3 days average, word), or None if there are too few days shown.
    3 days against 3 days, so one odd day does not decide it."""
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
    """First choose gender or age band, then a group, then see its day by day bar chart."""
    days, groups = week_group_days(conn, per)
    while True:
        core.heading("MOOD BY GROUP: LAST 7 DAYS")
        print("   1  By gender\n   2  By age band\n   0  Back")
        c = core.ask_number("Choose 1, 2 or 0: ", 0, 2)
        if c == 0:
            return
        col = "gender" if c == 1 else "band"
        week_group_list(
            days,
            [g for g in groups if g["col"] == col],
            "BY GENDER" if col == "gender" else "BY AGE BAND",
        )


def week_group_list(days, groups, title):
    """One line per group in this category, then the chart for the group chosen."""
    visible = [g for g in groups if g["patients"] >= core.MIN_GROUP]
    hidden = [g["key"] for g in groups if g["patients"] < core.MIN_GROUP]
    while True:
        core.heading(f"MOOD {title}: LAST 7 DAYS")
        print("  First 3 days against last 3 days. 1 is best, 6 is worst.\n")
        if not visible:
            print(
                f"  Every group has fewer than {core.MIN_GROUP} patients, so all are hidden."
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
                f"\n  Hidden (fewer than {core.MIN_GROUP} patients): {', '.join(hidden)}"
            )
        n = core.ask_number(
            "Choose a group to see day by day, or 0 to go back: ", 0, len(visible)
        )
        if n == 0:
            return
        week_group_detail(days, visible[n - 1])


def week_group_detail(days, g):
    core.heading(f"{g['key'].upper()}: LAST 7 DAYS ({g['patients']} patients)")
    print(
        "  Average mood per day. 1 is best, 6 is worst, so a longer bar is a worse day."
    )
    print(f"  A day with fewer than {core.MIN_GROUP} patients in the group is hidden.")
    prev = None
    for day in days:
        label = datetime.strptime(day, "%Y-%m-%d").strftime("%a %d/%m")
        avg = g["daily"][day]
        if avg is None:
            print(f"\n    {label}  (hidden or no entries)")
            prev = None
            continue
        change = ""
        if prev is not None:
            diff = avg - prev
            change = (
                "▲ worse" if diff >= 0.05 else "▼ better" if diff <= -0.05 else "  same"
            ) + f" {diff:+.2f}"
        print(f"\n    {label}  {text_bar(avg):<37} {avg:.2f}  {change}")
        prev = avg
    shown = {day: v for day, v in g["daily"].items() if v is not None}
    if len(shown) >= 2:  # lowest score is the best day
        best, worst = min(shown, key=shown.get), max(shown, key=shown.get)
        name = lambda day: datetime.strptime(day, "%Y-%m-%d").strftime("%a")
        print(
            f"\n    Best day {shown[best]:.2f} ({name(best)}), worst day {shown[worst]:.2f} ({name(worst)})."
        )
    core.ask("\nPress Enter to go back to the list: ")
