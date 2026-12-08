"""Whitelist model.field для SQL post-init (план 011, решение 28)."""

from app.settings import settings


def allowed_pairs() -> set[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for item in settings.metadata_whitelist.split(","):
        item = item.strip()
        if not item or "." not in item:
            continue
        model, field = item.rsplit(".", 1)
        out.add((model.strip(), field.strip()))
    return out


def validate_metadata(items: list) -> None:
    allowed = allowed_pairs()
    for it in items:
        model = getattr(it, "model", None) or it.get("model")
        field = getattr(it, "field", None) or it.get("field")
        if (model, field) not in allowed:
            raise ValueError(f"metadata not in whitelist: {model}.{field}")
