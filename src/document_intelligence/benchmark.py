"""Parallel retrieval questions share one human judgment and one document scope."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

type QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class QuestionGroup(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    kind: Literal["text", "diagram", "table", "chart", "scan", "cross-page", "unanswerable"]
    pages: list[int]
    answer: QuestionText | None
    questions: dict[Literal["en", "fr", "ar"], QuestionText]


def parallel_questions(groups: list[dict], document: str, page_count: int) -> list[dict]:
    """Expand translations together without treating them as independent documents."""
    seen = set()
    rows = []
    for raw in groups:
        group = QuestionGroup.model_validate(raw)
        if group.id in seen or not group.id.startswith(f"{document}-"):
            raise ValueError("Duplicate or out-of-scope question group")
        seen.add(group.id)
        if set(group.questions) != {"en", "fr", "ar"}:
            raise ValueError("Incomplete translations")
        if len(set(group.pages)) != len(group.pages) or any(
            p < 1 or p > page_count for p in group.pages
        ):
            raise ValueError("Invalid physical pages")
        missing = group.kind == "unanswerable"
        if missing != (group.answer is None) or missing != (not group.pages):
            raise ValueError("Inconsistent answerability")
        if group.kind == "cross-page" and len(group.pages) < 2:
            raise ValueError("Cross-page questions require multiple pages")
        for language, text in group.questions.items():
            rows.append(
                {
                    "id": f"{group.id}-{language}",
                    "group": group.id,
                    "document": document,
                    "language": language,
                    "question": text,
                    "kind": group.kind,
                    "answer": group.answer,
                    "pages": group.pages,
                }
            )
    if not rows:
        raise ValueError("Empty benchmark")
    return rows
