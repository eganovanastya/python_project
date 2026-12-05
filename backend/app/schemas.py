from pydantic import BaseModel, Field


class SubmitAnswerRequest(BaseModel):
    player_id: int = Field(gt=0)
    question_id: int = Field(gt=0)
    option_id: int = Field(gt=0)