from fastapi import APIRouter
from app.worker.tasks import deep_research_task
import uuid

router = APIRouter()

@router.post("/deep-dive")
async def trigger_deep_research(query: str):
    task_id = str(uuid.uuid4())
    # Fire and Forget
    deep_research_task.delay(query, task_id)
    return {"task_id": task_id, "status": "queued", "message": "Research started in background."}