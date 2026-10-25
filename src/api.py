
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.graph import agent_graph

app = FastAPI(
    title="Autonomous Software Engineering Agent",
    version="0.1.0",
)


class TaskRequest(BaseModel):
    issue: str = Field(min_length=10, max_length=3000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tasks")
def create_task(request: TaskRequest):
    try:
        result = agent_graph.invoke({
            "issue": request.issue,
            "proposal": None,
            "error": None,
            "attempts": 0,
            "max_attempts": 2,
            "approved": False,
            "test_output": "",
            "status": "started",
        })

        return {
            "status": result["status"],
            "attempts": result["attempts"],
            "proposal": result["proposal"],
            "error": result["error"],
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Agent execution failed",
        ) from exc
