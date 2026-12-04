import os
import re
from datetime import datetime

MAX_DATE_OF_BIRTH_AGE_YEARS = 200


# Clear the terminal so each screen starts clean
def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def is_valid_email(email: str) -> bool:
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is not None


def is_valid_name(name: str) -> bool:
    allowed_punctuation = " -'.’"
    return (
        any(character.isalpha() for character in name)
        and all(character.isalpha() or character in allowed_punctuation for character in name)
    )


# Date of birth must be YYYY-MM-DD, a real date, not in the future, at most 200 years ago
def is_valid_date_of_birth(date_of_birth: str) -> bool:
    if not isinstance(date_of_birth, str) or re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}", date_of_birth
    ) is None:
        return False
    try:
        birth_date = datetime.strptime(date_of_birth, "%Y-%m-%d").date()
    except ValueError:
        return False

    today = datetime.now().date()
    earliest_year = today.year - MAX_DATE_OF_BIRTH_AGE_YEARS
    try:
        earliest_date = today.replace(year=earliest_year)
    except ValueError:
        earliest_date = today.replace(year=earliest_year, day=28)
    return earliest_date <= birth_date <= today
