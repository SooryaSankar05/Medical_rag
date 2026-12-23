import re

# A line holding only the heading, so contents pages and sentences do not match
REFERENCES_HEADING = re.compile(
    r"^[ \t]*(?:\d+\.?[ \t]*)?(?:references|bibliography)[ \t]*:?[ \t]*$",
    re.IGNORECASE | re.MULTILINE
)


def remove_references(pages):
    """Drop everything from the last references heading onwards."""

    for i in range(len(pages) - 1, -1, -1):
        matches = list(REFERENCES_HEADING.finditer(pages[i]["text"]))

        if matches:
            text = pages[i]["text"][:matches[-1].start()]
            return pages[:i] + [{**pages[i], "text": text}]

    return pages
