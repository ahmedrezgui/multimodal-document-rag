"""Measure local ASGI admission and verify linked table answers in an isolated store."""

import argparse
import asyncio
import json
import os
import platform
import subprocess
from math import ceil
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from build_corpus import build
from httpx import ASGITransport, AsyncClient

from document_intelligence.api import create_app

ROOT = Path(__file__).resolve().parents[1]


def check(result: dict) -> None:
    response = result["answer"]
    evidence = {hit["id"]: hit["page"] for hit in result["evidence"]}
    claims = [(c["text"], sorted(evidence[i] for i in c["citations"])) for c in response["claims"]]
    if response["status"] != "supported" or claims != [
        ("Burst · 40 ms", [2]),
        ("Drift · 240 ms", [1, 2]),
    ]:
        raise ValueError("Measurement or supporting pages changed")


async def measure(folder: Path, rounds: int) -> dict:
    build(folder)
    # This CLI runs in its own process. Never contact or modify a running workspace.
    os.environ.update(
        DI_STORAGE_DIR=str(folder),
        DI_ENVIRONMENT="test",
        DI_READ_ONLY="false",
        DI_LOCAL_MODELS="false",
    )
    os.environ.pop("DI_WORKSPACE_PASSWORD", None)
    labels = [
        json.loads(line)
        for line in (ROOT / "benchmark/v1/questions.jsonl").read_bytes().splitlines()
    ]
    prompts = {q["id"]: q["question"] for q in labels if q["document"] == "atlas"}
    report = {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        if (ROOT / ".git").exists()
        else None,
        "os": platform.system(),
        "python": platform.python_version(),
        "rounds": rounds,
        "case": ["a2", "a3"],
        "batches": [],
    }
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://localhost"
    ) as c:
        upload = await c.post(
            "/api/documents",
            headers={"content-type": "application/pdf"},
            content=(folder / "atlas.pdf").read_bytes(),
        )
        upload.raise_for_status()
        report["document"] = upload.json()["id"]
        path = "/api/documents/" + report["document"] + "/query"

        async def one() -> tuple[int, float]:
            start = perf_counter()
            r = await c.post(
                path,
                json={
                    "question": prompts["a2"] + "; " + prompts["a3"],
                    "answer_mode": "linked",
                    "method": "bm25",
                    "k": 2,
                },
            )
            elapsed = round((perf_counter() - start) * 1000, 4)
            if r.status_code == 429 and r.json()["detail"] == "busy":
                return 429, elapsed
            r.raise_for_status()
            check(r.json())
            return 200, elapsed

        await one()
        for width in (1, 4):
            samples = []
            for _ in range(rounds):
                samples.extend(await asyncio.gather(*(one() for _ in range(width))))
            ok = sorted(t for status, t in samples if status == 200)
            if len(ok) < rounds:
                raise ValueError("No successful request in a batch")
            report["batches"].append(
                {
                    "width": width,
                    "success": len(ok),
                    "busy": len(samples) - len(ok),
                    "success_p50_ms": median(ok),
                    "success_p95_ms": ok[ceil(0.95 * len(ok)) - 1],
                    "samples": samples,
                }
            )
        negative = await c.post(
            path, json={"question": prompts["a2"] + "; " + prompts["a5"], "answer_mode": "linked"}
        )
        negative.raise_for_status()
        if negative.json()["answer"]["status"] != "insufficient":
            raise ValueError("Missing subanswer did not trigger abstention")
        report["negative"] = "insufficient"
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rounds", type=int, default=20)
    args = cli.parse_args()
    if not 1 <= args.rounds <= 100:
        cli.error("Choose 1 to 100 rounds")
    with TemporaryDirectory() as tmp:
        print(json.dumps(asyncio.run(measure(Path(tmp), args.rounds))))
