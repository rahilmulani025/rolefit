import re

SKILL_NORMALIZER_VERSION = "1.0"

# Conservative canonical skill alias map.
# Preserves distinctions: java != javascript, c != c++ != c#, sql != nosql, react != react_native.
SKILL_ALIASES: dict[str, str] = {
    "js": "javascript",
    "javascript": "javascript",
    "ecmascript": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
    "py": "python",
    "python": "python",
    "python3": "python",
    "c": "c",
    "c++": "cpp",
    "cpp": "cpp",
    "c#": "csharp",
    "csharp": "csharp",
    ".net": "dotnet",
    "dotnet": "dotnet",
    "node": "nodejs",
    "node.js": "nodejs",
    "nodejs": "nodejs",
    "next.js": "nextjs",
    "nextjs": "nextjs",
    "react": "react",
    "reactjs": "react",
    "react.js": "react",
    "react native": "react_native",
    "react-native": "react_native",
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "mysql": "mysql",
    "sql": "sql",
    "nosql": "nosql",
    "mongodb": "mongodb",
    "mongo": "mongodb",
    "aws": "aws",
    "amazon web services": "aws",
    "gcp": "gcp",
    "google cloud": "gcp",
    "google cloud platform": "gcp",
    "azure": "azure",
    "microsoft azure": "azure",
    "ci": "ci",
    "continuous integration": "ci",
    "cd": "cd",
    "continuous delivery": "cd",
    "ci/cd": "ci_cd",
    "k8s": "kubernetes",
    "kubernetes": "kubernetes",
    "docker": "docker",
    "fastapi": "fastapi",
    "django": "django",
    "flask": "flask",
    "rest": "rest_api",
    "rest api": "rest_api",
    "restful api": "rest_api",
    "restful apis": "rest_api",
    "graphql": "graphql",
    "git": "git",
    "github": "github",
    "linux": "linux",
    "html": "html",
    "html5": "html",
    "css": "css",
    "css3": "css",
    "tailwind": "tailwindcss",
    "tailwind css": "tailwindcss",
    "tailwindcss": "tailwindcss",
    "sqlalchemy": "sqlalchemy",
    "pytest": "pytest",
    "machine learning": "machine_learning",
    "ml": "machine_learning",
}

_DISTINCT_PROTECTED = {
    "java",
    "javascript",
    "c",
    "cpp",
    "csharp",
    "sql",
    "nosql",
    "react",
    "react_native",
}

_WS_RE = re.compile(r"\s+")


def normalize_skill_token(raw: str) -> str:
    cleaned = _WS_RE.sub(" ", raw.strip().lower())
    if cleaned in SKILL_ALIASES:
        return SKILL_ALIASES[cleaned]
    # Strip trailing punctuation like "." or "," unless it's ".net"
    stripped = cleaned.rstrip(".,;:")
    if stripped in SKILL_ALIASES:
        return SKILL_ALIASES[stripped]
    return stripped


def are_skills_equivalent(a: str, b: str) -> bool:
    na = normalize_skill_token(a)
    nb = normalize_skill_token(b)
    if not na or not nb:
        return False
    return na == nb


def is_protected_distinct(token_a: str, token_b: str) -> bool:
    na = normalize_skill_token(token_a)
    nb = normalize_skill_token(token_b)
    return na != nb and na in _DISTINCT_PROTECTED and nb in _DISTINCT_PROTECTED


def term_in_text(term: str, text: str) -> bool:
    """Check whether `term` appears in `text` using conservative token boundaries."""
    cleaned = term.strip()
    if not cleaned or not text:
        return False
    escaped = re.escape(cleaned)
    pattern = rf"(?<![A-Za-z0-9_+#.]){escaped}(?![A-Za-z0-9_+#.])"
    return bool(re.search(pattern, text, flags=re.IGNORECASE))


def skill_aliases_for(canonical_or_raw: str) -> list[str]:
    norm = normalize_skill_token(canonical_or_raw)
    matches = [alias for alias, canon in SKILL_ALIASES.items() if canon == norm]
    if canonical_or_raw.strip().lower() not in matches:
        matches.append(canonical_or_raw.strip().lower())
    return matches
