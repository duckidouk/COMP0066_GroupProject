from datetime import datetime
import shutil
import textwrap


MAX_AUTOMATIC_RECOMMENDATIONS = 3
RESOURCE_PAGE_SIZE = 3


# Keyword search splits the input into words and scores every resource:
# a word in the resource name scores 3, in an emotion name 2, in an emotion description 1.
# Results are shown with the highest score first.

def get_emotions(connection):
    emotions = connection.execute("""
        SELECT emotion_id, name
        FROM emotions
        ORDER BY emotion_id ASC
""").fetchall()
    return emotions

def search_by_emotion(connection, emotion_id):
    result = connection.execute("""
        SELECT resources.name, resources.url
        FROM resources JOIN resource_emotions ON resources.resource_id = resource_emotions.resource_id
        WHERE resource_emotions.emotion_id = ?
        ORDER BY resources.name ASC   
""", (emotion_id,)).fetchall()
    return result

# Words that say nothing about how the patient feels, so they are ignored.
STOP_WORDS = {"i", "im", "i'm", "am", "and", "the", "about", "feel", "feeling",
              "very", "really", "cant", "can't", "dont", "don't", "not", "my", "me",
              "with", "for", "can", "get", "too", "like", "just", "have", "been"}

# Shown when a search finds nothing, as ideas for what to type.
EXAMPLE_WORDS = "stressed, anxious, sad, sleep or tired"

def simplify_word(word):
    # Remove a common ending so "worrying" finds "worry" and "stressed" finds "stress".
    # At least 4 letters must remain, so short words like "tired" are left alone.
    for ending in ("ing", "ed", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[:-len(ending)]
    return word

def get_search_words(text):
    # Turn what the patient typed into the words worth searching for.
    words = []
    for word in text.casefold().split():
        word = word.strip(".,!?\"")
        if len(word) < 3 or word in STOP_WORDS:
            continue
        word = simplify_word(word)
        # Check again, e.g. "feels" becomes "feel".
        if word not in STOP_WORDS:
            words.append(word)
    return words

def split_into_words(text):
    # "Self-Compassion Break" gives self-compassion, self, compassion and break,
    # so both "compassion" and "4-7-8" can be found.
    for mark in ",.()/:&!?":
        text = text.replace(mark, " ")
    words = []
    for word in text.casefold().split():
        words.append(word)
        if "-" in word:
            words.extend(word.split("-"))
    return words

def get_all_resources(connection):
    # One row per resource and emotion, so group the rows by resource.
    rows = connection.execute("""
        SELECT resources.name, resources.url, emotions.name, emotions.description
        FROM resources
        LEFT JOIN resource_emotions ON resources.resource_id = resource_emotions.resource_id
        LEFT JOIN emotions ON resource_emotions.emotion_id = emotions.emotion_id
""").fetchall()
    grouped = {}
    for name, url, emotion_name, description in rows:
        if (name, url) not in grouped:
            grouped[(name, url)] = {"name": split_into_words(name), "emotions": [], "descriptions": []}
        grouped[(name, url)]["emotions"].extend(split_into_words(emotion_name or ""))
        grouped[(name, url)]["descriptions"].extend(split_into_words(description or ""))
    return grouped

def matches(search_word, words):
    # A match is a word that starts with the search word, so "happy" does not find "unhappy".
    return any(word.startswith(search_word) for word in words)

def search_resources(connection, search_words):
    results = []
    for (name, url), words in get_all_resources(connection).items():
        score = 0
        for search_word in search_words:
            if matches(search_word, words["name"]):
                score += 3
            elif matches(search_word, words["emotions"]):
                score += 2
            elif matches(search_word, words["descriptions"]):
                score += 1
        if score > 0:
            results.append((score, name, url))
    # Highest score first; resources with the same score in alphabetical order.
    results.sort(key=lambda result: (-result[0], result[1]))
    return [(name, url) for score, name, url in results]

def recommend_automatic_resources(
    connection,
    patient_id,
    text,
):
    search_words = get_search_words(text)
    if not search_words:
        return 0

    matches = search_resources(connection, search_words)[:MAX_AUTOMATIC_RECOMMENDATIONS]
    if not matches:
        return 0

    recommended_at = datetime.now().isoformat(timespec="seconds")
    inserted = 0
    with connection:
        for _, url in matches:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO prescribed_resources
                    (patient_id, resource_id, practitioner_id, note,
                     prescribed_at, source)
                SELECT ?, resources.resource_id, NULL, NULL, ?, 'automatic'
                FROM resources
                WHERE resources.url = ?
                """,
                (patient_id, recommended_at, url),
            )
            inserted += cursor.rowcount
    return inserted

def get_resources_for_recommendation(connection):
    return connection.execute(
        """
        SELECT resource_id, name, url
        FROM resources
        ORDER BY name COLLATE NOCASE, resource_id
        """
    ).fetchall()

def select_resource(resources):
    page = 0
    total_pages = (len(resources) + RESOURCE_PAGE_SIZE - 1) // RESOURCE_PAGE_SIZE

    while True:
        start = page * RESOURCE_PAGE_SIZE
        end = min(start + RESOURCE_PAGE_SIZE, len(resources))
        page_rows = [
            (str(index + 1), name, url)
            for index, (_, name, url) in enumerate(resources[start:end], start=start)
        ]
        print()
        display_table(("#", "Resource", "URL"), page_rows)

        if total_pages == 1:
            prompt = f"\nType a resource number 1-{len(resources)} or b to go back: "
        else:
            print(f"\nPage {page + 1} of {total_pages}")
            prompt = (
                f"Type a resource number {start + 1}-{end}, n for the next page, "
                "p for the previous page, or b to go back: "
            )
        choice = input(prompt).strip().casefold()

        if choice == "b":
            return None
        if choice.isdigit():
            number = int(choice)
            if start < number <= end:
                return resources[number - 1]
            print(f"Please choose a resource number from {start + 1} to {end}.")
        elif choice == "n" and total_pages > 1:
            if page < total_pages - 1:
                page += 1
            else:
                print("\nThis is the last page.")
        elif choice == "p" and total_pages > 1:
            if page > 0:
                page -= 1
            else:
                print("\nThis is the first page.")
        else:
            print("\nPlease enter a listed resource number, n, p or b.")

def add_practitioner_recommendation(
    connection,
    patient_id,
    practitioner_id,
    resource_id,
):
    prescribed_at = datetime.now().isoformat(timespec="seconds")
    with connection:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO prescribed_resources
                (patient_id, resource_id, practitioner_id, note,
                 prescribed_at, source)
            SELECT ?, resources.resource_id, ?, NULL, ?, 'practitioner'
            FROM resources
            WHERE resources.resource_id = ?
              AND EXISTS (
                  SELECT 1
                  FROM patient_profiles
                  WHERE patient_id = ?
                    AND assigned_practitioner_id = ?
              )
            """,
            (
                patient_id,
                practitioner_id,
                prescribed_at,
                resource_id,
                patient_id,
                practitioner_id,
            ),
        )
    return cursor.rowcount == 1

def get_unread_recommendation_count(connection, patient_id):
    row = connection.execute(
        """
        SELECT COUNT(*)
        FROM prescribed_resources
        WHERE patient_id = ? AND read_at IS NULL
        """,
        (patient_id,),
    ).fetchone()
    return row[0]

def mark_recommendations_read(connection, patient_id):
    read_at = datetime.now().isoformat(timespec="seconds")
    with connection:
        cursor = connection.execute(
            """
            UPDATE prescribed_resources
            SET read_at = ?
            WHERE patient_id = ? AND read_at IS NULL
            """,
            (read_at, patient_id),
        )
    return cursor.rowcount

def get_prescribed_resources(connection, patient_id):
    return connection.execute("""
        SELECT resources.name, resources.url, users.name, prescribed_resources.note,
               prescribed_resources.prescribed_at, prescribed_resources.source
        FROM prescribed_resources
        JOIN resources ON prescribed_resources.resource_id = resources.resource_id
        LEFT JOIN users ON prescribed_resources.practitioner_id = users.user_id
        WHERE prescribed_resources.patient_id = ?
        ORDER BY prescribed_resources.prescribed_at DESC, resources.name ASC
""", (patient_id,)).fetchall()

def show_prescribed_resources(connection, patient_id):
    prescribed = get_prescribed_resources(connection, patient_id)
    if prescribed:
        mark_recommendations_read(connection, patient_id)
    print("\nRecommended resources")
    if prescribed == []:
        print("\nThere are no recommended resources yet.")
        while True:
            choice = input('\nType "b" to go back to the previous menu.\n').strip().casefold()
            if choice == "b":
                return
            print('\nInvalid input. Please enter "b".')
    else:
        rows = []
        for number, (name, url, practitioner, note, prescribed_at, source) in enumerate(prescribed, start=1):
            if source == "practitioner":
                # practitioner is None if the MHWP account was deleted.
                source_label = practitioner or "Former practitioner"
            else:
                source_label = "Automatic"
            rows.append(
                (str(number), name, url, source_label, prescribed_at[:10], note or "")
            )
        show_table_pages(
            ("#", "Resource", "URL", "Source", "Date", "Note"),
            rows,
        )

def show_result(output):
    results = len(output)
    if results == 1:
        print("\n1 result found.")
    else:
        print("\n" + str(results) + " results found.")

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

def show_table_pages(headers, rows):
    page = 0
    total_pages = (len(rows) + RESOURCE_PAGE_SIZE - 1) // RESOURCE_PAGE_SIZE
    while True:
        print()
        page_rows = rows[
            page * RESOURCE_PAGE_SIZE : (page + 1) * RESOURCE_PAGE_SIZE
        ]
        display_table(headers, page_rows)
        if total_pages == 1:
            choice = input('\nType "b" to go back to the previous menu.\n').strip().casefold()
            if choice == "b":
                break
            else:
                print('\nInvalid input. Please enter "b".')
        else:
            print(f"\nPage {page + 1} of {total_pages}")
            choice = input('Type "n" to the next page, "p" to the previous page and "b" to go back to the previous menu.\n').strip().casefold()
            if choice == "n":
                if page == total_pages - 1:
                    print("\nThis is the last page.")
                else:
                    page += 1
                    continue
            elif choice == "p":
                if page == 0:
                    print("\nThis is the first page.")
                else:
                    page -= 1
                    continue
            elif choice == "b":
                break
            else:
                print("\nPlease enter n, p or b.")

def show_pages(output):
    rows = [
        (str(number), name, url)
        for number, (name, url) in enumerate(output, start=1)
    ]
    show_table_pages(("#", "Resource", "URL"), rows)

def patient_resources(connection, patient_id):
    table = get_emotions(connection)
    keyword_option = len(table) + 1
    prescribed_option = len(table) + 2
    while True:
        print()
        for number, i in enumerate(table, start=1):
            print(number, i[1])
        print(keyword_option, "Search by keyword")
        print(prescribed_option, "Recommended resources")
        keyword = input(f'\nType a number 1-{len(table)} to see resources for that feeling.\nType {keyword_option} to search by keyword.\nType {prescribed_option} to see your recommended resources.\nType "b" to return to the patient menu.\n').strip().casefold()
        if keyword == "b":
            break
        elif keyword.isdigit() and int(keyword) == prescribed_option:
            show_prescribed_resources(connection, patient_id)
        elif keyword.isdigit() and 1 <= int(keyword) <= len(table):
            emotion_id = table[int(keyword) - 1][0]
            output = search_by_emotion(connection, emotion_id)
            if output == []:
                print("\nThere are no resources for this feeling yet. Please choose another option.")
                continue
            show_result(output)
            show_pages(output)
        elif keyword.isdigit() and int(keyword) == keyword_option:
            while True:
                keyword = input('\nWhat is your concern at the moment? Describe it in a few words, or type "b" to go back: ').strip().casefold()
                # Check "b" first, otherwise it is rejected as too short.
                if keyword == "b":
                    break
                if keyword.isdigit():
                    print("\nInvalid input. Please input a word.")
                    continue
                elif len(keyword) <= 2:
                    print("\nInvalid input. Please enter at least 3 characters.")
                    continue
                search_words = get_search_words(keyword)
                if search_words == []:
                    print(f"\nPlease describe how you feel, for example: {EXAMPLE_WORDS}.")
                    continue
                output = search_resources(connection, search_words)
                if output == []:
                    print(f'\nNo resources found for "{keyword}". Try a word about how you feel, such as {EXAMPLE_WORDS}.')
                    continue
                show_result(output)
                show_pages(output)
                break
        else:
            print("\nInvalid input. Please try again.")
            continue