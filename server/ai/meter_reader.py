# server/ai/meter_reader.py
from ai.llm_client import generate_json
from config import settings


def read_meter(photo_path):
    """Returns a suggested reading, or None. A person must confirm it."""
    data = generate_json(
        "You read electricity meters.",
        'Read the kWh number on this meter. Reply only as JSON: {"reading": number}. '
        'If it is not clearly readable, reply {"reading": null}.',
        images=[photo_path], model=settings.vision_model)
    value = data.get("reading")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
        return value
    return None