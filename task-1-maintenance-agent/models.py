from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal["Electrical", "Mechanical", "Sensor", "Unknown"]
Priority = Literal["Low", "Medium", "High"]


class Classification(BaseModel):
    """What the LLM has to return. Its JSON schema is sent with the request."""

    model_config = ConfigDict(extra="forbid")

    # reason comes first so the model writes it before committing to a label
    reason: str
    category: Category
    priority: Priority


class MaintenanceRecord(BaseModel):
    id: int | None = None
    complaint: str
    category: Category
    priority: Priority
    reason: str
    classified_by: Literal["llm", "rules"]
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
