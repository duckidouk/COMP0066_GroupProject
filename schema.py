import sqlite3

SCHEMA_SQL = """

    CREATE TABLE IF NOT EXISTS users (
        user_id        INTEGER PRIMARY KEY,
        username       TEXT NOT NULL UNIQUE,
        password       TEXT NOT NULL DEFAULT '',
        name           TEXT NOT NULL,
        email          TEXT NOT NULL UNIQUE,
        gender         TEXT NOT NULL CHECK (
            gender IN ('male', 'female', 'non_binary', 'prefer_not_to_say')
        ),
        date_of_birth  TEXT NOT NULL CHECK (
            date_of_birth GLOB '????-??-??'
            AND date_of_birth NOT GLOB '*[^0-9-]*'
            AND date(date_of_birth, '+0 days') IS NOT NULL
            AND date(date_of_birth, '+0 days') = date_of_birth
        ),
        role           TEXT NOT NULL CHECK (role IN ('admin', 'practitioner', 'patient')),
        account_status TEXT NOT NULL DEFAULT 'active'
                    CHECK (account_status IN ('active', 'disabled')),
        created_at     TEXT NOT NULL,
        disabled_at    TEXT
    );

    CREATE TABLE IF NOT EXISTS patient_profiles (
        patient_id                INTEGER PRIMARY KEY
            REFERENCES users(user_id) ON DELETE CASCADE,
        emergency_contact_email   TEXT,
        assigned_practitioner_id  INTEGER
            REFERENCES users(user_id) ON DELETE SET NULL
    );

    CREATE TABLE IF NOT EXISTS mood_entries (
        mood_entry_id INTEGER PRIMARY KEY,
        patient_id    INTEGER NOT NULL
            REFERENCES users(user_id) ON DELETE CASCADE,
        score         INTEGER NOT NULL CHECK (score BETWEEN 1 AND 6),  -- 1 = best (green), 6 = worst (red)
        comment       TEXT,
        created_at    TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS journal_entries (
        journal_entry_id INTEGER PRIMARY KEY,
        patient_id       INTEGER NOT NULL
            REFERENCES users(user_id) ON DELETE CASCADE,
        content          TEXT NOT NULL,
        created_at       TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS suicide_warning_alerts (
        alert_id          INTEGER PRIMARY KEY,
        patient_id        INTEGER NOT NULL
            REFERENCES users(user_id) ON DELETE CASCADE,
        mood_entry_id     INTEGER UNIQUE
            REFERENCES mood_entries(mood_entry_id) ON DELETE CASCADE,
        journal_entry_id  INTEGER UNIQUE
            REFERENCES journal_entries(journal_entry_id) ON DELETE CASCADE,
        recipient_type    TEXT NOT NULL
            CHECK (recipient_type IN ('practitioner', 'admin_queue')),
        recipient_practitioner_id INTEGER
            REFERENCES users(user_id),
        status            TEXT NOT NULL DEFAULT 'open'
            CHECK (status IN ('open', 'resolved')),
        resolution_note   TEXT,
        created_at        TEXT NOT NULL,
        admin_action      TEXT
            CHECK (admin_action IN ('contacted', 'allocated')),
        admin_action_at   TEXT,
        acknowledged_at   TEXT,
        acknowledged_by   INTEGER
            REFERENCES users(user_id),
        resolved_at       TEXT,
        resolved_by       INTEGER
            REFERENCES users(user_id),
        admin_notified_at TEXT,
        CHECK (
            (mood_entry_id IS NOT NULL AND journal_entry_id IS NULL) OR
            (mood_entry_id IS NULL AND journal_entry_id IS NOT NULL)
        ),
        CHECK (
            (recipient_type = 'practitioner' AND recipient_practitioner_id IS NOT NULL) OR
            (recipient_type = 'admin_queue' AND recipient_practitioner_id IS NULL)
        )
    );

    CREATE TABLE IF NOT EXISTS appointments (
        appointment_id  INTEGER PRIMARY KEY,
        patient_id      INTEGER NOT NULL
            REFERENCES users(user_id) ON DELETE CASCADE,
        practitioner_id INTEGER NOT NULL
            REFERENCES users(user_id) ON DELETE CASCADE,
        scheduled_time  TEXT NOT NULL,
        status          TEXT NOT NULL DEFAULT 'requested'
                        CHECK (status IN ('requested', 'confirmed', 'cancelled')),
        created_at      TEXT NOT NULL
    );

    -- An MHWP cannot have two live bookings in the same slot.
    CREATE UNIQUE INDEX IF NOT EXISTS idx_no_double_booking
        ON appointments (practitioner_id, scheduled_time)
        WHERE status != 'cancelled';

    CREATE TABLE IF NOT EXISTS conditions (
        condition_id INTEGER PRIMARY KEY,
        name         TEXT NOT NULL UNIQUE,
        description  TEXT
    );

    INSERT INTO conditions (name, description)
    VALUES
        ('Mild depressive episode',
        'Usually involves two or three depressive symptoms.
        The person experiences distress but
        can generally continue most activities.'),

        ('Moderate depressive episode',
        'Usually involves at least four depressive symptoms,
        causing substantial difficulty with everyday activities.'),

        ('Severe depressive episode without psychotic symptoms',
        'Several intense depressive symptoms, commonly including low self-worth,
        guilt and physical symptoms; suicidal thoughts or actions may occur.'),

        ('Recurrent depressive disorder, unspecified',
        'No separate definition is provided for this subcode.
        The parent category, F33, describes repeated depressive episodes
        without a history of independent manic episodes.'),

        ('Social phobias',
        'Fear of other people’s scrutiny leads to avoiding social situations.
        Physical anxiety symptoms and panic attacks may occur.'),

        ('Generalized anxiety disorder',
        'Persistent, widespread anxiety that is not mainly tied to particular circumstances,
        often accompanied by nervousness, muscle tension and physical symptoms.'),

        ('Obsessive-compulsive disorder, unspecified',
        'No separate definition is provided for this subcode. The parent category,
        describes recurring intrusive thoughts or repetitive compulsive behaviours.'),

        ('Acute stress reaction',
        'A short-lived response to exceptional stress,
        potentially involving confusion, withdrawal,
        agitation and physical anxiety symptoms.'),

        ('Post-traumatic stress disorder',
        'A delayed or prolonged response to extremely threatening events,
        involving traumatic recollections,
        avoidance, emotional detachment and heightened alertness.'),

        ('Adjustment disorders',
        'Emotional distress during adaptation to significant life changes or stressful events,
        interfering with daily functioning.')

    ON CONFLICT(name) DO NOTHING;

    CREATE TABLE IF NOT EXISTS patient_conditions (
        patient_id      INTEGER NOT NULL
            REFERENCES users(user_id) ON DELETE CASCADE,
        condition_id    INTEGER NOT NULL
            REFERENCES conditions(condition_id),
        practitioner_id INTEGER
            REFERENCES users(user_id) ON DELETE SET NULL,
        PRIMARY KEY (patient_id, condition_id)
    );

    CREATE TABLE IF NOT EXISTS patient_notes (
        note_id         INTEGER PRIMARY KEY,
        patient_id      INTEGER NOT NULL
            REFERENCES users(user_id) ON DELETE CASCADE,
        practitioner_id INTEGER
            REFERENCES users(user_id) ON DELETE SET NULL,
        content         TEXT NOT NULL,
        created_at      TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS emotions (
        emotion_id  INTEGER PRIMARY KEY,
        name        TEXT NOT NULL UNIQUE,
        description TEXT
    );

    CREATE TABLE IF NOT EXISTS resources (
        resource_id INTEGER PRIMARY KEY,
        name        TEXT NOT NULL,
        url         TEXT NOT NULL UNIQUE
    );

    CREATE TABLE IF NOT EXISTS resource_emotions (
        resource_id INTEGER NOT NULL
            REFERENCES resources(resource_id) ON DELETE CASCADE,
        emotion_id  INTEGER NOT NULL
            REFERENCES emotions(emotion_id) ON DELETE CASCADE,
        PRIMARY KEY (resource_id, emotion_id)
    );

    -- Resources recommended by a practitioner or by automatic keyword matching.
    -- The same resource cannot be recommended to the same patient twice.
    CREATE TABLE IF NOT EXISTS prescribed_resources (
        prescription_id INTEGER PRIMARY KEY,
        patient_id      INTEGER NOT NULL
            REFERENCES users(user_id) ON DELETE CASCADE,
        resource_id     INTEGER NOT NULL
            REFERENCES resources(resource_id) ON DELETE CASCADE,
        practitioner_id INTEGER
            REFERENCES users(user_id) ON DELETE SET NULL,
        note            TEXT,
        prescribed_at   TEXT NOT NULL,
        source          TEXT NOT NULL
                        CHECK (source IN ('practitioner', 'automatic')),
        read_at         TEXT,
        UNIQUE (patient_id, resource_id)
    );

    CREATE TABLE IF NOT EXISTS emails (
        email_id    INTEGER PRIMARY KEY,
        to_user_id  INTEGER
            REFERENCES users(user_id) ON DELETE SET NULL,
        to_address  TEXT NOT NULL,
        subject     TEXT NOT NULL,
        body        TEXT NOT NULL,
        sent_at     TEXT NOT NULL
    );

"""

def initialize_schema(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(SCHEMA_SQL)


if __name__ == "__main__":
    with sqlite3.connect("therapy_link.db") as connection:
        initialize_schema(connection)
