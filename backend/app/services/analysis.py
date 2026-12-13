import re
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from sqlmodel import Session, select

from app.models.database import Entity, Message


EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)"
)

URL_RE = re.compile(
    r"\b(?:https?://|www\.)[^\s<>\"]+",
    re.IGNORECASE,
)

USERNAME_RE = re.compile(
    r"(?<!\w)@[A-Za-z0-9_]{3,30}\b"
)


def _normalize_entity(entity_type: str, value: str) -> str:
    """Return a comparison-friendly representation of an entity."""
    cleaned = value.strip().strip(".,;:!?()[]{}<>")

    if entity_type in {"email", "username"}:
        return cleaned.lower()

    if entity_type == "phone":
        return re.sub(r"\D", "", cleaned)

    if entity_type == "url":
        return cleaned.rstrip(".,;:!?").lower()

    return cleaned.casefold()


def _extract_entities_from_message(message: Message) -> List[Tuple[str, str]]:
    """Extract conservative, directly observable entities from one message."""
    found: List[Tuple[str, str]] = []

    if message.sender and not (message.raw_metadata or {}).get("is_system"):
        sender = message.sender.strip()
        if sender:
            found.append(("person", sender))

    content = message.content or ""

    patterns = (
        ("email", EMAIL_RE),
        ("phone", PHONE_RE),
        ("url", URL_RE),
        ("username", USERNAME_RE),
    )

    for entity_type, pattern in patterns:
        for match in pattern.finditer(content):
            value = match.group(0).strip()
            normalized = _normalize_entity(entity_type, value)

            if normalized:
                found.append((entity_type, value))

    return found


def extract_case_entities(
    session: Session,
    case_id: str,
) -> int:
    """Extract entities from messages and persist them without duplicates."""
    messages = session.exec(
        select(Message)
        .where(Message.case_id == case_id)
        .order_by(Message.timestamp, Message.id)
    ).all()

    grouped: Dict[Tuple[str, str], Dict[str, object]] = defaultdict(
        lambda: {"value": "", "message_ids": [], "timestamps": []}
    )

    for message in messages:
        for entity_type, value in _extract_entities_from_message(message):
            normalized = _normalize_entity(entity_type, value)
            key = (entity_type, normalized)

            grouped[key]["value"] = value
            grouped[key]["message_ids"].append(message.id)

            if message.timestamp is not None:
                grouped[key]["timestamps"].append(message.timestamp)

    existing = session.exec(
        select(Entity).where(Entity.case_id == case_id)
    ).all()

    existing_by_key = {
        (entity.entity_type, entity.normalized_value or _normalize_entity(
            entity.entity_type, entity.value
        )): entity
        for entity in existing
    }

    for (entity_type, normalized), data in grouped.items():
        entity = existing_by_key.get((entity_type, normalized))
        message_ids = sorted(set(data["message_ids"]))
        timestamps = data["timestamps"]

        if entity is None:
            entity = Entity(
                case_id=case_id,
                entity_type=entity_type,
                value=str(data["value"]),
                normalized_value=normalized,
                confidence=0.95 if entity_type != "person" else 0.90,
                first_seen_at=min(timestamps) if timestamps else None,
                source_message_ids=message_ids,
            )
        else:
            entity.source_message_ids = message_ids
            entity.value = str(data["value"])
            entity.normalized_value = normalized

            if timestamps:
                current = entity.first_seen_at
                entity.first_seen_at = (
                    min([current, *timestamps]) if current else min(timestamps)
                )

        session.add(entity)

    session.flush()
    return len(grouped)
