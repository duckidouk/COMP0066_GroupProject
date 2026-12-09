import sqlite3
from datetime import datetime
from typing import Literal

from resource_search import recommend_automatic_resources
from suicide_warning import (
    contains_suicide_warning_language,
    create_suicide_warning_alert,
    send_admin_alert_emails,
)

EntryType = Literal["mood", "journal"]

MOOD_DESCRIPTORS = {
    1: "Excellent",
    2: "Very good",
    3: "Good",
    4: "Okay",
    5: "Low",
    6: "Very low",
}
MOOD_SCORE_OPTIONS = {"1", "2", "3", "4", "5", "6"}
MIN_ENTRY_LENGTH = 10
MIN_ENTRY_LETTERS = 5
ENTRY_CONTENT_ERROR_MESSAGE = (
    "\nPlease enter an entry with at least 10 characters, "
    "including at least 5 letters.\n"
)


def is_valid_entry_content(content: str) -> bool:
    return (
        len(content) >= MIN_ENTRY_LENGTH
        and sum(character.isalpha() for character in content) >= MIN_ENTRY_LETTERS
    )


def show_urgent_support_numbers(wait_for_return: bool = True) -> None:
    print(
        "\nUrgent mental health support (England)\n\n"
        "NHS 111: Call 111 and select the mental health option for urgent advice.\n"
        "999 or A&E: Call 999 or go to A&E if someone's life is at risk or "
        "you cannot keep yourself or someone else safe.\n"
        "Samaritans: Call 116 123 for free, confidential listening support.\n"
        "Childline (under 19): Call 0800 1111.\n"
    )
    if wait_for_return:
        input("\nPress Enter to return to the patient menu.")


def log_patient_entry(
    connection: sqlite3.Connection,
    patient_id: int,
    entry_type: EntryType,
) -> None:
    if entry_type not in ("mood", "journal"):
        raise ValueError("entry_type must be 'mood' or 'journal'")

    score = None
    if entry_type == "mood":
        print("\nDaily mood check-in")
        print("Choose the option that best describes your mood:\n")
        for mood_score, descriptor in MOOD_DESCRIPTORS.items():
            print(f"{mood_score}. {descriptor}")

        while True:
            score_input = input("Mood score (1-6): ").strip()
            if score_input in MOOD_SCORE_OPTIONS:
                score = int(score_input)
                break
            print("Please enter a number from 1 to 6.")

        while True:
            content = input("Enter a brief comment about your mood: ").strip()
            if is_valid_entry_content(content):
                break
            print(ENTRY_CONTENT_ERROR_MESSAGE)

    if entry_type == "journal":
        print("\nJournal entry")
        print("\nEnter 'b' to go back without saving.\n")
        while True:
            content = input("Write your entry: ").strip()
            if content.casefold() == "b":
                return
            if is_valid_entry_content(content):
                break
            print(ENTRY_CONTENT_ERROR_MESSAGE)

    created_at = datetime.now().isoformat(timespec="seconds")
    warning_detected = contains_suicide_warning_language(content)

    try:
        with connection:
            if entry_type == "mood":
                cursor = connection.execute(
                    """
                    INSERT INTO mood_entries (patient_id, score, comment, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (patient_id, score, content, created_at),
                )
                if warning_detected:
                    create_suicide_warning_alert(
                        connection,
                        patient_id,
                        mood_entry_id=cursor.lastrowid,
                    )
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO journal_entries (patient_id, content, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (patient_id, content, created_at),
                )
                if warning_detected:
                    create_suicide_warning_alert(
                        connection,
                        patient_id,
                        journal_entry_id=cursor.lastrowid,
                    )
    except sqlite3.Error:
        print(
            f"\nYour {entry_type} entry could not be saved due to a database error. "
            "Please try again."
        )
        return

    if warning_detected:
        try:
            send_admin_alert_emails(connection)
        except sqlite3.Error:
            pass

    if not warning_detected:
        try:
            recommendation_count = recommend_automatic_resources(
                connection, patient_id, content
            )
        except sqlite3.Error:
            print(
                f"\nYour {entry_type} entry was saved, but recommended resources "
                "could not be generated due to a database error."
            )
        else:
            if recommendation_count:
                print(
                    f"\n{recommendation_count} resource"
                    f"{'s' if recommendation_count != 1 else ''} were found that may be helpful. "
                    "See Recommended resources in your menu."
                )

    formatted_timestamp = datetime.fromisoformat(created_at).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    if entry_type == "mood":
        assert score is not None
        print(
            "\nYour mood entry has been saved.\n"
            f"\nMood score: {score} - {MOOD_DESCRIPTORS[score]}\n"
            f"Comment: {content}\n"
            f"Recorded at: {formatted_timestamp}\n"
        )
    else:
        print(
            "\nYour journal entry has been saved.\n"
            f'"{content}"\n'
            f"Recorded at: {formatted_timestamp}\n"
        )

    if warning_detected:
        print("If you're struggling with your mental health or having thoughts of harming yourself, support is available now.")
        show_urgent_support_numbers(wait_for_return=False)

    if entry_type == "mood":
        input("Press Enter to continue to the main menu.")
    else:
        input("\nPress Enter to return to the patient menu.")
