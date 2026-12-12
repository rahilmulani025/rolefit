import re
import unicodedata

# Common bullet symbols used by PDF and DOCX exporters.
_BULLET_PREFIX_RE = re.compile(
    r"^[\u2022\u2023\u25e6\u2043\u2219\u25aa\u25ab\u25cf\u25cb\uf0b7]+\s*"
)
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00ad]")
_MULTI_SPACE_RE = re.compile(r"[^\S\n]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


def normalize_resume_text(raw_text: str) -> str:
    """Normalize extracted resume text while preserving technical tokens and structure.

    Preserves C++, C#, .NET, Node.js, emails, URLs, dates, percentages, and version numbers.
    """
    if not raw_text:
        return ""

    # NFKC turns compatibility glyphs (e.g. ligatures ﬁ -> fi) into standard characters
    # without altering C++, C#, .NET, Node.js, emails, URLs, or version numbers.
    text = unicodedata.normalize("NFKC", raw_text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "")
    text = _ZERO_WIDTH_RE.sub("", text)

    normalized_lines: list[str] = []
    for line in text.split("\n"):
        cleaned = _MULTI_SPACE_RE.sub(" ", line).strip()
        if cleaned:
            cleaned = _BULLET_PREFIX_RE.sub("- ", cleaned)
        normalized_lines.append(cleaned)

    joined = "\n".join(normalized_lines)
    joined = _MULTI_NEWLINE_RE.sub("\n\n", joined)
    return joined.strip()
