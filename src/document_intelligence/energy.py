"""Local-only inputs for document-disjoint retrieval on technical reports."""

from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from document_intelligence.benchmark import Question
from document_intelligence.ingestion import MAX_BYTES, MAX_PAGES

type Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    key: str = Field(pattern=r"^[a-z]+$")
    title: str
    publisher: str
    revision: str
    family: str = Field(min_length=1)
    split: Literal["development", "held-out"]
    language: Literal["en", "ar", "fr"]
    pages: int = Field(ge=1, le=MAX_PAGES)
    bytes: int = Field(ge=1, le=MAX_BYTES)
    url: str = Field(pattern=r"^https://")
    rights: str = Field(min_length=1)
    rights_url: str = Field(pattern=r"^https://")
    sha256: Digest
    reviewed_labels_sha256: Digest

    @property
    def filename(self) -> str:
        return f"{self.key}.pdf"

    def pdf(self, folder: Path) -> bytes:
        path = folder / self.filename
        if not path.is_file():
            raise ValueError(f"Missing {self.filename}. See benchmark/v3/README.md")
        with path.open("rb") as stream:
            data = stream.read(self.bytes + 1)
        if len(data) != self.bytes or sha256(data).hexdigest() != self.sha256:
            raise ValueError(f"Unexpected PDF revision for {self.key}")
        return data

    def questions(self, folder: Path) -> list[dict]:
        raw = (folder / f"{self.key}.jsonl").read_bytes()
        if sha256(raw).hexdigest() != self.reviewed_labels_sha256:
            raise ValueError(f"Labels differ from the reviewed revision for {self.key}")
        rows = []
        identifiers = set()
        texts = set()
        for line in raw.splitlines():
            q = Question.model_validate_json(line)
            q.check_scope(self.key, self.pages)
            if q.id in identifiers or q.question.casefold() in texts:
                raise ValueError(f"Duplicate question in {self.key}")
            identifiers.add(q.id)
            texts.add(q.question.casefold())
            rows.append({**q.model_dump(), "document": self.key, "language": self.language})
        if not rows:
            raise ValueError("Missing labels")
        return rows


def sources(manifest: Path) -> list[Source]:
    docs = TypeAdapter(list[Source]).validate_json(manifest.read_bytes())
    families = {}
    for doc in docs:
        if families.setdefault(doc.family, doc.split) != doc.split:
            raise ValueError("Publication family crosses splits")
    if len({d.sha256 for d in docs}) != len(docs) or len({d.key for d in docs}) != len(docs):
        raise ValueError("Duplicate source")
    if set(families.values()) != {"development", "held-out"}:
        raise ValueError("Both splits are required")
    return docs


def prepare_energy(
    manifest: Path, pdf_dir: Path, temp: Path, split: str
) -> tuple[dict, list[dict]]:
    """Stage only the requested split. The manifest pins the individual label hashes."""
    documents = []
    questions = []
    for doc in sources(manifest):
        if doc.split != split:
            continue
        questions.extend(doc.questions(manifest.parent))
        (temp / doc.filename).write_bytes(doc.pdf(pdf_dir))
        documents.append({**doc.model_dump(), "file": doc.filename})
    if not documents:
        raise ValueError("Unknown energy split")
    return {"corpus": "energy-v3", "review": "human-reviewed", "documents": documents}, questions
