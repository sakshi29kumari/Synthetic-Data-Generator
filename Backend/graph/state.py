from typing import TypedDict

class GenState(TypedDict):
    request: dict
    plan: dict | None
    recipe: dict | None
    generated_data: dict | None
    batch_id: str | None
    validation_errors: list
    retry_count: int
    status: str
    next_step: str | None
    critic_feedback: str | None