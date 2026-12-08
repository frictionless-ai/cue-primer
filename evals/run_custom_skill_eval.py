"""Evaluate 6 real-world prompts using /prompt-primer's optional custom primer-writing instructions argument."""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_primer.config import load_config  # noqa: E402
from evals.run_archive35 import _build_summary, _eval_one  # noqa: E402

CUSTOM_CASES = [
    (
        "ARC23_chatgpt",
        "Write the primer as a 2-part network packet & HTTP redirect trace: (1) Ordered diagnostic sequence separating Cloudflare edge settings (SSL Flexible/Full, Redirect Rules, Always Use HTTPS) from origin canonical URL Location headers, and (2) 14 exact curl/SNI/Host header primitives.",
    ),
    (
        "ARC04_chatgpt",
        "Write the primer as a container-aware Linux netfilter incident runbook: (1) Trace port 80/443 SYN packets through nat PREROUTING, DOCKER-USER, FORWARD, and ipset/nftables backends, (2) Enforce container-scoped docker exec cscli diagnostics (never assume bare-host cscli or an unstated distro), and (3) Give safe rollback steps.",
    ),
    (
        "ARC10_perplexity",
        "Write the primer strictly for LM Studio GUI optimization on 32GB RAM + 6-core/12-thread i7 + Polaris RX 460: (1) Bandwidth math & physical-core (6) vs hyperthread (12) setting, (2) Exact RX 460 VRAM vs 7B Q4_K_M Vulkan offload verdict, and (3) Concrete LM Studio UI controls without drifting into Linux source builds.",
    ),
    (
        "ARC24_chatgpt",
        "Write the primer as a Fedora SELinux policy & systemd execution-transition guide: (1) Explain init_t -> user_home_t execute denial mechanics, (2) Contrast moving binary to /usr/local/bin (bin_t) + restorecon/semanage fcontext against blind audit2allow modules, and (3) Include exact verification commands.",
    ),
    (
        "ARC25_chatgpt",
        "Write a zero-fluff OS routing & socket-binding primer: (1) Explain 0.0.0.0/1 + 128.0.0.0/1 longest-prefix match and interface metrics vs INADDR_ANY (0.0.0.0) routing lookup, (2) Cover native non-container per-app split tunneling on Windows (WFP) and Linux (cgroup2/fwmark ip rule), and (3) Keep prose ultra-tight with zero filler.",
    ),
    (
        "ARC29_perplexity",
        "Write a Python C/C++ binding decision-matrix primer for Python-first developers: (1) Rank cffi, ctypes, nanobind, and pybind11 specifically for wrapping C vs C++ without writing C glue, (2) Check 64-bit argtypes/restype pointer truncation, GIL release, and abi3 support differences accurately, and (3) Require minimal copy-pasteable examples.",
    ),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="claude-cli")
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--target-model", default="haiku")
    parser.add_argument("--judge-model", default="sonnet")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args(argv)

    cfg = load_config()
    cfg.backend = args.backend
    cfg.model = args.model
    cfg.cache_enabled = False

    all_prompts = {
        p["id"]: p
        for p in json.loads((ROOT / "evals" / "archive35_prompts.json").read_text(encoding="utf-8"))
    }
    items = []
    for pid, custom_instr in CUSTOM_CASES:
        entry = dict(all_prompts[pid])
        entry["id"] = f"{pid}_custom"
        entry["custom_instructions"] = custom_instr
        items.append(entry)

    results_map: dict[str, dict] = {}
    print(f"Running {len(items)} custom-instructed `/prompt-primer` 3-way comparisons...", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(_eval_one, item, args.target_model, args.judge_model, cfg): item for item in items}
        for idx, fut in enumerate(as_completed(futs), 1):
            item = futs[fut]
            res = fut.result()
            results_map[item["id"]] = res
            print(
                f"  [{idx}/{len(items)}] {item['id']:25s} ON={res['runs']['cue_primer_on']['word_count']:4d}w "
                f"PE={res['runs']['expert_persona']['word_count']:4d}w "
                f"OFF={res['runs']['baseline_off']['word_count']:4d}w win={res['judge']['winner']}",
                flush=True,
            )

    ordered = [results_map[item["id"]] for item in items]
    summary = _build_summary(ordered, cfg)
    out_dir = ROOT / "evals" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "custom_skill_eval.json").write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
    (out_dir / "custom_skill_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
