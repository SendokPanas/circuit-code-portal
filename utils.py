import math
import re
import markdown


def generate_slug(title: str) -> str:
    slug = title.lower().strip()
    slug = re.sub(r"[^a-z0-9\s-]", "", slug)
    slug = re.sub(r"[\s-]+", "-", slug)
    return slug


def estimate_reading_time(text_md: str) -> int:
    words = len(text_md.split())
    return max(1, math.ceil(words / 200))


def render_markdown(text_md: str) -> str:
    return markdown.markdown(
        text_md,
        extensions=["fenced_code", "tables", "nl2br"]
    )