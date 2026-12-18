import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger("copilot")
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())


def emit(event, **fields):
    # Callers supply identifiers and metrics only, never raw prompts or secrets.
    logger.info(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(),
                            "event": event, **fields}, ensure_ascii=False))
