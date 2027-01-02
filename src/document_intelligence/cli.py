"""Local JSON interface for importing and inspecting PDF evidence."""

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from document_intelligence.collection import Selection, collect
from document_intelligence.config import Settings
from document_intelligence.ingestion import MAX_BYTES, IngestionError
from document_intelligence.local import ModelError
from document_intelligence.registry import Registry, StorageError
from document_intelligence.search import MODES, Search


def run(args: argparse.Namespace, registry: Registry) -> object:
    if args.command == "ingest":
        path: Path = args.pdf
        if not path.is_file():
            raise IngestionError("unreadable_file")
        with path.open("rb") as source:
            return registry.add(source.read(MAX_BYTES + 1), path.name).model_dump(mode="json")
    if args.command == "list":
        return [item.model_dump(mode="json") for item in registry.recent()]
    if args.command == "index":
        index = Search(registry, args.document_id, "dense").index
        return {"id": args.document_id, "vectors": len(index.vectors)}
    if args.command == "collection":
        try:
            scope = Selection(question=args.question, document_ids=args.ids, k=args.k)
        except ValidationError as exc:
            raise IngestionError("invalid_selection") from exc
        return [hit.model_dump() for hit in collect(registry, scope)]
    if args.command == "query":
        hits = Search(registry, args.document_id, args.method).query(args.question, args.k)
        return [hit.model_dump() for hit in hits]
    if args.command == "delete":
        if registry.delete(args.document_id):
            return {"deleted": args.document_id}
    else:
        doc = registry.get(args.document_id)
        if doc:
            return doc.model_dump(mode="json")
    raise IngestionError("document_not_found")


def main() -> int:
    parser = argparse.ArgumentParser(prog="folio", description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("ingest").add_argument("pdf", type=Path)
    commands.add_parser("index").add_argument("document_id")
    collection = commands.add_parser("collection")
    collection.add_argument("question")
    collection.add_argument("ids", nargs="+")
    collection.add_argument("-k", type=int, choices=range(1, 11), default=5)
    query = commands.add_parser("query")
    query.add_argument("document_id")
    query.add_argument("question")
    query.add_argument("--method", choices=MODES, default="bm25")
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
