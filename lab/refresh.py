"""Refreshes a model and waits for the end of the refresh, so that a test never asks a half-loaded model."""
import time


def refresh(fabric, workspace, model, wait=180):
    request = fabric.refresh_dataset(model, workspace=workspace, refresh_type="full")
    start = time.time()
    while time.time() - start < wait:
        d = fabric.get_refresh_execution_details(model, request, workspace=workspace)
        if d.status not in ("Unknown", "InProgress", "NotStarted"):
            messages = getattr(d, "messages", None)
            note = "" if messages is None or len(messages) == 0 else str(messages.values.tolist())[:400]
            return d.status, round(time.time() - start, 1), note
        time.sleep(1)
    return "still running", wait, ""
