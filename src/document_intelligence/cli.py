"""Local JSON interface for importing and inspecting PDF evidence."""

import argparse
import json
import sys
from pathlib import Path

from document_intelligence.config import Settings
from document_intelligence.ingestion import MAX_BYTES, IngestionError
from document_intelligence.local import LocalModels, ModelError
from document_intelligence.registry import Registry, StorageError
from document_intelligence.retrieval import Index


def run(args: argparse.Namespace, registry: Registry) -> object:
    if args.command == "ingest":
        path: Path = args.pdf
        if not path.is_file():
            raise IngestionError("unreadable_file")
        with path.open("rb") as source:
            return registry.add(source.read(MAX_BYTES + 1), path.name).model_dump(mode="json")
    if args.command == "list":
        return [item.model_dump(mode="json") for item in registry.recent()]
    if args.command == "delete":
        if registry.delete(args.document_id):
            return {"deleted": args.document_id}
    else:
        doc = registry.get(args.document_id)
        if doc:
            if args.command in {"index", "query"}:
                index = Index(doc)
                models = None
                if args.command == "index" or args.method != "bm25":
                    models = LocalModels()
                    index.prepare(models, registry)
                if args.command == "index":
                    return {"id": doc.id, "vectors": len(index.vectors)}
                if not 1 <= len(args.question.strip()) <= 500:
                    raise IngestionError("invalid_query")
                hits = index.search(args.question, args.method, args.k, models)
                return [hit.model_dump() for hit in hits]
            return doc.model_dump(mode="json")
    raise IngestionError("document_not_found")


def main() -> int:
    parser = argparse.ArgumentParser(prog="folio", description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("ingest").add_argument("pdf", type=Path)
    commands.add_parser("index").add_argument("document_id")
    query = commands.add_parser("query")
    query.add_argument("document_id")
    query.add_argument("question")
    query.add_argument("--method", choices=["bm25", "dense", "hybrid", "reranked"], default="bm25")
    query.add_argument("-k", type=int, choices=range(1, 11), default=3)
    commands.add_parser("list", help="Show the 50 most recent records")
    commands.add_parser("inspect", help="Print extracted text and spans").add_argument(
        "document_id"
    )
    commands.add_parser("delete", help="Remove the stored PDF and spans").add_argument(
        "document_id"
    )
    args = parser.parse_args()
    try:
        print(json.dumps(run(args, Registry(Settings().storage_dir))))
        return 0
    except (IngestionError, StorageError, ModelError, OSError) as exc:
        code = "unreadable_file" if isinstance(exc, OSError) else str(exc)
        print(json.dumps({"error": code}), file=sys.stderr)
        return 1
