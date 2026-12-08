#!/usr/bin/env python3
"""Local HTTP server for viewer.html + live 4-way /prompt-primer playground API on 127.0.0.1:8765."""

from __future__ import annotations

import argparse
import functools
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent
ROOT = EVALS_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_primer.config import Config, load_config  # noqa: E402
from prompt_primer.engine import prime_prompt  # noqa: E402
from evals.activation import brief_uptake, novel_term_count  # noqa: E402
from evals.harness import run_single_condition  # noqa: E402
from evals.judge import judge_case_blind  # noqa: E402
from evals.mlp_proximity import analyze_dataset_mlp_proximity  # noqa: E402

CONDITIONS_4WAY = ("cue_primer_on", "persona_plus_primer", "expert_persona", "baseline_off")


class ViewerHandler(SimpleHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path.startswith("/api/health"):
            self._send_json(200, {"ok": True, "live_playground": True})
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path not in {"/api/prime", "/api/compare4way", "/api/mlp_map"}:
            self._send_json(404, {"error": f"Unknown endpoint {self.path}"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception as exc:
            self._send_json(400, {"error": f"Invalid JSON: {exc}"})
            return

        if self.path == "/api/mlp_map":
            row = body.get("row")
            if not isinstance(row, dict) or not row.get("runs"):
                self._send_json(400, {"error": "Valid case row with runs is required"})
                return
            try:
                res = analyze_dataset_mlp_proximity([row])
                cid = str(row.get("id", ""))
                self._send_json(
                    200,
                    {
                        "engine": res["engine"],
                        "case": res["cases"].get(cid) or next(iter(res["cases"].values()), None),
                    },
                )
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        prompt = str(body.get("prompt", "")).strip()
        if not prompt:
            self._send_json(400, {"error": "prompt is required"})
            return

        custom_instructions = str(body.get("custom_instructions", "")).strip() or None
        session_id = str(body.get("session_id", "")).strip() or None
        backend = str(body.get("backend", "ollama")).strip() or "ollama"
        model = str(body.get("model", "")).strip()
        target_model = str(body.get("target_model", "haiku")).strip() or "haiku"
        judge_model = str(body.get("judge_model", "sonnet")).strip() or "sonnet"

        cfg = load_config()
        cfg.backend = backend
        if model:
            cfg.model = model
        elif backend == "ollama":
            cfg.model = "qwen2.5:1.5b"
        elif backend == "claude-cli":
            cfg.model = "haiku"
        cfg.primer_format = "spear"
        cfg.cache_enabled = False

        try:
            compiled = prime_prompt(
                prompt,
                config=cfg,
                custom_instructions=custom_instructions,
                session_id=session_id,
            )
            if self.path == "/api/prime":
                self._send_json(
                    200,
                    {
                        "mode": compiled.mode,
                        "source": compiled.source,
                        "archetype": compiled.archetype,
                        "tier": compiled.tier,
                        "approx_tokens": compiled.approx_tokens,
                        "latency_ms": round(compiled.latency_ms, 2),
                        "cues": compiled.cues,
                        "injected_text": compiled.injected_text,
                    },
                )
                return

            with ThreadPoolExecutor(max_workers=4) as pool:
                futs = {
                    c: pool.submit(
                        run_single_condition,
                        raw_prompt=prompt,
                        invariants=(),
                        condition=c,
                        target_model=target_model,
                        cue_cfg=Config(**cfg.to_dict()),
                        custom_instructions=custom_instructions,
                        prebuilt_primer=compiled if c in {"cue_primer_on", "persona_plus_primer"} else None,
                    )
                    for c in CONDITIONS_4WAY
                }
                runs = {c: futs[c].result() for c in CONDITIONS_4WAY}

            run_dicts = {c: asdict(runs[c]) for c in CONDITIONS_4WAY}
            for c in CONDITIONS_4WAY:
                run_dicts[c]["novel_terms"] = novel_term_count(runs[c].response_text, prompt)
            for c in ("cue_primer_on", "persona_plus_primer"):
                run_dicts[c]["brief_uptake"] = round(
                    brief_uptake(runs[c].response_text, compiled.cues), 3
                )
            judge_res = judge_case_blind(
                f"LIVE_{hash(prompt) & 0xFFFF:04x}",
                prompt,
                {c: runs[c].response_text for c in CONDITIONS_4WAY},
                judge_model=judge_model,
            )
            self._send_json(
                200,
                {
                    "id": f"LIVE_{hash(prompt) & 0xFFFF:04x}",
                    "source_platform": f"live_{backend}",
                    "prompt_words": len(prompt.split()),
                    "custom_instructions": custom_instructions or "",
                    "conditions": list(CONDITIONS_4WAY),
                    "prompt": prompt,
                    "runs": run_dicts,
                    "judge": judge_res,
                },
            )
        except Exception as exc:
            self._send_json(500, {"error": str(exc)})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    handler = functools.partial(ViewerHandler, directory=str(EVALS_DIR))
    httpd = ThreadingHTTPServer((args.bind, args.port), handler)
    print(f"Serving 4-way prompt-primer viewer + live API on http://{args.bind}:{args.port}/viewer.html", flush=True)
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
