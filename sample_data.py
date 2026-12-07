import random
import sqlite3
from datetime import datetime, time, timedelta

from suicide_warning import (
    contains_suicide_warning_language,
    create_suicide_warning_alert,
)

DATABASE_PATH = "therapy_link.db"


def random_datetime(
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> datetime:
    end_date = end_date or datetime.now()
    start_date = start_date or end_date - timedelta(weeks=4)

    if start_date > end_date:
        raise ValueError("start_date must be earlier than or equal to end_date")

    seconds = (end_date - start_date).total_seconds()
    return start_date + timedelta(seconds=random.uniform(0, seconds))


# username, password, name, email, gender, date of birth, role, created at
SAMPLE_USERS = [
    ("admin", "", "TherapyLink Administrator", "admin@therapylink.test", "prefer_not_to_say", "1968-03-14", "admin", "2026-11-01T09:00:00"),
    ("mhwp1", "", "Dr Alex Brown", "alex.brown@therapylink.test", "female", "1975-09-02", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp2", "", "Dr Morgan Lee", "morgan.lee@therapylink.test", "female", "1982-06-21", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp3", "", "Dr Priya Shah", "priya.shah@therapylink.test", "male", "1988-11-30", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp4", "", "Dr Daniel Green", "daniel.green@therapylink.test", "male", "1991-04-08", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp5", "", "Dr Aisha Khan", "aisha.khan@therapylink.test", "female", "1994-12-17", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp6", "", "Dr Oliver Scott", "oliver.scott@therapylink.test", "female", "1997-07-25", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp7", "", "Dr Sofia Martinez", "sofia.martinez@therapylink.test", "female", "2000-02-11", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp8", "", "Dr Ethan Wright", "ethan.wright@therapylink.test", "non_binary", "2002-08-19", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp9", "", "Dr Grace Chen", "grace.chen@therapylink.test", "prefer_not_to_say", "2004-05-06", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp10", "", "Dr Noah Patel", "noah.patel@therapylink.test", "male", "2006-10-03", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp11", "", "Dr Maya Wilson", "maya.wilson@therapylink.test", "male", "1968-03-14", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp12", "", "Dr Lucas Evans", "lucas.evans@therapylink.test", "non_binary", "1975-09-02", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp13", "", "Dr Amara Okafor", "amara.okafor@therapylink.test", "male", "1982-06-21", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp14", "", "Dr Henry Adams", "henry.adams@therapylink.test", "female", "1988-11-30", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp15", "", "Dr Leila Hassan", "leila.hassan@therapylink.test", "prefer_not_to_say", "1991-04-08", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp16", "", "Dr Benjamin Turner", "benjamin.turner@therapylink.test", "female", "1994-12-17", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp17", "", "Dr Chloe Robinson", "chloe.robinson@therapylink.test", "male", "1997-07-25", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp18", "", "Dr Samuel Brooks", "samuel.brooks@therapylink.test", "female", "2000-02-11", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp19", "", "Dr Fatima Ali", "fatima.ali@therapylink.test", "prefer_not_to_say", "2002-08-19", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp20", "", "Dr James Cooper", "james.cooper@therapylink.test", "male", "2004-05-06", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp21", "", "Dr Elena Rossi", "elena.rossi@therapylink.test", "female", "2006-10-03", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp22", "", "Dr William Parker", "william.parker@therapylink.test", "non_binary", "1968-03-14", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp23", "", "Dr Nia Williams", "nia.williams@therapylink.test", "male", "1975-09-02", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp24", "", "Dr Arthur Bell", "arthur.bell@therapylink.test", "male", "1982-06-21", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp25", "", "Dr Zara Ahmed", "zara.ahmed@therapylink.test", "female", "1988-11-30", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp26", "", "Dr Leo Campbell", "leo.campbell@therapylink.test", "female", "1991-04-08", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp27", "", "Dr Emily Foster", "emily.foster@therapylink.test", "male", "1994-12-17", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp28", "", "Dr Yusuf Ibrahim", "yusuf.ibrahim@therapylink.test", "non_binary", "1997-07-25", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp29", "", "Dr Isla Hughes", "isla.hughes@therapylink.test", "male", "2000-02-11", "practitioner", "2026-11-01T09:00:00"),
    ("mhwp30", "", "Dr Theo Mitchell", "theo.mitchell@therapylink.test", "non_binary", "2002-08-19", "practitioner", "2026-11-01T09:00:00"),
    ("patient1", "", "Jamie Taylor", "jamie.taylor@therapylink.test", "male", "2004-05-06", "patient", "2026-11-01T09:00:00"),
    ("patient2", "", "Riley Morgan", "riley.morgan@therapylink.test", "non_binary", "2006-10-03", "patient", "2026-11-01T09:00:00"),
    ("patient3", "", "Casey Bennett", "casey.bennett@therapylink.test", "non_binary", "1968-03-14", "patient", "2026-11-01T09:00:00"),
    ("patient4", "", "Jordan Kim", "jordan.kim@therapylink.test", "male", "1975-09-02", "patient", "2026-11-01T09:00:00"),
    ("patient5", "", "Taylor Reed", "taylor.reed@therapylink.test", "male", "1982-06-21", "patient", "2026-11-01T09:00:00"),
    ("patient6", "", "Avery Brooks", "avery.brooks@therapylink.test", "male", "1988-11-30", "patient", "2026-11-01T09:00:00"),
    ("patient7", "", "Quinn Murphy", "quinn.murphy@therapylink.test", "male", "1991-04-08", "patient", "2026-11-01T09:00:00"),
    ("patient8", "", "Cameron Price", "cameron.price@therapylink.test", "non_binary", "1994-12-17", "patient", "2026-11-01T09:00:00"),
    ("patient9", "", "Drew Foster", "drew.foster@therapylink.test", "male", "1997-07-25", "patient", "2026-11-01T09:00:00"),
    ("patient10", "", "Harper Diaz", "harper.diaz@therapylink.test", "male", "2000-02-11", "patient", "2026-11-01T09:00:00"),
    ("patient11", "", "Reese Morgan", "reese.morgan@therapylink.test", "male", "2002-08-19", "patient", "2026-11-01T09:00:00"),
    ("patient12", "", "Rowan Cole", "rowan.cole@therapylink.test", "female", "2004-05-06", "patient", "2026-11-01T09:00:00"),
    ("patient13", "", "Morgan Hayes", "morgan.hayes@therapylink.test", "female", "2006-10-03", "patient", "2026-11-01T09:00:00"),
    ("patient14", "", "Alex Rivera", "alex.rivera@therapylink.test", "prefer_not_to_say", "1968-03-14", "patient", "2026-11-01T09:00:00"),
    ("patient15", "", "Jamie Collins", "jamie.collins@therapylink.test", "female", "1975-09-02", "patient", "2026-11-01T09:00:00"),
    ("patient16", "", "Riley Thompson", "riley.thompson@therapylink.test", "female", "1982-06-21", "patient", "2026-11-01T09:00:00"),
    ("patient17", "", "Casey Ward", "casey.ward@therapylink.test", "female", "1988-11-30", "patient", "2026-11-01T09:00:00"),
    ("patient18", "", "Jordan Price", "jordan.price@therapylink.test", "female", "1991-04-08", "patient", "2026-11-01T09:00:00"),
    ("patient19", "", "Taylor James", "taylor.james@therapylink.test", "female", "1994-12-17", "patient", "2026-11-01T09:00:00"),
    ("patient20", "", "Avery Scott", "avery.scott@therapylink.test", "prefer_not_to_say", "1997-07-25", "patient", "2026-11-01T09:00:00"),
    ("patient21", "", "Quinn Bell", "quinn.bell@therapylink.test", "non_binary", "2000-02-11", "patient", "2026-11-01T09:00:00"),
    ("patient22", "", "Cameron Young", "cameron.young@therapylink.test", "female", "2002-08-19", "patient", "2026-11-01T09:00:00"),
    ("patient23", "", "Drew King", "drew.king@therapylink.test", "female", "2004-05-06", "patient", "2026-11-01T09:00:00"),
    ("patient24", "", "Harper Lewis", "harper.lewis@therapylink.test", "female", "2006-10-03", "patient", "2026-11-01T09:00:00"),
    ("patient25", "", "Reese Carter", "reese.carter@therapylink.test", "female", "1968-03-14", "patient", "2026-11-01T09:00:00"),
    ("patient26", "", "Rowan Mitchell", "rowan.mitchell@therapylink.test", "female", "1975-09-02", "patient", "2026-11-01T09:00:00"),
    ("patient27", "", "Morgan Evans", "morgan.evans@therapylink.test", "female", "1982-06-21", "patient", "2026-11-01T09:00:00"),
    ("patient28", "", "Alex Turner", "alex.turner@therapylink.test", "non_binary", "1988-11-30", "patient", "2026-11-01T09:00:00"),
    ("patient29", "", "Jamie Cooper", "jamie.cooper@therapylink.test", "male", "1991-04-08", "patient", "2026-11-01T09:00:00"),
    ("patient30", "", "Riley Parker", "riley.parker@therapylink.test", "male", "1994-12-17", "patient", "2026-11-01T09:00:00"),
    ("patient31", "", "Casey Adams", "casey.adams@therapylink.test", "female", "1997-07-25", "patient", "2026-11-01T09:00:00"),
    ("patient32", "", "Jordan Hughes", "jordan.hughes@therapylink.test", "male", "2000-02-11", "patient", "2026-11-01T09:00:00"),
    ("patient33", "", "Taylor Bennett", "taylor.bennett@therapylink.test", "male", "2002-08-19", "patient", "2026-11-01T09:00:00"),
    ("patient34", "", "Avery Kim", "avery.kim@therapylink.test", "female", "2004-05-06", "patient", "2026-11-01T09:00:00"),
    ("patient35", "", "Quinn Reed", "quinn.reed@therapylink.test", "male", "2006-10-03", "patient", "2026-11-01T09:00:00"),
    ("patient36", "", "Cameron Brooks", "cameron.brooks@therapylink.test", "non_binary", "1968-03-14", "patient", "2026-11-01T09:00:00"),
    ("patient37", "", "Drew Murphy", "drew.murphy@therapylink.test", "male", "1975-09-02", "patient", "2026-11-01T09:00:00"),
    ("patient38", "", "Harper Price", "harper.price@therapylink.test", "male", "1982-06-21", "patient", "2026-11-01T09:00:00"),
    ("patient39", "", "Reese Foster", "reese.foster@therapylink.test", "non_binary", "1988-11-30", "patient", "2026-11-01T09:00:00"),
    ("patient40", "", "Rowan Diaz", "rowan.diaz@therapylink.test", "female", "1991-04-08", "patient", "2026-11-01T09:00:00"),
    ("patient41", "", "Morgan Cole", "morgan.cole@therapylink.test", "female", "1994-12-17", "patient", "2026-11-01T09:00:00"),
    ("patient42", "", "Alex Hayes", "alex.hayes@therapylink.test", "prefer_not_to_say", "1997-07-25", "patient", "2026-11-01T09:00:00"),
    ("patient43", "", "Jamie Rivera", "jamie.rivera@therapylink.test", "non_binary", "2000-02-11", "patient", "2026-11-01T09:00:00"),
    ("patient44", "", "Riley Collins", "riley.collins@therapylink.test", "female", "2002-08-19", "patient", "2026-11-01T09:00:00"),
    ("patient45", "", "Casey Thompson", "casey.thompson@therapylink.test", "male", "2004-05-06", "patient", "2026-11-01T09:00:00"),
    ("patient46", "", "Jordan Ward", "jordan.ward@therapylink.test", "male", "2006-10-03", "patient", "2026-11-01T09:00:00"),
    ("patient47", "", "Taylor Jameson", "taylor.jameson@therapylink.test", "male", "1968-03-14", "patient", "2026-11-01T09:00:00"),
    ("patient48", "", "Avery Reed", "avery.reed@therapylink.test", "female", "1975-09-02", "patient", "2026-11-01T09:00:00"),
    ("patient49", "", "Quinn Scott", "quinn.scott@therapylink.test", "male", "1982-06-21", "patient", "2026-11-01T09:00:00"),
    ("patient50", "", "Cameron Bell", "cameron.bell@therapylink.test", "prefer_not_to_say", "1988-11-30", "patient", "2026-11-01T09:00:00"),
    ("patient51", "", "Drew Young", "drew.young@therapylink.test", "male", "1991-04-08", "patient", "2026-11-01T09:00:00"),
    ("patient52", "", "Harper King", "harper.king@therapylink.test", "non_binary", "1994-12-17", "patient", "2026-11-01T09:00:00"),
    ("patient53", "", "Reese Lewis", "reese.lewis@therapylink.test", "prefer_not_to_say", "1997-07-25", "patient", "2026-11-01T09:00:00"),
    ("patient54", "", "Rowan Carter", "rowan.carter@therapylink.test", "female", "2000-02-11", "patient", "2026-11-01T09:00:00"),
    ("patient55", "", "Morgan Mitchell", "morgan.mitchell@therapylink.test", "male", "2002-08-19", "patient", "2026-11-01T09:00:00"),
    ("patient56", "", "Alex Evans", "alex.evans@therapylink.test", "female", "2004-05-06", "patient", "2026-11-01T09:00:00"),
    ("patient57", "", "Jamie Turner", "jamie.turner@therapylink.test", "male", "2006-10-03", "patient", "2026-11-01T09:00:00"),
    ("patient58", "", "Riley Cooper", "riley.cooper@therapylink.test", "female", "1968-03-14", "patient", "2026-11-01T09:00:00"),
    ("patient59", "", "Casey Parker", "casey.parker@therapylink.test", "male", "1975-09-02", "patient", "2026-11-01T09:00:00"),
    ("patient60", "", "Jordan Adams", "jordan.adams@therapylink.test", "female", "1982-06-21", "patient", "2026-11-01T09:00:00"),
    ("patient61", "", "Taylor Hughes", "taylor.hughes@therapylink.test", "prefer_not_to_say", "1988-11-30", "patient", "2026-11-01T09:00:00"),
    ("patient62", "", "Avery Bennett", "avery.bennett@therapylink.test", "male", "1991-04-08", "patient", "2026-11-01T09:00:00"),
    ("patient63", "", "Quinn Kim", "quinn.kim@therapylink.test", "non_binary", "1994-12-17", "patient", "2026-11-01T09:00:00"),
    ("patient64", "", "Cameron Reed", "cameron.reed@therapylink.test", "male", "1997-07-25", "patient", "2026-11-01T09:00:00"),
    ("patient65", "", "Drew Brooks", "drew.brooks@therapylink.test", "non_binary", "2000-02-11", "patient", "2026-11-01T09:00:00"),
    ("patient66", "", "Harper Murphy", "harper.murphy@therapylink.test", "non_binary", "2002-08-19", "patient", "2026-11-01T09:00:00"),
    ("patient67", "", "Reese Price", "reese.price@therapylink.test", "male", "2004-05-06", "patient", "2026-11-01T09:00:00"),
    ("patient68", "", "Rowan Foster", "rowan.foster@therapylink.test", "female", "2006-10-03", "patient", "2026-11-01T09:00:00"),
    ("patient69", "", "Morgan Diaz", "morgan.diaz@therapylink.test", "male", "1968-03-14", "patient", "2026-11-01T09:00:00"),
    ("patient70", "", "Alex Cole", "alex.cole@therapylink.test", "male", "1975-09-02", "patient", "2026-11-01T09:00:00"),
]

# Accounts the admin has disabled: username, disabled at.
# A disabled account has no practitioner, and a disabled practitioner has no patients.
SAMPLE_DISABLED_USERS = [
    ("mhwp26", "2026-11-20T09:00:00"),
    ("mhwp27", "2026-11-20T09:00:00"),
    ("mhwp28", "2026-11-20T09:00:00"),
    ("mhwp29", "2026-11-20T09:00:00"),
    ("mhwp30", "2026-11-20T09:00:00"),
    ("patient58", "2026-11-20T09:00:00"),
    ("patient69", "2026-11-20T09:00:00"),
    ("patient70", "2026-11-20T09:00:00"),
]

SAMPLE_PATIENT_PROFILES = [
    ("patient1", "emergency1@therapylink.test", "mhwp1"),
    ("patient2", "emergency2@therapylink.test", "mhwp2"),
    ("patient3", "emergency3@therapylink.test", "mhwp3"),
    ("patient4", "emergency4@therapylink.test", "mhwp4"),
    ("patient5", "emergency5@therapylink.test", "mhwp5"),
    ("patient6", "emergency6@therapylink.test", "mhwp6"),
    ("patient7", "emergency7@therapylink.test", "mhwp7"),
    ("patient8", "emergency8@therapylink.test", "mhwp8"),
    ("patient9", "emergency9@therapylink.test", "mhwp9"),
    ("patient10", "emergency10@therapylink.test", "mhwp10"),
    ("patient11", "emergency11@therapylink.test", "mhwp11"),
    ("patient12", "emergency12@therapylink.test", "mhwp12"),
    ("patient13", "emergency13@therapylink.test", "mhwp13"),
    ("patient14", "emergency14@therapylink.test", "mhwp14"),
    ("patient15", "emergency15@therapylink.test", "mhwp15"),
    ("patient16", "emergency16@therapylink.test", "mhwp16"),
    ("patient17", "emergency17@therapylink.test", "mhwp17"),
    ("patient18", "emergency18@therapylink.test", "mhwp18"),
    ("patient19", "emergency19@therapylink.test", "mhwp19"),
    ("patient20", "emergency20@therapylink.test", "mhwp20"),
    ("patient21", "emergency21@therapylink.test", "mhwp21"),
    ("patient22", "emergency22@therapylink.test", "mhwp22"),
    ("patient23", "emergency23@therapylink.test", "mhwp23"),
    ("patient24", "emergency24@therapylink.test", "mhwp24"),
    ("patient25", "emergency25@therapylink.test", "mhwp25"),
    ("patient26", "emergency26@therapylink.test", "mhwp11"),
    ("patient27", "emergency27@therapylink.test", "mhwp12"),
    ("patient28", "emergency28@therapylink.test", "mhwp13"),
    ("patient29", "emergency29@therapylink.test", "mhwp14"),
    ("patient30", "emergency30@therapylink.test", "mhwp15"),
    ("patient31", "emergency31@therapylink.test", "mhwp1"),
    ("patient32", "emergency32@therapylink.test", "mhwp2"),
    ("patient33", "emergency33@therapylink.test", "mhwp3"),
    ("patient34", "emergency34@therapylink.test", "mhwp4"),
    ("patient35", "emergency35@therapylink.test", "mhwp5"),
    ("patient36", "emergency36@therapylink.test", "mhwp6"),
    ("patient37", "emergency37@therapylink.test", "mhwp7"),
    ("patient38", "emergency38@therapylink.test", "mhwp8"),
    ("patient39", "emergency39@therapylink.test", "mhwp9"),
    ("patient40", "emergency40@therapylink.test", "mhwp10"),
    ("patient41", "emergency41@therapylink.test", "mhwp11"),
    ("patient42", "emergency42@therapylink.test", "mhwp12"),
    ("patient43", "emergency43@therapylink.test", "mhwp13"),
    ("patient44", "emergency44@therapylink.test", "mhwp14"),
    ("patient45", "emergency45@therapylink.test", "mhwp15"),
    ("patient46", "emergency46@therapylink.test", "mhwp16"),
    ("patient47", "emergency47@therapylink.test", "mhwp17"),
    ("patient48", "emergency48@therapylink.test", "mhwp18"),
    ("patient49", "emergency49@therapylink.test", "mhwp19"),
    ("patient50", "emergency50@therapylink.test", "mhwp20"),
    ("patient51", "emergency51@therapylink.test", "mhwp21"),
    ("patient52", "emergency52@therapylink.test", "mhwp22"),
    ("patient53", "emergency53@therapylink.test", "mhwp23"),
    ("patient54", "emergency54@therapylink.test", "mhwp24"),
    ("patient55", "emergency55@therapylink.test", "mhwp25"),
    ("patient56", "emergency56@therapylink.test", "mhwp16"),
    ("patient57", "emergency57@therapylink.test", "mhwp17"),
    ("patient58", "emergency58@therapylink.test", None),
    ("patient59", "emergency59@therapylink.test", "mhwp18"),
    ("patient60", "emergency60@therapylink.test", "mhwp19"),
    ("patient61", "emergency61@therapylink.test", None),
    ("patient62", "emergency62@therapylink.test", None),
    ("patient63", "emergency63@therapylink.test", None),
    ("patient64", "emergency64@therapylink.test", None),
    ("patient65", "emergency65@therapylink.test", None),
    ("patient66", "emergency66@therapylink.test", None),
    ("patient67", "emergency67@therapylink.test", None),
    ("patient68", "emergency68@therapylink.test", None),
    ("patient69", "emergency69@therapylink.test", None),
    ("patient70", "emergency70@therapylink.test", None),
]

# The catalogue is populated by schema.py. These are fictional demo assignments.
SAMPLE_PATIENT_CONDITIONS = [
    ("patient1", "Generalized anxiety disorder", "mhwp1"),
    ("patient2", "Acute stress reaction", "mhwp2"),
    ("patient3", "Mild depressive episode", "mhwp3"),
    ("patient4", "Social phobias", "mhwp4"),
    ("patient5", "Adjustment disorders", "mhwp5"),
    ("patient6", "Moderate depressive episode", "mhwp6"),
    ("patient7", "Obsessive-compulsive disorder, unspecified", "mhwp7"),
    ("patient8", "Post-traumatic stress disorder", "mhwp8"),
    ("patient9", "Severe depressive episode without psychotic symptoms", "mhwp9"),
    ("patient10", "Recurrent depressive disorder, unspecified", "mhwp10"),
    ("patient11", "Generalized anxiety disorder", "mhwp11"),
    ("patient12", "Acute stress reaction", "mhwp12"),
    ("patient13", "Mild depressive episode", "mhwp13"),
    ("patient14", "Social phobias", "mhwp14"),
    ("patient15", "Adjustment disorders", "mhwp15"),
    ("patient16", "Moderate depressive episode", "mhwp16"),
    ("patient17", "Obsessive-compulsive disorder, unspecified", "mhwp17"),
    ("patient18", "Post-traumatic stress disorder", "mhwp18"),
    ("patient19", "Severe depressive episode without psychotic symptoms", "mhwp19"),
    ("patient20", "Recurrent depressive disorder, unspecified", "mhwp20"),
    ("patient21", "Generalized anxiety disorder", "mhwp21"),
    ("patient22", "Acute stress reaction", "mhwp22"),
    ("patient23", "Mild depressive episode", "mhwp23"),
    ("patient24", "Social phobias", "mhwp24"),
    ("patient25", "Adjustment disorders", "mhwp25"),
    ("patient26", "Moderate depressive episode", "mhwp26"),
    ("patient27", "Obsessive-compulsive disorder, unspecified", "mhwp27"),
    ("patient28", "Post-traumatic stress disorder", "mhwp28"),
    ("patient29", "Severe depressive episode without psychotic symptoms", "mhwp29"),
    ("patient30", "Recurrent depressive disorder, unspecified", "mhwp30"),
    ("patient31", "Generalized anxiety disorder", "mhwp1"),
    ("patient32", "Acute stress reaction", "mhwp2"),
    ("patient33", "Mild depressive episode", "mhwp3"),
    ("patient34", "Social phobias", "mhwp4"),
    ("patient35", "Adjustment disorders", "mhwp5"),
    ("patient36", "Moderate depressive episode", "mhwp6"),
    ("patient37", "Obsessive-compulsive disorder, unspecified", "mhwp7"),
    ("patient38", "Post-traumatic stress disorder", "mhwp8"),
    ("patient39", "Severe depressive episode without psychotic symptoms", "mhwp9"),
    ("patient40", "Recurrent depressive disorder, unspecified", "mhwp10"),
    ("patient41", "Generalized anxiety disorder", "mhwp11"),
    ("patient42", "Acute stress reaction", "mhwp12"),
    ("patient43", "Mild depressive episode", "mhwp13"),
    ("patient44", "Social phobias", "mhwp14"),
    ("patient45", "Adjustment disorders", "mhwp15"),
    ("patient46", "Moderate depressive episode", "mhwp16"),
    ("patient47", "Obsessive-compulsive disorder, unspecified", "mhwp17"),
    ("patient48", "Post-traumatic stress disorder", "mhwp18"),
    ("patient49", "Severe depressive episode without psychotic symptoms", "mhwp19"),
    ("patient50", "Recurrent depressive disorder, unspecified", "mhwp20"),
    ("patient51", "Generalized anxiety disorder", "mhwp21"),
    ("patient52", "Acute stress reaction", "mhwp22"),
    ("patient53", "Mild depressive episode", "mhwp23"),
    ("patient54", "Social phobias", "mhwp24"),
    ("patient55", "Adjustment disorders", "mhwp25"),
    ("patient56", "Moderate depressive episode", "mhwp26"),
    ("patient57", "Obsessive-compulsive disorder, unspecified", "mhwp27"),
    ("patient58", "Post-traumatic stress disorder", "mhwp28"),
    ("patient59", "Severe depressive episode without psychotic symptoms", "mhwp29"),
    ("patient60", "Recurrent depressive disorder, unspecified", "mhwp30"),
    ("patient61", "Generalized anxiety disorder", "mhwp1"),
    ("patient62", "Acute stress reaction", "mhwp2"),
    ("patient63", "Mild depressive episode", "mhwp3"),
    ("patient64", "Social phobias", "mhwp4"),
    ("patient65", "Adjustment disorders", "mhwp5"),
    ("patient66", "Moderate depressive episode", "mhwp6"),
    ("patient67", "Obsessive-compulsive disorder, unspecified", "mhwp7"),
    ("patient68", "Post-traumatic stress disorder", "mhwp8"),
    ("patient69", "Severe depressive episode without psychotic symptoms", "mhwp9"),
    ("patient70", "Recurrent depressive disorder, unspecified", "mhwp10"),
]

SAMPLE_MOOD_ENTRIES = [
    ("patient1", 2, "Felt rested after a good night's sleep."),
    ("patient1", 4, "A busy day left me feeling tense."),
    ("patient1", 3, "A short walk helped me feel more settled."),
    ("patient2", 5, "I felt overwhelmed by several things today."),
    ("patient2", 4, "Talking with a friend helped a little."),
    ("patient2", 3, "I made time to rest this afternoon."),
    ("patient3", 3, "I felt calmer after taking a short walk."),
    ("patient3", 4, "A busy day left me feeling tense."),
    ("patient3", 2, "I slept well and felt rested today."),
    ("patient4", 2, "I felt focused and ready for the day."),
    ("patient4", 3, "I took a break when I needed one."),
    ("patient4", 4, "I felt a little anxious this afternoon."),
    ("patient5", 5, "I felt overwhelmed by my to-do list."),
    ("patient5", 4, "Talking with a friend helped a little."),
    ("patient5", 3, "I made time to rest this afternoon."),
    ("patient6", 3, "I felt more settled after lunch."),
    ("patient6", 2, "I enjoyed spending time outdoors."),
    ("patient6", 3, "I managed a difficult task today."),
    ("patient7", 4, "I had a stressful morning."),
    ("patient7", 5, "I found it hard to switch off today."),
    ("patient7", 3, "A quiet evening helped me unwind."),
    ("patient8", 2, "I felt cheerful when I woke up."),
    ("patient8", 3, "I felt a bit tired in the afternoon."),
    ("patient8", 2, "I had a peaceful day."),
    ("patient9", 4, "I was nervous about an upcoming event."),
    ("patient9", 3, "I tried a breathing exercise today."),
    ("patient9", 4, "I felt unsettled before bed."),
    ("patient10", 3, "I felt okay after getting some fresh air."),
    ("patient10", 2, "I had a good conversation today."),
    ("patient10", 3, "I finished the day feeling steady."),
    ("patient11", 5, "I felt under pressure at work."),
    ("patient11", 4, "I took a proper lunch break today."),
    ("patient11", 3, "I felt less tense by the evening."),
    ("patient12", 2, "I woke up feeling hopeful."),
    ("patient12", 3, "I had a low-energy afternoon."),
    ("patient12", 2, "I did something kind for myself today."),
    ("patient13", 3, "I kept a good pace through the day."),
    ("patient13", 4, "I felt worried about a family matter."),
    ("patient13", 3, "I felt more relaxed after dinner."),
    ("patient14", 4, "I had a restless night and felt tired."),
    ("patient14", 3, "A short break helped me reset."),
    ("patient14", 2, "I felt rested after an early night."),
    ("patient15", 5, "I struggled to concentrate today."),
    ("patient15", 4, "I reached out to someone I trust."),
    ("patient15", 3, "I felt supported by a friend today."),
    ("patient16", 2, "I enjoyed a relaxed start to the day."),
    ("patient16", 3, "I felt unsettled during a meeting."),
    ("patient16", 2, "I felt more confident by the evening."),
    ("patient17", 4, "I felt stretched by several commitments."),
    ("patient17", 5, "I found today especially demanding."),
    ("patient17", 4, "I gave myself time to slow down."),
    ("patient18", 3, "I had a steady day overall."),
    ("patient18", 2, "I felt proud of a small accomplishment."),
    ("patient18", 3, "I felt tired but content today."),
    ("patient19", 4, "I was uneasy about a change in plans."),
    ("patient19", 3, "I made space to think things through."),
    ("patient19", 2, "I felt more at ease this evening."),
    ("patient20", 3, "I felt balanced between work and rest."),
    ("patient20", 4, "I felt impatient during a busy afternoon."),
    ("patient20", 3, "I wound down with a calming activity."),
    ("patient21", 2, "I felt energised after my morning walk."),
    ("patient21", 3, "I felt a little flat after lunch."),
    ("patient21", 2, "I enjoyed catching up with a friend."),
    ("patient22", 5, "I felt anxious about several deadlines."),
    ("patient22", 4, "I broke my tasks into smaller steps."),
    ("patient22", 3, "The smaller steps made today manageable."),
    ("patient23", 3, "I felt comfortable with my routine today."),
    ("patient23", 2, "I took time to enjoy a favourite meal."),
    ("patient23", 3, "I felt calm at the end of the day."),
    ("patient24", 4, "I felt distracted and needed extra breaks."),
    ("patient24", 3, "I got outside for a little while."),
    ("patient24", 4, "I had mixed feelings about today."),
    ("patient25", 2, "I felt refreshed after a good night's sleep."),
    ("patient25", 3, "I felt tense while running errands."),
    ("patient25", 2, "I took a quiet moment for myself."),
    ("patient26", 4, "I had trouble getting started this morning."),
    ("patient26", 3, "I made progress after asking for help."),
    ("patient26", 3, "I felt relieved when I finished my tasks."),
    ("patient27", 3, "I kept calm during a busy day."),
    ("patient27", 4, "I felt frustrated by a delay."),
    ("patient27", 3, "I let go of things I could not control."),
    ("patient28", 2, "I enjoyed a peaceful morning."),
    ("patient28", 3, "I felt tired after a long afternoon."),
    ("patient28", 2, "I felt grateful for a supportive message."),
    ("patient29", 4, "I worried about making a good impression."),
    ("patient29", 3, "I felt more comfortable after talking it through."),
    ("patient29", 2, "I felt optimistic about tomorrow."),
    ("patient30", 5, "I had a lot on my mind today."),
    ("patient30", 4, "I paused to take a few deep breaths."),
    ("patient30", 3, "I felt less overwhelmed by the evening."),
    ("patient31", 3, "I felt settled after my usual routine."),
    ("patient31", 2, "I enjoyed a walk in the afternoon."),
    ("patient31", 3, "I made time for a relaxing evening."),
    ("patient32", 4, "I felt nervous before an appointment."),
    ("patient32", 3, "The appointment went better than expected."),
    ("patient32", 2, "I felt relieved and more positive today."),
    ("patient33", 2, "I woke feeling rested and clear-headed."),
    ("patient33", 3, "I felt low on energy after lunch."),
    ("patient33", 2, "I did something enjoyable this evening."),
    ("patient34", 5, "I felt rushed for most of the day."),
    ("patient34", 4, "I prioritised one task at a time."),
    ("patient34", 3, "I felt calmer after finishing my main task."),
    ("patient35", 3, "I felt connected after speaking with family."),
    ("patient35", 4, "I felt uneasy about a decision."),
    ("patient35", 3, "I gave myself time to consider my options."),
    ("patient36", 2, "I had a calm start to the morning."),
    ("patient36", 3, "A change of plans made me feel unsettled."),
    ("patient36", 2, "I adapted and ended the day feeling okay."),
    ("patient37", 4, "I was tense while preparing for a task."),
    ("patient37", 3, "I took a short break and stretched."),
    ("patient37", 3, "I felt more comfortable by the afternoon."),
    ("patient38", 3, "I had an ordinary but steady day."),
    ("patient38", 2, "I found time to do something creative."),
    ("patient38", 3, "I felt content with how today went."),
    ("patient39", 5, "I felt discouraged by a setback."),
    ("patient39", 4, "I reminded myself that progress takes time."),
    ("patient39", 3, "I noticed one thing that went well today."),
    ("patient40", 2, "I felt rested and ready this morning."),
    ("patient40", 3, "I felt a little overwhelmed by noise."),
    ("patient40", 2, "A quiet break helped me feel better."),
    ("patient41", 4, "I felt uncertain about a conversation."),
    ("patient41", 3, "I communicated more openly than I expected."),
    ("patient41", 2, "I felt proud of speaking up today."),
    ("patient42", 3, "I felt balanced and present today."),
    ("patient42", 4, "I felt frustrated when plans changed."),
    ("patient42", 3, "I found a new plan that worked for me."),
    ("patient43", 2, "I enjoyed a relaxed breakfast."),
    ("patient43", 3, "I felt tired after a full day."),
    ("patient43", 2, "I made sure to get enough rest tonight."),
    ("patient44", 4, "I felt stressed by competing priorities."),
    ("patient44", 3, "I asked for support with one task."),
    ("patient44", 3, "Sharing the load made today easier."),
    ("patient45", 3, "I felt comfortable spending time alone."),
    ("patient45", 2, "I enjoyed a conversation with a neighbour."),
    ("patient45", 3, "I felt good about keeping in touch."),
    ("patient46", 5, "I was worried about an upcoming change."),
    ("patient46", 4, "I wrote down questions to help me prepare."),
    ("patient46", 3, "Having a plan helped me feel steadier."),
    ("patient47", 2, "I felt upbeat after listening to music."),
    ("patient47", 3, "I had a demanding afternoon."),
    ("patient47", 2, "I relaxed with a favourite book tonight."),
    ("patient48", 4, "I found it hard to focus this morning."),
    ("patient48", 3, "I worked in shorter, manageable intervals."),
    ("patient48", 2, "I felt satisfied with my progress today."),
    ("patient49", 3, "I felt relaxed while doing a familiar activity."),
    ("patient49", 4, "I felt anxious about a phone call."),
    ("patient49", 3, "Making the call was a relief."),
    ("patient50", 2, "I slept well and felt refreshed."),
    ("patient50", 3, "I felt irritable when I got hungry."),
    ("patient50", 2, "A meal and some rest helped."),
    ("patient51", 4, "I felt pressure to get everything done."),
    ("patient51", 3, "I chose the most important things first."),
    ("patient51", 2, "I felt relieved after completing my priorities."),
    ("patient52", 3, "I had a calm day at home."),
    ("patient52", 2, "I enjoyed getting some fresh air."),
    ("patient52", 3, "I felt comfortable winding down tonight."),
    ("patient53", 5, "I felt lonely for part of the day."),
    ("patient53", 4, "I sent a message to someone I miss."),
    ("patient53", 3, "We had a nice conversation this evening."),
    ("patient54", 3, "I felt capable of handling today's plans."),
    ("patient54", 4, "A delay made me feel impatient."),
    ("patient54", 3, "I used the extra time to take a break."),
    ("patient55", 2, "I felt optimistic when I woke up."),
    ("patient55", 3, "I felt unsettled by some news."),
    ("patient55", 2, "Talking it over helped me feel grounded."),
    ("patient56", 4, "I felt tired after a restless night."),
    ("patient56", 3, "I paced myself and took a break."),
    ("patient56", 2, "I felt better after an early evening."),
    ("patient57", 3, "I enjoyed a routine that felt familiar."),
    ("patient57", 4, "I felt nervous about trying something new."),
    ("patient57", 3, "I tried it and felt glad I did."),
    ("patient58", 5, "I felt weighed down by a difficult week."),
    ("patient58", 4, "I took time to notice what I needed."),
    ("patient58", 3, "Resting helped me feel more like myself."),
    ("patient59", 2, "I felt calm while preparing breakfast."),
    ("patient59", 3, "I felt distracted by several notifications."),
    ("patient59", 2, "Turning off my phone helped me relax."),
    ("patient60", 4, "I felt uncertain about how someone was feeling."),
    ("patient60", 3, "I asked directly instead of guessing."),
    ("patient60", 2, "I felt reassured after we talked."),
    ("patient61", 3, "I felt steady through a busy morning."),
    ("patient61", 2, "I enjoyed a break with a colleague."),
    ("patient61", 3, "I felt ready for tomorrow."),
    ("patient62", 5, "I felt frustrated with myself today."),
    ("patient62", 4, "I tried to speak to myself more kindly."),
    ("patient62", 3, "I recognised a few things I did well."),
    ("patient63", 2, "I felt peaceful after a slow morning."),
    ("patient63", 3, "I felt tense while waiting for news."),
    ("patient63", 2, "The news was reassuring and I relaxed."),
    ("patient64", 4, "I had difficulty switching between tasks."),
    ("patient64", 3, "I focused on one thing at a time."),
    ("patient64", 3, "I felt more organised by the evening."),
    ("patient65", 3, "I felt grateful for a helpful friend."),
    ("patient65", 2, "I enjoyed a hobby I had missed."),
    ("patient65", 3, "I felt relaxed after making time for myself."),
    ("patient66", 5, "I felt anxious about a busy schedule."),
    ("patient66", 4, "I left some space between my plans."),
    ("patient66", 3, "Having more space made the day easier."),
    ("patient67", 2, "I felt positive after a good night's rest."),
    ("patient67", 3, "I felt a little down in the afternoon."),
    ("patient67", 2, "I made a plan I am looking forward to."),
    ("patient68", 4, "I felt stressed about an unexpected expense."),
    ("patient68", 3, "I looked at my options and made a plan."),
    ("patient68", 3, "I felt more in control today."),
    ("patient69", 3, "I had a quiet day and felt at ease."),
    ("patient69", 2, "I enjoyed a meal with someone close to me."),
    ("patient69", 3, "I felt peaceful as the day ended."),
    ("patient70", 4, "I felt worried about an upcoming conversation."),
    ("patient70", 3, "I thought about what I wanted to say."),
    ("patient70", 2, "The conversation went well and I felt relieved."),
    ("patient2", 4, "I felt more settled after taking a quiet break."),
    ("patient2", 3, "A conversation with a friend lifted my mood."),
    ("patient3", 4, "I felt tense while waiting for an update."),
    ("patient3", 3, "Making a simple plan helped me feel calmer."),
    ("patient8", 2, "I enjoyed having a little time to myself."),
    ("patient8", 4, "I felt drained after a long day."),
    ("patient21", 3, "A short walk helped me clear my thoughts."),
    ("patient21", 2, "I felt at ease while spending time outdoors."),
    ("patient28", 4, "I found it difficult to focus on one thing."),
    ("patient28", 3, "Breaking tasks up made them feel manageable."),
    ("patient36", 2, "I felt encouraged after finishing a small task."),
    ("patient36", 3, "I felt tired but comfortable by the evening."),
    ("patient39", 5, "I felt worried about plans changing."),
    ("patient39", 3, "Talking through my options helped."),
    ("patient43", 3, "I felt steady during a busy afternoon."),
    ("patient43", 2, "A relaxing evening helped me unwind."),
    ("patient52", 4, "I felt unsettled after a change to my routine."),
    ("patient52", 3, "I took a break and felt more focused."),
    ("patient63", 2, "I felt peaceful while listening to music."),
    ("patient63", 3, "I was a little tense before a meeting."),
    ("patient65", 3, "I felt supported after catching up with a friend."),
    ("patient65", 2, "I enjoyed making time for a favourite activity."),
    ("patient66", 5, "I felt stretched by several responsibilities."),
    ("patient66", 3, "Taking things one step at a time helped."),
    ("patient2", 2, "I felt more hopeful after making a small plan."),
    ("patient2", 4, "I felt tired after a busy afternoon."),
    ("patient2", 3, "I enjoyed a relaxed evening at home."),
    ("patient3", 3, "I felt focused while working through my list."),
    ("patient3", 5, "I felt uneasy after an unexpected change."),
    ("patient3", 2, "I felt calmer after spending time outside."),
    ("patient8", 3, "I felt balanced between work and rest."),
    ("patient8", 4, "A crowded day left me feeling tense."),
    ("patient8", 2, "I felt cheerful after catching up with a friend."),
    ("patient21", 4, "I had trouble concentrating this morning."),
    ("patient21", 3, "Taking a short break helped me reset."),
    ("patient21", 2, "I felt at ease after finishing my plans."),
    ("patient28", 5, "I felt overwhelmed by several small tasks."),
    ("patient28", 3, "Breaking tasks up made them easier to manage."),
    ("patient28", 2, "I felt proud of the progress I made."),
    ("patient36", 3, "I felt steady while working through my routine."),
    ("patient36", 4, "I felt distracted for part of the day."),
    ("patient36", 2, "A quiet activity helped me unwind."),
    ("patient39", 4, "I felt nervous about an upcoming event."),
    ("patient39", 5, "I found it hard to relax this afternoon."),
    ("patient39", 3, "Talking with someone helped me feel supported."),
    ("patient43", 2, "I felt rested after a good night's sleep."),
    ("patient43", 3, "I felt a little low in the afternoon."),
    ("patient43", 2, "I made time for a hobby I enjoy."),
    ("patient52", 5, "I felt pressured by a change in plans."),
    ("patient52", 4, "I took a pause before responding."),
    ("patient52", 2, "I felt more settled by the evening."),
    ("patient63", 3, "I felt connected after talking with a friend."),
    ("patient63", 4, "I felt tense while waiting for an answer."),
    ("patient63", 2, "I enjoyed a calm start to the morning."),
    ("patient65", 4, "I had a demanding day and needed breaks."),
    ("patient65", 3, "I felt more relaxed after a short walk."),
    ("patient65", 2, "I felt positive about tomorrow."),
    ("patient66", 4, "I felt anxious about keeping up with plans."),
    ("patient66", 5, "I felt stretched by a busy week."),
    ("patient66", 3, "I felt more organised after prioritising tasks."),
    ("patient2", 5, "I felt under pressure to finish everything today."),
    ("patient2", 2, "I felt content after taking time to rest."),
    ("patient3", 2, "I felt refreshed after spending time outdoors."),
    ("patient3", 4, "I found it hard to keep up with my plans."),
    ("patient8", 3, "I felt comfortable with how the day went."),
    ("patient8", 2, "I felt relaxed while listening to music."),
    ("patient21", 5, "I felt worried about a difficult task."),
    ("patient21", 3, "I felt more confident after asking for help."),
    ("patient28", 2, "I enjoyed a quiet start to the day."),
    ("patient28", 4, "I felt frustrated by a small setback."),
    ("patient36", 4, "I felt unsettled by an unexpected change."),
    ("patient36", 2, "I felt peaceful after a gentle walk."),
    ("patient39", 3, "I felt more at ease after making a plan."),
    ("patient39", 4, "I needed a few breaks to get through the day."),
    ("patient43", 4, "I felt nervous before meeting someone new."),
    ("patient43", 2, "I enjoyed a calm moment before bed."),
    ("patient52", 3, "I handled a busy day one step at a time."),
    ("patient52", 5, "I felt discouraged when my plans changed."),
    ("patient63", 4, "I felt distracted during the afternoon."),
    ("patient63", 2, "I felt good after completing a personal task."),
    ("patient65", 2, "I felt hopeful about a plan for the weekend."),
    ("patient65", 4, "I had a tiring day and needed time to reset."),
    ("patient66", 3, "I felt grounded after taking a short break."),
    ("patient66", 2, "I felt cheerful after spending time with a friend."),
    ("patient1", 2, "I felt rested after a quiet morning."),
    ("patient1", 4, "I felt unsettled by a change in plans."),
    ("patient1", 3, "Taking a break helped me focus again."),
    ("patient1", 2, "I enjoyed a relaxing activity today."),
    ("patient4", 2, "I felt rested after a quiet morning."),
    ("patient4", 4, "I felt unsettled by a change in plans."),
    ("patient4", 3, "Taking a break helped me focus again."),
    ("patient4", 2, "I enjoyed a relaxing activity today."),
    ("patient5", 2, "I felt rested after a quiet morning."),
    ("patient5", 4, "I felt unsettled by a change in plans."),
    ("patient5", 3, "Taking a break helped me focus again."),
    ("patient5", 2, "I enjoyed a relaxing activity today."),
    ("patient6", 2, "I felt rested after a quiet morning."),
    ("patient6", 4, "I felt unsettled by a change in plans."),
    ("patient6", 3, "Taking a break helped me focus again."),
    ("patient6", 2, "I enjoyed a relaxing activity today."),
    ("patient7", 2, "I felt rested after a quiet morning."),
    ("patient7", 4, "I felt unsettled by a change in plans."),
    ("patient7", 3, "Taking a break helped me focus again."),
    ("patient7", 2, "I enjoyed a relaxing activity today."),
    ("patient9", 2, "I felt rested after a quiet morning."),
    ("patient9", 4, "I felt unsettled by a change in plans."),
    ("patient9", 3, "Taking a break helped me focus again."),
    ("patient9", 2, "I enjoyed a relaxing activity today."),
    ("patient10", 2, "I felt rested after a quiet morning."),
    ("patient10", 4, "I felt unsettled by a change in plans."),
    ("patient10", 3, "Taking a break helped me focus again."),
    ("patient10", 2, "I enjoyed a relaxing activity today."),
    ("patient11", 2, "I felt rested after a quiet morning."),
    ("patient11", 4, "I felt unsettled by a change in plans."),
    ("patient11", 3, "Taking a break helped me focus again."),
    ("patient11", 2, "I enjoyed a relaxing activity today."),
    ("patient12", 2, "I felt rested after a quiet morning."),
    ("patient12", 4, "I felt unsettled by a change in plans."),
    ("patient12", 3, "Taking a break helped me focus again."),
    ("patient12", 2, "I enjoyed a relaxing activity today."),
    ("patient13", 2, "I felt rested after a quiet morning."),
    ("patient13", 4, "I felt unsettled by a change in plans."),
    ("patient13", 3, "Taking a break helped me focus again."),
    ("patient13", 2, "I enjoyed a relaxing activity today."),
    ("patient14", 2, "I felt rested after a quiet morning."),
    ("patient14", 4, "I felt unsettled by a change in plans."),
    ("patient14", 3, "Taking a break helped me focus again."),
    ("patient14", 2, "I enjoyed a relaxing activity today."),
    ("patient15", 2, "I felt rested after a quiet morning."),
    ("patient15", 4, "I felt unsettled by a change in plans."),
    ("patient15", 3, "Taking a break helped me focus again."),
    ("patient15", 2, "I enjoyed a relaxing activity today."),
    ("patient16", 2, "I felt rested after a quiet morning."),
    ("patient16", 4, "I felt unsettled by a change in plans."),
    ("patient16", 3, "Taking a break helped me focus again."),
    ("patient16", 2, "I enjoyed a relaxing activity today."),
    ("patient17", 2, "I felt rested after a quiet morning."),
    ("patient17", 4, "I felt unsettled by a change in plans."),
    ("patient17", 3, "Taking a break helped me focus again."),
    ("patient17", 2, "I enjoyed a relaxing activity today."),
    ("patient18", 2, "I felt rested after a quiet morning."),
    ("patient18", 4, "I felt unsettled by a change in plans."),
    ("patient18", 3, "Taking a break helped me focus again."),
    ("patient18", 2, "I enjoyed a relaxing activity today."),
    ("patient19", 2, "I felt rested after a quiet morning."),
    ("patient19", 4, "I felt unsettled by a change in plans."),
    ("patient19", 3, "Taking a break helped me focus again."),
    ("patient19", 2, "I enjoyed a relaxing activity today."),
    ("patient20", 2, "I felt rested after a quiet morning."),
    ("patient20", 4, "I felt unsettled by a change in plans."),
    ("patient20", 3, "Taking a break helped me focus again."),
    ("patient20", 2, "I enjoyed a relaxing activity today."),
    ("patient22", 2, "I felt rested after a quiet morning."),
    ("patient22", 4, "I felt unsettled by a change in plans."),
    ("patient22", 3, "Taking a break helped me focus again."),
    ("patient22", 2, "I enjoyed a relaxing activity today."),
    ("patient23", 2, "I felt rested after a quiet morning."),
    ("patient23", 4, "I felt unsettled by a change in plans."),
    ("patient23", 3, "Taking a break helped me focus again."),
    ("patient23", 2, "I enjoyed a relaxing activity today."),
    ("patient24", 2, "I felt rested after a quiet morning."),
    ("patient24", 4, "I felt unsettled by a change in plans."),
    ("patient24", 3, "Taking a break helped me focus again."),
    ("patient24", 2, "I enjoyed a relaxing activity today."),
    ("patient25", 2, "I felt rested after a quiet morning."),
    ("patient25", 4, "I felt unsettled by a change in plans."),
    ("patient25", 3, "Taking a break helped me focus again."),
    ("patient25", 2, "I enjoyed a relaxing activity today."),
    ("patient26", 2, "I felt rested after a quiet morning."),
    ("patient26", 4, "I felt unsettled by a change in plans."),
    ("patient26", 3, "Taking a break helped me focus again."),
    ("patient26", 2, "I enjoyed a relaxing activity today."),
    ("patient27", 2, "I felt rested after a quiet morning."),
    ("patient27", 4, "I felt unsettled by a change in plans."),
    ("patient27", 3, "Taking a break helped me focus again."),
    ("patient27", 2, "I enjoyed a relaxing activity today."),
    ("patient29", 2, "I felt rested after a quiet morning."),
    ("patient29", 4, "I felt unsettled by a change in plans."),
    ("patient29", 3, "Taking a break helped me focus again."),
    ("patient29", 2, "I enjoyed a relaxing activity today."),
    ("patient30", 2, "I felt rested after a quiet morning."),
    ("patient30", 4, "I felt unsettled by a change in plans."),
    ("patient30", 3, "Taking a break helped me focus again."),
    ("patient30", 2, "I enjoyed a relaxing activity today."),
    ("patient31", 2, "I felt rested after a quiet morning."),
    ("patient31", 4, "I felt unsettled by a change in plans."),
    ("patient31", 3, "Taking a break helped me focus again."),
    ("patient31", 2, "I enjoyed a relaxing activity today."),
    ("patient32", 2, "I felt rested after a quiet morning."),
    ("patient32", 4, "I felt unsettled by a change in plans."),
    ("patient32", 3, "Taking a break helped me focus again."),
    ("patient32", 2, "I enjoyed a relaxing activity today."),
    ("patient33", 2, "I felt rested after a quiet morning."),
    ("patient33", 4, "I felt unsettled by a change in plans."),
    ("patient33", 3, "Taking a break helped me focus again."),
    ("patient33", 2, "I enjoyed a relaxing activity today."),
    ("patient34", 2, "I felt rested after a quiet morning."),
    ("patient34", 4, "I felt unsettled by a change in plans."),
    ("patient34", 3, "Taking a break helped me focus again."),
    ("patient34", 2, "I enjoyed a relaxing activity today."),
    ("patient35", 2, "I felt rested after a quiet morning."),
    ("patient35", 4, "I felt unsettled by a change in plans."),
    ("patient35", 3, "Taking a break helped me focus again."),
    ("patient35", 2, "I enjoyed a relaxing activity today."),
    ("patient37", 2, "I felt rested after a quiet morning."),
    ("patient37", 4, "I felt unsettled by a change in plans."),
    ("patient37", 3, "Taking a break helped me focus again."),
    ("patient37", 2, "I enjoyed a relaxing activity today."),
    ("patient38", 2, "I felt rested after a quiet morning."),
    ("patient38", 4, "I felt unsettled by a change in plans."),
    ("patient38", 3, "Taking a break helped me focus again."),
    ("patient38", 2, "I enjoyed a relaxing activity today."),
    ("patient40", 2, "I felt rested after a quiet morning."),
    ("patient40", 4, "I felt unsettled by a change in plans."),
    ("patient40", 3, "Taking a break helped me focus again."),
    ("patient40", 2, "I enjoyed a relaxing activity today."),
    ("patient41", 2, "I felt rested after a quiet morning."),
    ("patient41", 4, "I felt unsettled by a change in plans."),
    ("patient41", 3, "Taking a break helped me focus again."),
    ("patient41", 2, "I enjoyed a relaxing activity today."),
    ("patient44", 2, "I felt rested after a quiet morning."),
    ("patient44", 4, "I felt unsettled by a change in plans."),
    ("patient44", 3, "Taking a break helped me focus again."),
    ("patient44", 2, "I enjoyed a relaxing activity today."),
    ("patient45", 2, "I felt rested after a quiet morning."),
    ("patient45", 4, "I felt unsettled by a change in plans."),
    ("patient45", 3, "Taking a break helped me focus again."),
    ("patient45", 2, "I enjoyed a relaxing activity today."),
    ("patient46", 2, "I felt rested after a quiet morning."),
    ("patient46", 4, "I felt unsettled by a change in plans."),
    ("patient46", 3, "Taking a break helped me focus again."),
    ("patient46", 2, "I enjoyed a relaxing activity today."),
    ("patient47", 2, "I felt rested after a quiet morning."),
    ("patient47", 4, "I felt unsettled by a change in plans."),
    ("patient47", 3, "Taking a break helped me focus again."),
    ("patient47", 2, "I enjoyed a relaxing activity today."),
    ("patient48", 2, "I felt rested after a quiet morning."),
    ("patient48", 4, "I felt unsettled by a change in plans."),
    ("patient48", 3, "Taking a break helped me focus again."),
    ("patient48", 2, "I enjoyed a relaxing activity today."),
    ("patient49", 2, "I felt rested after a quiet morning."),
    ("patient49", 4, "I felt unsettled by a change in plans."),
    ("patient49", 3, "Taking a break helped me focus again."),
    ("patient49", 2, "I enjoyed a relaxing activity today."),
    ("patient50", 2, "I felt rested after a quiet morning."),
    ("patient50", 4, "I felt unsettled by a change in plans."),
    ("patient50", 3, "Taking a break helped me focus again."),
    ("patient50", 2, "I enjoyed a relaxing activity today."),
    ("patient51", 2, "I felt rested after a quiet morning."),
    ("patient51", 4, "I felt unsettled by a change in plans."),
    ("patient51", 3, "Taking a break helped me focus again."),
    ("patient51", 2, "I enjoyed a relaxing activity today."),
    ("patient53", 2, "I felt rested after a quiet morning."),
    ("patient53", 4, "I felt unsettled by a change in plans."),
    ("patient53", 3, "Taking a break helped me focus again."),
    ("patient53", 2, "I enjoyed a relaxing activity today."),
    ("patient54", 2, "I felt rested after a quiet morning."),
    ("patient54", 4, "I felt unsettled by a change in plans."),
    ("patient54", 3, "Taking a break helped me focus again."),
    ("patient54", 2, "I enjoyed a relaxing activity today."),
    ("patient55", 2, "I felt rested after a quiet morning."),
    ("patient55", 4, "I felt unsettled by a change in plans."),
    ("patient55", 3, "Taking a break helped me focus again."),
    ("patient55", 2, "I enjoyed a relaxing activity today."),
    ("patient56", 2, "I felt rested after a quiet morning."),
    ("patient56", 4, "I felt unsettled by a change in plans."),
    ("patient56", 3, "Taking a break helped me focus again."),
    ("patient56", 2, "I enjoyed a relaxing activity today."),
    ("patient57", 2, "I felt rested after a quiet morning."),
    ("patient57", 4, "I felt unsettled by a change in plans."),
    ("patient57", 3, "Taking a break helped me focus again."),
    ("patient57", 2, "I enjoyed a relaxing activity today."),
    ("patient58", 2, "I felt rested after a quiet morning."),
    ("patient58", 4, "I felt unsettled by a change in plans."),
    ("patient58", 3, "Taking a break helped me focus again."),
    ("patient58", 2, "I enjoyed a relaxing activity today."),
    ("patient59", 2, "I felt rested after a quiet morning."),
    ("patient59", 4, "I felt unsettled by a change in plans."),
    ("patient59", 3, "Taking a break helped me focus again."),
    ("patient59", 2, "I enjoyed a relaxing activity today."),
    ("patient60", 2, "I felt rested after a quiet morning."),
    ("patient60", 4, "I felt unsettled by a change in plans."),
    ("patient60", 3, "Taking a break helped me focus again."),
    ("patient60", 2, "I enjoyed a relaxing activity today."),
    ("patient62", 2, "I felt rested after a quiet morning."),
    ("patient62", 4, "I felt unsettled by a change in plans."),
    ("patient62", 3, "Taking a break helped me focus again."),
    ("patient62", 2, "I enjoyed a relaxing activity today."),
    ("patient64", 2, "I felt rested after a quiet morning."),
    ("patient64", 4, "I felt unsettled by a change in plans."),
    ("patient64", 3, "Taking a break helped me focus again."),
    ("patient64", 2, "I enjoyed a relaxing activity today."),
    ("patient67", 2, "I felt rested after a quiet morning."),
    ("patient67", 4, "I felt unsettled by a change in plans."),
    ("patient67", 3, "Taking a break helped me focus again."),
    ("patient67", 2, "I enjoyed a relaxing activity today."),
    ("patient68", 2, "I felt rested after a quiet morning."),
    ("patient68", 4, "I felt unsettled by a change in plans."),
    ("patient68", 3, "Taking a break helped me focus again."),
    ("patient68", 2, "I enjoyed a relaxing activity today."),
    ("patient69", 2, "I felt rested after a quiet morning."),
    ("patient69", 4, "I felt unsettled by a change in plans."),
    ("patient69", 3, "Taking a break helped me focus again."),
    ("patient69", 2, "I enjoyed a relaxing activity today."),
    ("patient70", 2, "I felt rested after a quiet morning."),
    ("patient70", 4, "I felt unsettled by a change in plans."),
    ("patient70", 3, "Taking a break helped me focus again."),
    ("patient70", 2, "I enjoyed a relaxing activity today."),
    ("patient3", 4, "I felt a little tired after my errands."),
    ("patient3", 3, "Taking the day slowly helped me feel steady."),
    ("patient3", 2, "I enjoyed time with a familiar hobby."),
    ("patient3", 3, "I felt relaxed after a calm evening."),
    ("patient4", 4, "I felt a little tired after my errands."),
    ("patient4", 3, "Taking the day slowly helped me feel steady."),
    ("patient4", 2, "I enjoyed time with a familiar hobby."),
    ("patient4", 3, "I felt relaxed after a calm evening."),
    ("patient14", 4, "I felt a little tired after my errands."),
    ("patient14", 3, "Taking the day slowly helped me feel steady."),
    ("patient14", 2, "I enjoyed time with a familiar hobby."),
    ("patient14", 3, "I felt relaxed after a calm evening."),
    ("patient15", 4, "I felt a little tired after my errands."),
    ("patient15", 3, "Taking the day slowly helped me feel steady."),
    ("patient15", 2, "I enjoyed time with a familiar hobby."),
    ("patient15", 3, "I felt relaxed after a calm evening."),
    ("patient25", 4, "I felt a little tired after my errands."),
    ("patient25", 3, "Taking the day slowly helped me feel steady."),
    ("patient25", 2, "I enjoyed time with a familiar hobby."),
    ("patient25", 3, "I felt relaxed after a calm evening."),
    ("patient26", 4, "I felt a little tired after my errands."),
    ("patient26", 3, "Taking the day slowly helped me feel steady."),
    ("patient26", 2, "I enjoyed time with a familiar hobby."),
    ("patient26", 3, "I felt relaxed after a calm evening."),
    ("patient36", 4, "I felt a little tired after my errands."),
    ("patient36", 3, "Taking the day slowly helped me feel steady."),
    ("patient36", 2, "I enjoyed time with a familiar hobby."),
    ("patient36", 3, "I felt relaxed after a calm evening."),
    ("patient37", 4, "I felt a little tired after my errands."),
    ("patient37", 3, "Taking the day slowly helped me feel steady."),
    ("patient37", 2, "I enjoyed time with a familiar hobby."),
    ("patient37", 3, "I felt relaxed after a calm evening."),
    ("patient47", 4, "I felt a little tired after my errands."),
    ("patient47", 3, "Taking the day slowly helped me feel steady."),
    ("patient47", 2, "I enjoyed time with a familiar hobby."),
    ("patient47", 3, "I felt relaxed after a calm evening."),
    ("patient48", 4, "I felt a little tired after my errands."),
    ("patient48", 3, "Taking the day slowly helped me feel steady."),
    ("patient48", 2, "I enjoyed time with a familiar hobby."),
    ("patient48", 3, "I felt relaxed after a calm evening."),
    ("patient58", 4, "I felt a little tired after my errands."),
    ("patient58", 3, "Taking the day slowly helped me feel steady."),
    ("patient58", 2, "I enjoyed time with a familiar hobby."),
    ("patient58", 3, "I felt relaxed after a calm evening."),
    ("patient59", 4, "I felt a little tired after my errands."),
    ("patient59", 3, "Taking the day slowly helped me feel steady."),
    ("patient59", 2, "I enjoyed time with a familiar hobby."),
    ("patient59", 3, "I felt relaxed after a calm evening."),
    ("patient69", 4, "I felt a little tired after my errands."),
    ("patient69", 3, "Taking the day slowly helped me feel steady."),
    ("patient69", 2, "I enjoyed time with a familiar hobby."),
    ("patient69", 3, "I felt relaxed after a calm evening."),
    ("patient70", 4, "I felt a little tired after my errands."),
    ("patient70", 3, "Taking the day slowly helped me feel steady."),
    ("patient70", 2, "I enjoyed time with a familiar hobby."),
    ("patient70", 3, "I felt relaxed after a calm evening."),
]

# The admin report hides a day when fewer than 3 patients in a group wrote an entry.
# These 12 patients each write one entry on every one of the last 7 days, so every
# gender group and every age band always has 3 patients on every day.
# 3 patients per gender: male, female, non binary, prefer not to say.
# 3 patients per age band: 18 to 24, 25 to 34, 35 to 49, 50 and over.
DAILY_ENTRY_PATIENTS = [
    "patient1", "patient4", "patient5",
    "patient12", "patient13", "patient15",
    "patient3", "patient8", "patient21",
    "patient20", "patient50", "patient61",
]
# One comment for each of the last 7 days, oldest first. Each is different, so the
# check for an existing entry does not skip any day.
DAILY_ENTRY_COMMENTS = [
    "I started the week with a short walk.",
    "I had a steady day with a few small tasks.",
    "I felt a little tired but kept to my routine.",
    "I spoke with someone I trust today.",
    "I took some time to rest this evening.",
    "I felt calmer after tidying my space.",
    "I made a simple plan for tomorrow.",
]
DAILY_ENTRY_SCORES = [3, 2, 4, 3, 2, 3, 4]

SAMPLE_JOURNAL_ENTRIES = [
    ("patient1", "I took a break outside today and noticed that it helped me reset."),
    ("patient2", "Writing down one thing I handled well today made the evening feel easier."),
    ("patient1", "I've been having thoughts of suicide and would like help staying safe."),
    ("patient61", "I don't want to live, and I need help to stay safe."),
    ("patient62", "I have been thinking about self-harm and would like support."),
    ("patient10", "I feel like a burden and I keep thinking everyone is better off without me."),
    ("patient20", "Tonight I wanted to hurt myself and I did not know who to tell."),
    ("patient63", "I can't go on like this and I am scared of what I might do."),
    ("patient64", "I keep thinking about suicide and I do not have anyone to talk to."),
    ("patient3", "I wanted to hurt myself last night, and I called my sister afterwards."),
    ("patient4", "I kept thinking I want to disappear, but I spoke to my MHWP about it."),
]

# Age in hours of each risk alert, keyed by the journal entry that triggers it.
# Patients with an MHWP (patient1, patient10, patient20) have open alerts older
# than the 24 hour limit, so they show as overdue. Patients without an MHWP
# (patient61 to patient64) have their alerts in the admin queue, so they show as
# unallocated. patient3 and patient4 have an MHWP and their alerts are resolved.
SAMPLE_ALERT_AGE_HOURS = {
    "I've been having thoughts of suicide and would like help staying safe.": 30,       # patient1, overdue
    "I don't want to live, and I need help to stay safe.": 52,                          # patient61, unallocated
    "I feel like a burden and I keep thinking everyone is better off without me.": 77,  # patient10, overdue
    "Tonight I wanted to hurt myself and I did not know who to tell.": 125,             # patient20, overdue
    "I have been thinking about self-harm and would like support.": 2,                  # patient62, unallocated
    "I can't go on like this and I am scared of what I might do.": 9,                   # patient63, unallocated
    "I keep thinking about suicide and I do not have anyone to talk to.": 30,           # patient64, unallocated
    "I wanted to hurt myself last night, and I called my sister afterwards.": 50,       # patient3, resolved
    "I kept thinking I want to disappear, but I spoke to my MHWP about it.": 100,       # patient4, resolved
}

# Resolved alerts: hours from creation to resolution, and the resolution note.
# The MHWP opened each one an hour after it was created.
SAMPLE_ALERT_RESOLVED = {
    "I wanted to hurt myself last night, and I called my sister afterwards.": (
        5, "Called the patient the same day. Safety plan reviewed together."
    ),
    "I kept thinking I want to disappear, but I spoke to my MHWP about it.": (
        9, "Spoke to the patient at the next session. No immediate risk."
    ),
}

# Hours ago that the assigned MHWP first opened the alert. Alerts not listed here
# have no first view, so the admin screen shows them as not seen.
SAMPLE_ALERT_SEEN_HOURS_AGO = {
    "I've been having thoughts of suicide and would like help staying safe.": 20,   # patient1
}

# Fictional journal history for every sample patient. Thirty entries each also
# provide three pages of results with the journal list's default page size.
JOURNAL_ENTRY_TEXTS = [
    "I woke up feeling tense about the day ahead. Writing a short list of priorities helped me decide where to start instead of trying to do everything at once.",
    "The morning was quiet and I managed to have breakfast before checking my phone. It felt good to begin the day without rushing.",
    "I found it difficult to concentrate during a lecture today. I took a break afterwards and returned to my notes in smaller sections.",
    "I went for a walk in the park after lunch. I noticed the cold air, the sound of traffic and the leaves on the path. Paying attention to those details helped me feel more present.",
    "A friend asked how I was doing and I gave a more honest answer than usual. I felt nervous at first, but the conversation was kinder than I expected.",
    "I slept badly and felt tired throughout the morning. I kept my plans simple and tried to avoid judging the whole day by how it started.",
    "Today I cooked a meal instead of skipping dinner. The kitchen was messy afterwards, but I was pleased that I had made time to look after myself.",
    "I worried about an upcoming deadline for much of the afternoon. Breaking the work into one small task made it easier to begin, even though the worry did not disappear completely.",
    "I spent some time listening to music with my phone on silent. It was a welcome pause from messages and reminders.",
    "I cancelled a social plan because I felt overwhelmed. I would like to talk about how to recognise when I need rest and when I am avoiding something that matters to me.",
    "I tried a breathing exercise before leaving home. I still felt anxious on the journey, but I managed to arrive and stay for the activity.",
    "The day felt fairly ordinary. I did some laundry, answered a message and watched a programme in the evening. I want to remember that an ordinary day can still be a useful day.",
    "I compared my progress with other people's and ended up feeling discouraged. Later I wrote down two things I have improved at since last month.",
    "I had a disagreement with someone close to me. I stepped away for a while before replying, which helped me explain what had upset me more calmly.",
    "I finished a task that I had been putting off. It took less time than I expected, and I felt relieved once it was done.",
    "I noticed my shoulders were tense while I was working. Standing up, stretching and getting a drink helped me feel more comfortable.",
    "I felt lonely this evening, so I sent a message to a friend rather than waiting for someone to contact me. We arranged a short call for tomorrow.",
    "I enjoyed reading a few pages of a book before bed. I did not finish the chapter, but I liked having something quiet to focus on.",
    "Travelling on a busy bus made me anxious today. I used the grounding exercise we discussed and noticed that I stayed on until my stop.",
    "I was frustrated that my energy was lower than yesterday. I changed my plans and completed one essential task rather than abandoning the whole list.",
    "I spent time outdoors with someone I trust. We talked about everyday things, and I appreciated having company without feeling that I needed to explain everything.",
    "I checked my messages repeatedly while trying to work. Tomorrow I would like to try leaving my phone across the room for one short study session.",
    "I felt proud after asking for clarification instead of pretending I understood. It made the task less confusing and reminded me that asking questions is allowed.",
    "I had a difficult afternoon and became tearful without knowing exactly why. After resting for a while, I wrote down what had happened earlier in the day to discuss at my next appointment.",
    "I made a small plan for the weekend that includes both rest and one activity outside the house. Keeping it realistic feels more helpful than making a very full schedule.",
    "I noticed that missing lunch affected my concentration and patience. I want to mention the connection between meals, energy and mood at my next session.",
    "I was nervous before a group activity, but I stayed for the first half hour. I spoke to one person and felt pleased that I had given it a try.",
    "Morning reflection:\nI felt unsettled when I woke up and was unsure what I needed.\n\nEvening reflection:\nA short walk and a conversation helped. I am still tired, but the day felt more manageable by the end.",
    "Things I want to discuss at my next appointment:\n- Finding a steadier sleep routine.\n- Managing worry before deadlines.\n- Making time for friends without overloading my week.",
    "Looking back over recent entries, I can see a mixture of easier and harder days. Small routines have been useful, although they have not made every day easy. I would like to talk about which changes feel sustainable and what to try when my usual routine is interrupted.",
]

SAMPLE_JOURNAL_ENTRIES.extend(
    (username, content)
    for username, _, _ in SAMPLE_PATIENT_PROFILES
    for content in JOURNAL_ENTRY_TEXTS
)

SAMPLE_PATIENT_NOTES = [
    ("patient1", "mhwp1", "Discussed grounding techniques and agreed to review them next session."),
    ("patient2", "mhwp2", "Patient identified taking regular breaks as a helpful coping strategy."),
]

# The first three, and the 12 at the end, are past history (all within the 30 days before 30 Nov 2026,
# so the admin report has completed and cancelled appointments to count). The rest are upcoming.
# "confirmed" = booked and accepted by the MHWP, "requested" = waiting for the MHWP,
# "cancelled" = called off. A confirmed appointment in the past counts as completed.
SAMPLE_APPOINTMENTS = [
    ("patient1", "mhwp1", "2026-11-12T10:00:00", "confirmed", "2026-11-10T11:00:00"),
    ("patient1", "mhwp1", "2026-11-13T14:00:00", "requested", "2026-11-10T11:00:00"),
    ("patient2", "mhwp2", "2026-11-13T11:00:00", "confirmed", "2026-11-10T11:00:00"),
    ("patient3", "mhwp3", "2026-11-23T09:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient4", "mhwp4", "2026-11-23T10:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient5", "mhwp5", "2026-11-23T11:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient6", "mhwp6", "2026-11-23T13:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient7", "mhwp7", "2026-11-23T14:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient8", "mhwp8", "2026-11-23T15:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient9", "mhwp9", "2026-11-24T09:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient10", "mhwp10", "2026-11-24T10:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient11", "mhwp11", "2026-11-24T11:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient12", "mhwp12", "2026-11-24T13:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient13", "mhwp13", "2026-11-24T14:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient14", "mhwp14", "2026-11-24T15:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient15", "mhwp15", "2026-11-25T09:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient16", "mhwp16", "2026-11-25T10:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient17", "mhwp17", "2026-11-25T11:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient18", "mhwp18", "2026-11-25T13:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient19", "mhwp19", "2026-11-25T14:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient20", "mhwp20", "2026-11-25T15:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient21", "mhwp21", "2026-11-26T09:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient22", "mhwp22", "2026-11-26T10:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient23", "mhwp23", "2026-11-26T11:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient24", "mhwp24", "2026-11-26T13:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient25", "mhwp25", "2026-11-26T14:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient26", "mhwp26", "2026-11-26T15:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient27", "mhwp27", "2026-11-27T09:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient28", "mhwp28", "2026-11-27T10:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient29", "mhwp29", "2026-11-27T11:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient30", "mhwp30", "2026-11-27T13:00:00", "requested", "2026-11-20T09:00:00"),
    ("patient31", "mhwp3", "2026-11-27T14:00:00", "confirmed", "2026-11-20T09:00:00"),
    ("patient32", "mhwp4", "2026-11-27T15:00:00", "requested", "2026-11-20T09:00:00"),
    # past history: 8 confirmed (completed)
    ("patient3", "mhwp3", "2026-11-04T10:00:00", "confirmed", "2026-11-02T10:00:00"),
    ("patient4", "mhwp4", "2026-11-05T11:00:00", "confirmed", "2026-11-03T10:00:00"),
    ("patient5", "mhwp5", "2026-11-06T14:00:00", "confirmed", "2026-11-03T10:00:00"),
    ("patient6", "mhwp6", "2026-11-09T09:00:00", "confirmed", "2026-11-05T10:00:00"),
    ("patient7", "mhwp7", "2026-11-10T13:00:00", "confirmed", "2026-11-06T10:00:00"),
    ("patient8", "mhwp8", "2026-11-16T15:00:00", "confirmed", "2026-11-12T10:00:00"),
    ("patient9", "mhwp9", "2026-11-17T10:00:00", "confirmed", "2026-11-13T10:00:00"),
    ("patient10", "mhwp10", "2026-11-18T14:00:00", "confirmed", "2026-11-13T10:00:00"),
    # past history: 4 cancelled
    ("patient11", "mhwp11", "2026-11-05T09:00:00", "cancelled", "2026-11-02T10:00:00"),
    ("patient12", "mhwp12", "2026-11-11T11:00:00", "cancelled", "2026-11-06T10:00:00"),
    ("patient13", "mhwp13", "2026-11-17T13:00:00", "cancelled", "2026-11-12T10:00:00"),
    ("patient14", "mhwp14", "2026-11-19T15:00:00", "cancelled", "2026-11-13T10:00:00"),
]


def upcoming_sample_appointments(now):
    workdays = []
    day = now.date()
    while len(workdays) < 3:
        day += timedelta(days=1)
        if day.weekday() < 5:
            workdays.append(day)

    first, second, third = workdays
    slots = [
        ("patient1", "mhwp1", first, 10, "requested"),
        ("patient2", "mhwp2", first, 11, "confirmed"),
        ("patient1", "mhwp1", second, 14, "confirmed"),
        ("patient2", "mhwp2", second, 9, "requested"),
        ("patient1", "mhwp1", third, 11, "requested"),
        ("patient2", "mhwp2", third, 15, "confirmed"),
        # bookings for more MHWPs, so the admin workload report has varied numbers
        ("patient3", "mhwp3", first, 9, "confirmed"),
        ("patient4", "mhwp4", first, 13, "requested"),
        ("patient5", "mhwp5", first, 15, "confirmed"),
        ("patient6", "mhwp6", second, 10, "requested"),
        ("patient7", "mhwp7", second, 11, "confirmed"),
        ("patient8", "mhwp8", second, 13, "confirmed"),
        ("patient9", "mhwp9", third, 9, "requested"),
        ("patient10", "mhwp10", third, 10, "confirmed"),
        ("patient11", "mhwp11", third, 14, "requested"),
        ("patient12", "mhwp12", first, 14, "requested"),
        ("patient13", "mhwp13", second, 15, "confirmed"),
        ("patient14", "mhwp14", third, 13, "confirmed"),
    ]
    created_at = now.isoformat(timespec="seconds")
    return [
        (patient, practitioner, datetime.combine(day, time(hour)).isoformat(timespec="seconds"), status, created_at)
        for patient, practitioner, day, hour, status in slots
    ]


def seed_sample_data():
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executemany(
            """
            INSERT OR IGNORE INTO users
                (username, password, name, email, gender, date_of_birth, role, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            SAMPLE_USERS,
        )

        user_ids = {
            username: connection.execute(
                "SELECT user_id FROM users WHERE username = ?", (username,)
            ).fetchone()[0]
            for username, _, _, _, _, _, role, _ in SAMPLE_USERS
            if role != "admin"
        }

        connection.executemany(
            """
            UPDATE users
            SET account_status = 'disabled', disabled_at = ?
            WHERE username = ? AND account_status = 'active'
            """,
            [(disabled_at, username) for username, disabled_at in SAMPLE_DISABLED_USERS],
        )

        connection.executemany(
            """
            INSERT OR IGNORE INTO patient_profiles
                (patient_id, emergency_contact_email, assigned_practitioner_id)
            VALUES (?, ?, ?)
            """,
            [
                (
                    user_ids[patient],
                    emergency_email,
                    user_ids[practitioner] if practitioner is not None else None,
                )
                for patient, emergency_email, practitioner in SAMPLE_PATIENT_PROFILES
            ],
        )

        condition_ids = {
            name: condition_id
            for condition_id, name in connection.execute(
                "SELECT condition_id, name FROM conditions"
            )
        }
        connection.executemany(
            """
            INSERT OR IGNORE INTO patient_conditions
                (patient_id, condition_id, practitioner_id)
            VALUES (?, ?, ?)
            """,
            [
                (user_ids[patient], condition_ids[condition], user_ids[practitioner])
                for patient, condition, practitioner in SAMPLE_PATIENT_CONDITIONS
            ],
        )

        mood_end_date = datetime.now()
        mood_start_date = mood_end_date - timedelta(weeks=4)  # 2 weeks vs 2 weeks in the admin report
        for username, score, comment in SAMPLE_MOOD_ENTRIES:
            patient_id = user_ids[username]
            exists = connection.execute(
                """
                SELECT 1 FROM mood_entries
                WHERE patient_id = ? AND comment = ?
                """,
                (patient_id, comment),
            ).fetchone()
            if not exists:
                created_at = random_datetime(
                    start_date=mood_start_date,
                    end_date=mood_end_date,
                ).isoformat(timespec="seconds")
                connection.execute(
                    """
                    INSERT INTO mood_entries (patient_id, score, comment, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (patient_id, score, comment, created_at),
                )

        # One entry per patient on each of the last 7 days (see DAILY_ENTRY_PATIENTS)
        now = datetime.now()
        for index, username in enumerate(DAILY_ENTRY_PATIENTS):
            patient_id = user_ids[username]
            for position, comment in enumerate(DAILY_ENTRY_COMMENTS):
                days_ago = len(DAILY_ENTRY_COMMENTS) - 1 - position
                day = now.date() - timedelta(days=days_ago)
                day_start = datetime.combine(day, time(0, 0))
                day_end = min(day_start + timedelta(hours=23, minutes=59), now)
                exists = connection.execute(
                    """
                    SELECT 1 FROM mood_entries
                    WHERE patient_id = ? AND comment = ?
                    """,
                    (patient_id, comment),
                ).fetchone()
                if not exists:
                    connection.execute(
                        """
                        INSERT INTO mood_entries (patient_id, score, comment, created_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            patient_id,
                            DAILY_ENTRY_SCORES[(position + index) % len(DAILY_ENTRY_SCORES)],
                            comment,
                            random_datetime(day_start, day_end).isoformat(timespec="seconds"),
                        ),
                    )

        for username, content in SAMPLE_JOURNAL_ENTRIES:
            patient_id = user_ids[username]
            journal_entry = connection.execute(
                """
                SELECT journal_entry_id FROM journal_entries
                WHERE patient_id = ? AND content = ?
                """,
                (patient_id, content),
            ).fetchone()
            if journal_entry is None:
                cursor = connection.execute(
                    """
                    INSERT INTO journal_entries (patient_id, content, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (
                        patient_id,
                        content,
                        random_datetime(mood_start_date, mood_end_date).isoformat(
                            timespec="seconds"
                        ),
                    ),
                )
                journal_entry_id = cursor.lastrowid
            else:
                journal_entry_id = journal_entry[0]

            if contains_suicide_warning_language(content):
                alert_exists = connection.execute(
                    """
                    SELECT 1 FROM suicide_warning_alerts
                    WHERE journal_entry_id = ?
                    """,
                    (journal_entry_id,),
                ).fetchone()
                if not alert_exists:
                    create_suicide_warning_alert(
                        connection,
                        patient_id,
                        journal_entry_id=journal_entry_id,
                    )

                if content in SAMPLE_ALERT_AGE_HOURS:
                    aged_at = (
                        datetime.now() - timedelta(hours=SAMPLE_ALERT_AGE_HOURS[content])
                    ).isoformat(timespec="seconds")
                    connection.execute(
                        "UPDATE journal_entries SET created_at = ? WHERE journal_entry_id = ?",
                        (aged_at, journal_entry_id),
                    )
                    connection.execute(
                        """
                        UPDATE suicide_warning_alerts SET created_at = ?
                        WHERE journal_entry_id = ? AND status = 'open'
                        """,
                        (aged_at, journal_entry_id),
                    )

                if content in SAMPLE_ALERT_RESOLVED:
                    hours_to_resolve, note = SAMPLE_ALERT_RESOLVED[content]
                    created_time = datetime.fromisoformat(aged_at)
                    connection.execute(
                        """
                        UPDATE suicide_warning_alerts
                        SET status = 'resolved',
                            resolution_note = ?,
                            resolved_at = ?,
                            resolved_by = recipient_practitioner_id,
                            acknowledged_at = ?,
                            acknowledged_by = recipient_practitioner_id
                        WHERE journal_entry_id = ?
                          AND status = 'open'
                          AND recipient_practitioner_id IS NOT NULL
                        """,
                        (
                            note,
                            (created_time + timedelta(hours=hours_to_resolve)).isoformat(
                                timespec="seconds"
                            ),
                            (created_time + timedelta(hours=1)).isoformat(
                                timespec="seconds"
                            ),
                            journal_entry_id,
                        ),
                    )

                # Seeded queue alerts count as already announced to the admins,
                # so the first admin action does not send a burst of emails.
                connection.execute(
                    """
                    UPDATE suicide_warning_alerts
                    SET admin_notified_at = created_at
                    WHERE journal_entry_id = ?
                      AND recipient_type = 'admin_queue'
                      AND admin_notified_at IS NULL
                    """,
                    (journal_entry_id,),
                )

                if content in SAMPLE_ALERT_SEEN_HOURS_AGO:
                    seen_at = (
                        datetime.now()
                        - timedelta(hours=SAMPLE_ALERT_SEEN_HOURS_AGO[content])
                    ).isoformat(timespec="seconds")
                    connection.execute(
                        """
                        UPDATE suicide_warning_alerts
                        SET acknowledged_at = ?,
                            acknowledged_by = recipient_practitioner_id
                        WHERE journal_entry_id = ?
                          AND status = 'open'
                          AND recipient_practitioner_id IS NOT NULL
                        """,
                        (seen_at, journal_entry_id),
                    )

        for username, practitioner, content in SAMPLE_PATIENT_NOTES:
            patient_id = user_ids[username]
            practitioner_id = user_ids[practitioner]
            exists = connection.execute(
                """
                SELECT 1 FROM patient_notes
                WHERE patient_id = ? AND content = ?
                """,
                (patient_id, content),
            ).fetchone()
            if not exists:
                connection.execute(
                    """
                    INSERT INTO patient_notes
                        (patient_id, practitioner_id, content, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (patient_id, practitioner_id, content, "2026-11-10T10:30:00"),
                )

        appointments = SAMPLE_APPOINTMENTS + upcoming_sample_appointments(datetime.now())
        for patient, practitioner, scheduled_time, status, created_at in appointments:
            exists = connection.execute(
                """
                SELECT 1 FROM appointments
                WHERE practitioner_id = ? AND datetime(scheduled_time) = datetime(?)
                  AND (patient_id = ? OR status != 'cancelled')
                """,
                (user_ids[practitioner], scheduled_time, user_ids[patient]),
            ).fetchone()
            if not exists:
                connection.execute(
                    """
                    INSERT INTO appointments
                        (patient_id, practitioner_id, scheduled_time, status, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        user_ids[patient],
                        user_ids[practitioner],
                        scheduled_time,
                        status,
                        created_at,
                    ),
                )

    print(f"Sample data is ready in {DATABASE_PATH}")
    print("Test logins: admin, mhwp1-mhwp30, patient1-patient70 (all passwords are blank).")


if __name__ == "__main__":
    seed_sample_data()
