"""HTTP entry point for the IndiLexiBot web chat."""

import logging
from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, StringConstraints

logger = logging.getLogger(__name__)
app = FastAPI(title="IndiLexiBot API")


class ChatRequest(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


class ChatResponse(BaseModel):
    answer: str


def answer_question(question: str) -> str:
    # Defer model and index loading until the first chat request.
    from .rag_chain import ask

    return ask(question, stream=False)


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    try:
        answer = answer_question(request.question)
        if not answer.strip():
            raise ValueError("Empty answer")
    except Exception as exc:
        logger.error("The RAG pipeline could not answer (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="The research service couldn't answer right now. Please try again.",
        ) from exc

    return ChatResponse(answer=answer)
