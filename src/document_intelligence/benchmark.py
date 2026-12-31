"""Validate document scope and page judgments before retrieval evaluation."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

type QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class Judgment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    kind: Literal["text", "diagram", "table", "chart", "scan", "cross-page", "unanswerable"]
    pages: list[int]
    answer: QuestionText | None

    def check_scope(self, document: str, page_count: int) -> None:
        if not self.id.startswith(f"{document}-"):
            raise ValueError("Out-of-scope question")
        if len(set(self.pages)) != len(self.pages) or any(
            p < 1 or p > page_count for p in self.pages
        ):
            raise ValueError("Invalid physical pages")
        missing = self.kind == "unanswerable"
        if missing != (self.answer is None) or missing != (not self.pages):
            raise ValueError("Inconsistent answerability")
        if self.kind == "cross-page" and len(self.pages) < 2:
            raise ValueError("Cross-page questions require multiple pages")


class Question(Judgment):
    question: QuestionText


class QuestionGroup(Judgment):
    questions: dict[Literal["en", "fr", "ar"], QuestionText]


def parallel_questions(groups: list[dict], document: str, page_count: int) -> list[dict]:
    """Expand translations together without treating them as independent documents."""
    seen = set()
    rows = []
    for raw in groups:
        group = QuestionGroup.model_validate(raw)
        group.check_scope(document, page_count)
        if group.id in seen:
            raise ValueError("Duplicate question group")
        seen.add(group.id)
        if set(group.questions) != {"en", "fr", "ar"}:
            raise ValueError("Incomplete translations")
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
