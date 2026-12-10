import re

from bs4 import BeautifulSoup

MAX_BODY_CHARS = 6000

SIGNATURE_MARKERS = (
    "\n--\n",
    "\n-- \n",
    "\nBest regards,",
    "\nKind regards,",
    "\nWarm regards,",
    "\nSent from my iPhone",
    "\nSent from my Android",
)


def clean_email_body(raw_html_or_text: str) -> str:
    """Strip HTML, collapse whitespace, trim trailing signatures, and cap at 6,000 chars."""
    if not raw_html_or_text:
        return ""

    soup = BeautifulSoup(raw_html_or_text, "html.parser")
    for tag in soup(["script", "style", "head", "noscript"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)

    for marker in SIGNATURE_MARKERS:
        idx = cleaned.find(marker.strip())
        if idx > 200:
            cleaned = cleaned[:idx].strip()
            break

    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned[:MAX_BODY_CHARS]
