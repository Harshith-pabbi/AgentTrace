from datetime import datetime, timezone
import uuid


def create_event(
    workflow_id,
    step_name,
    event_type,
    details=None,
    step_id=None
):
    return {
        "event_id": str(uuid.uuid4()),
        "workflow_id": workflow_id,
        "step_id": step_id,
        "step_name": step_name,
        "event_type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "details": details or {}
    }
