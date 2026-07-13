import re

from app.core.config import settings


def extract_order_code(content: str) -> str | None:
    prefix = settings.order_code_prefix
    pattern = rf"{re.escape(prefix)}[A-Z0-9]{{4,12}}"
    match = re.search(pattern, content.upper())
    return match.group(0) if match else None
