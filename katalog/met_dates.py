"""Separate the Met's explicit dates for chair frames, textiles and cushions.

Only split a label when every part has been reviewed. Store the exact phrases,
in source order, so a user can see which component each date describes.
"""

import re

# A century gives inclusive outer limits. Qualifiers never imply an invented
# number of years. No narrower span is inferred from "early" or "late".
PARTS = {
    "designed ca. 1786": ("textile_design", 1786, 1786, "ca."),
    "woven 1790–91": ("weaving", 1790, 1791, None),
    "chair frame second half 19th century": ("chair_frame", 1851, 1900, None),
    "frame early 20th century, style of 18th century": ("chair_frame", 1901, 2000, "early"),
    "upholstery fabric ca. 1785": ("upholstery", 1785, 1785, "ca."),
    "15th century (textile)": ("textiles", 1401, 1500, None),
    "15th century (textiles)": ("textiles", 1401, 1500, None),
    "15th or 16th century (textiles)": ("textiles", 1401, 1600, None),
    "15th or 16th centuries (textiles)": ("textiles", 1401, 1600, None),
    "16th or 17th century (textiles)": ("textiles", 1501, 1700, None),
    "late 15th or 16th century (textiles)": ("textiles", 1401, 1600, "late 15th"),
    "16th or 17th century (leather)": ("leather", 1501, 1700, None),
    "20th century (cushion)": ("cushion", 1901, 2000, None),
    "16th century (chair)": ("chair", 1501, 1600, None),
    "16th century (chair, partly)": ("chair", 1501, 1600, "partly"),
    "19th century (?) with earlier parts (chair)": ("chair", 1801, 1900, "(?) with earlier parts"),
    "19th century (chair: with earlier parts)": ("chair", 1801, 1900, "with earlier parts"),
    "19th century (chair, with earlier parts)": ("chair", 1801, 1900, "with earlier parts"),
    "19th century (chair, with various earlier parts)": ("chair", 1801, 1900, "with various earlier parts"),
    "late 15th or early 16th centuries (chair)": ("chair", 1401, 1600, "late 15th or early 16th"),
    "16th century, second half (woodwork)": ("woodwork", 1551, 1600, None),
    "late 19th century (woodwork)": ("woodwork", 1801, 1900, "late"),
    "early 20th century (woodwork)": ("woodwork", 1901, 2000, "early"),
    "late 16th or early 17th century and later parts (woodwork)":
        ("woodwork", 1501, None, "late 16th or early 17th century and later parts"),
}
FRAME = {"chair_frame", "chair", "woodwork"}
SEPARATOR = re.compile(r"; |(?<=\)) and (?=\d)|(?<=\)), (?=\d)|, (?=woven )")


def interpretation(label, upper):
    """Return overrides for an explicitly differentiated multi-part objectDate."""
    phrases = SEPARATOR.split(label)
    if len(phrases) < 2 or any(text not in PARTS for text in phrases):
        return {}
    events = []
    for text in phrases:
        role, start, end, qualifier = PARTS[text]
        if role in FRAME and qualifier == "early" and upper and start <= upper <= end:
            # Keep the Met's tighter upper limit on the latest component.
            end = upper
        events.append(dict(role=role, label=text, year_from=start, year_to=end, qualifier=qualifier))

    choices = [event for event in events if event["role"] in FRAME]
    if len(choices) != 1 or choices[0]["year_to"] is None:
        # Some labels date only the cushion and fabric, or leave later
        # structural parts undated. Keep the museum's full interval.
        return dict(date_events=events, date_note="multiple_component_dates")

    main = choices[0]
    role = main["role"]
    return dict(date_events=events, dating=main["label"].split(", style of ")[0],
                year_from=main["year_from"], year_to=main["year_to"],
                date_source="objectDate · " + role.replace("_", " "),
                date_note="woodwork_from_century_label" if role == "woodwork" else "chair_from_component_label")
