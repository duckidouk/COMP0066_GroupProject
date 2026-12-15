import math
import os
import re
import shutil
import textwrap
from datetime import datetime

MAX_DATE_OF_BIRTH_AGE_YEARS = 200
MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 60


# Clear the terminal so each screen starts clean
def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def display_table(headers, rows):
    rows = [tuple(str(value) for value in row) for row in rows]
    minimum_widths = [len(header) for header in headers]
    preferred_widths = [
        max(
            len(header),
            max((len(row[index]) for row in rows), default=0),
        )
        for index, header in enumerate(headers)
    ]
    border_width = 3 * len(headers) + 1
    available_width = max(
        sum(minimum_widths),
        shutil.get_terminal_size((120, 24)).columns - border_width,
    )
    widths = minimum_widths[:]
    while sum(widths) < available_width:
        candidates = [
            index
            for index, width in enumerate(widths)
            if width < preferred_widths[index]
        ]
        if not candidates:
            break
        index = max(
            candidates,
            key=lambda candidate: preferred_widths[candidate] - widths[candidate],
        )
        widths[index] += 1

    def wrap_cell(value, width):
        lines = []
        for paragraph in value.splitlines() or [""]:
            wrapped = textwrap.wrap(
                paragraph,
                width=width,
                break_long_words=False,
                break_on_hyphens=False,
            )
            for line in wrapped or [""]:
                if len(line) > width:
                    lines.extend(
                        textwrap.wrap(
                            line,
                            width=width,
                            break_long_words=True,
                            break_on_hyphens=False,
                        )
                    )
                else:
                    lines.append(line)
        return lines

    def format_row(row):
        wrapped_cells = [
            wrap_cell(str(value), widths[index])
            for index, value in enumerate(row)
        ]
        row_height = max(map(len, wrapped_cells))
        for line_number in range(row_height):
            cells = [
                f" {wrapped[line_number] if line_number < len(wrapped) else '':<{widths[index]}} "
                for index, wrapped in enumerate(wrapped_cells)
            ]
            print("|" + "|".join(cells) + "|")

    border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
    print(border)
    format_row(headers)
    print(border)
    for row in rows:
        format_row(row)
    print(border)


def is_valid_email(email: str) -> bool:
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is not None


def normalize_name(name: str) -> str:
    return " ".join(name.split())


def is_valid_name(name: str) -> bool:
    if not isinstance(name, str):
        return False

    normalized_name = normalize_name(name)
    allowed_punctuation = " -'.’"
    return (
        MIN_NAME_LENGTH <= len(normalized_name) <= MAX_NAME_LENGTH
        and any(character.isalpha() for character in normalized_name)
        and all(
            character.isalpha() or character in allowed_punctuation
            for character in normalized_name
        )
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


def show_paged_list(
    load_items, screen_title, column_titles, make_row_text, open_item=None,
    item_name="item", back_to="the previous menu", search_columns=(1,),
    page_size=10, action_text="edit", search_hint="name or username",
):
    page = 1
    search = ""
    all_items = load_items()

    def apply_search():
        if not search:
            return all_items
        return [
            item for item in all_items
            if any(search in str(item[col] or "").lower() for col in search_columns)
        ]

    items = apply_search()
    clear_next = True

    while True:
        if clear_next:
            clear_screen()
        clear_next = True

        if not items:
            if search:
                print(f"No {item_name}s match '{search}'.")
                search = ""
                items = apply_search()
                page = 1
                clear_next = False
                continue
            print(f"No {item_name}s found.")
            return

        
        total_pages = math.ceil(len(items) / page_size)
        page = min(page, total_pages)

        start = (page - 1) * page_size
        page_items = items[start:start + page_size]

        print("\n================================")
        print(f"       {screen_title}")
        print("================================")
        print(f"Page {page} of {total_pages}")
        if search:
            print(f"Showing {len(items)} of {len(all_items)} for '{search}'")
        print()
        print(column_titles)
        print("-" * len(column_titles))

        for number, item in enumerate(page_items, start + 1):
            print(make_row_text(number, item))

        if open_item:
            print(f"\nType a row number to {action_text} a {item_name}")
        print("\nPages:   [N] next page    [P] previous page    or type 'page 3'")
        print(f"Search:  type 's riley' to search by {search_hint}")
        if search:
            print("Search:  [C] clear the search")
        print(f"Leave:   [B] back to {back_to}\n")

        choice = input(f"Enter a {item_name} number or a key: " if open_item else "Enter a key: ").strip().lower()

        if choice == "b":
            clear_screen()
            return

        elif choice == "n":
            if page < total_pages:
                page += 1
            else:
                print("You are already on the last page.")
                clear_next = False

        elif choice == "p":
            if page > 1:
                page -= 1
            else:
                print("You are already on the first page.")
                clear_next = False

        elif choice == "c" and search:
            search = ""
            items = apply_search()
            page = 1

        elif choice == "s" or choice.startswith("s "):
            text = choice[1:].strip()
            if text:
                search = text
                items = apply_search()
                page = 1
            else:
                print("Please enter some text to search for.")
                clear_next = False

        elif choice.startswith("page"):
            page_text = choice[4:].strip()
            if not page_text.isdigit():
                print("Please enter a valid key.")
                clear_next = False
            elif 1 <= int(page_text) <= total_pages:
                page = int(page_text)
            else:
                print(f"Please enter a page from 1 to {total_pages}.")
                clear_next = False

        elif choice.isdigit() and not open_item:
            print("Rows on this list cannot be opened.")
            clear_next = False

        elif choice.isdigit():
            number = int(choice)
            if start < number <= start + len(page_items):
                if open_item(items[number - 1]):
                    return
                all_items = load_items()
                items = apply_search()
            else:
                print("Please choose a number shown on this page.")
                clear_next = False

        else:
            if open_item:
                print(f"Please enter a {item_name} number or enter a valid key.")
            else:
                print("Please enter a valid key.")
            clear_next = False
