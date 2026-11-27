"""CSV-like row parser with a deliberately incorrect field mapping."""


def parse_row(value: str) -> dict[str, int | str]:
    """Parse a comma-separated name and score."""
    name, score_text = value.split(",")
    return {"name": name.strip(), "score": int(score_text.strip())}
