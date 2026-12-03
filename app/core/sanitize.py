"""XSS sanitization for user-generated content.

Choice: strip all HTML tags and store plain text (bleach with empty allowlist).
We do not allow HTML in reviews/comments/list descriptions. Callers may keep
newlines; bleach removes tags and dangerous protocols but preserves text content.
"""

import bleach

# Empty allowlist: no tags, no attributes. Plain text only.
_ALLOWED_TAGS: list[str] = []
_ALLOWED_ATTRIBUTES: dict[str, list[str]] = {}


def sanitize_plain_text(value: str | None, *, max_length: int | None = None) -> str | None:
    if value is None:
        return None
    cleaned = bleach.clean(
        value,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        strip=True,
    ).strip()
    if max_length is not None:
        cleaned = cleaned[:max_length]
    return cleaned if cleaned else None


def sanitize_required_text(value: str, *, max_length: int | None = None) -> str:
    cleaned = sanitize_plain_text(value, max_length=max_length)
    if not cleaned:
        raise ValueError("Text content cannot be empty after sanitization")
    return cleaned
