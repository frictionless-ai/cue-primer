#!/usr/bin/env python3
"""4-Way Evaluation Runner for Monumental Implementations & 30+ Tool-Call Agentic Missions (v0.9).

Executes every prompt 4 ways (`cue_primer_on`, `persona_plus_primer`, `expert_persona`, `baseline_off`)
exclusively through `claude` CLI (`haiku` or `sonnet`), supporting:
  1. `single_shot`: Complete 400-1,000+ line HTML5 Web Apps, Persona Canvas Games & Standalone Vector SVGs.
  2. `multitool`  : Isolated multi-file workspace missions via `claude -p --tools "Bash,Read,Write,Edit,Glob,Grep"`
                    with `stream-json` tool-call tracing (`25-55+` tool calls), live E2E subprocess verification,
                    and bundled visual/code previews for `viewer.html`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import py_compile
import random
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_primer.config import Config, load_config  # noqa: E402
from prompt_primer.engine import PrimeResult, prime_prompt  # noqa: E402
from evals.activation import brief_uptake, novel_term_count  # noqa: E402
from evals.harness import EXPERT_PERSONA_PREFIX, PERSONA_THEATER_RE, call_target_llm  # noqa: E402
from evals.monumental_suite import MONUMENTAL_CASES, seed_broken_incident_repo  # noqa: E402

CONDITIONS_4WAY = ("cue_primer_on", "persona_plus_primer", "expert_persona", "baseline_off")

_FENCE_EXTRACT_RE = re.compile(r"```(?:html|svg|xml)?\s*\n([\s\S]*?)```", re.IGNORECASE)
_HTML_DOC_RE = re.compile(r"(<!DOCTYPE\s+html[\s\S]*?</html>|<html[\s\S]*?</html>)", re.IGNORECASE)
_SVG_DOC_RE = re.compile(r"(<svg\b[\s\S]*?</svg>)", re.IGNORECASE)
_SCRIPT_TAG_RE = re.compile(r"<script\b[^>]*>([\s\S]*?)</script>", re.IGNORECASE)
_TODO_STUB_RE = re.compile(r"(?i)(?://\s*TODO\b|/\*\s*TODO\b|#\s*TODO\b|\bFIXME\b|//\s*\.\.\.\s*implement)")


def extract_primary_artifact(raw_text: str, kind: str) -> str:
    """Extract clean runnable HTML or SVG document from raw model output."""
    txt = (raw_text or "").strip()
    if kind == "svg_image":
        m = _SVG_DOC_RE.search(txt)
        if m:
            return m.group(1).strip()
    if kind == "html_app":
        m = _HTML_DOC_RE.search(txt)
        if m:
            return m.group(1).strip()
    fences = _FENCE_EXTRACT_RE.findall(txt)
    if fences:
        biggest = max(fences, key=len).strip()
        if kind == "svg_image" and "<svg" in biggest:
            m = _SVG_DOC_RE.search(biggest)
            return m.group(1).strip() if m else biggest
        return biggest
    return txt


def build_4way_prompt(
    case: dict,
    condition: str,
    cfg: Config,
    prebuilt_on: PrimeResult | None = None,
    prebuilt_pp: PrimeResult | None = None,
) -> tuple[str, PrimeResult | None]:
    """Symmetric 2x2 prompt assembly (`T`, `P + T`, `Primer(T) + T`, `P + Primer(P+T) + T`)."""
    task_t = case["task_prompt"]
    persona_p = case.get("persona_prefix") or EXPERT_PERSONA_PREFIX

    if condition == "baseline_off":
        return task_t, None
    if condition == "expert_persona":
        return f"{persona_p}{task_t}", None
    if condition == "cue_primer_on":
        res = prebuilt_on or prime_prompt(task_t, config=cfg)
        recap = f"\n\n{res.recap_text}" if res.recap_text else ""
        if res.injected_text:
            return f"{res.injected_text}\n\n{task_t}{recap}", res
        return task_t, res
    if condition == "persona_plus_primer":
        full_pt = f"{persona_p}{task_t}"
        res = prebuilt_pp or prime_prompt(full_pt, config=cfg)
        recap = f"\n\n{res.recap_text}" if res.recap_text else ""
        if res.injected_text:
            return f"{persona_p}{res.injected_text}\n\n{task_t}{recap}", res
        return full_pt, res
    raise ValueError(f"Unknown condition: {condition}")


def call_claude_single_shot(prompt_text: str, model: str, timeout: float = 480.0) -> tuple[str, float]:
    """Invoke `claude -p` with generous output budget for 500-1,000+ line artifacts."""
    cmd = [
        "claude",
        "-p",
        "--model",
        model,
        "--tools",
        "",
        "--disable-slash-commands",
        "--exclude-dynamic-system-prompt-sections",
        "--system-prompt",
        (
            "You are an expert implementation engine. Deliver complete, self-contained, production-ready "
            "code or vector markup directly without truncation, placeholders, or TODO stubs."
        ),
        "--strict-mcp-config",
        "--mcp-config",
        '{"mcpServers":{}}',
        "--setting-sources",
        "",
        "--no-session-persistence",
    ]
    last_err: Exception | None = None
    for attempt in range(3):
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                input=prompt_text,
                capture_output=True,
                text=True,
                cwd=tempfile.gettempdir(),
                timeout=timeout,
                check=False,
            )
            dt = (time.perf_counter() - t0) * 1000.0
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip(), dt
            last_err = RuntimeError(f"rc={proc.returncode}: {proc.stderr.strip()[:240]}")
        except subprocess.TimeoutExpired as exc:
            last_err = exc
        time.sleep(4.0 * (attempt + 1))
    raise RuntimeError(f"claude single-shot failed: {last_err}")


def call_claude_multitool_workspace(
    prompt_text: str,
    model: str,
    workspace_dir: Path,
    max_turns: int = 60,
    timeout: float = 960.0,
) -> dict:
    """Execute an isolated multi-tool agentic build via `claude -p` and capture full tool-call telemetry."""
    cmd = [
        "claude",
        "-p",
        "--model",
        model,
        "--tools",
        "Bash,Read,Write,Edit,Glob,Grep",
        "--permission-mode",
        "bypassPermissions",
        "--max-turns",
        str(max_turns),
        "--add-dir",
        str(workspace_dir),
        "--disable-slash-commands",
        "--exclude-dynamic-system-prompt-sections",
        "--system-prompt",
        (
            f"Work strictly inside the current working directory ({workspace_dir}). "
            "Use your Read, Write, Edit, Glob, Grep, and Bash tools thoroughly to build, test, debug, "
            "and live-verify every requirement. Always terminate any background test servers before exiting."
        ),
        "--strict-mcp-config",
        "--mcp-config",
        '{"mcpServers":{}}',
        "--setting-sources",
        "",
        "--no-session-persistence",
        "--output-format",
        "stream-json",
        "--verbose",
    ]
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(workspace_dir),
        start_new_session=True,
    )
    try:
        out_str, _err_str = proc.communicate(input=prompt_text, timeout=timeout)
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            proc.kill()
        out_str, _err_str = proc.communicate()
        rc = 124
    latency_ms = (time.perf_counter() - t0) * 1000.0

    tool_calls: list[dict] = []
    tool_counts: Counter[str] = Counter()
    final_result_text = ""
    num_turns = 0

    for line in (out_str or "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            evt = json.loads(line)
        except Exception:
            continue
        etype = evt.get("type")
        if etype == "assistant":
            msg = evt.get("message") or {}
            for block in msg.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tname = str(block.get("name", "unknown"))
                    tinp = block.get("input") or {}
                    summary = ""
                    if tname in {"Write", "Edit", "Read"}:
                        fp = str(tinp.get("file_path", ""))
                        summary = fp.replace(str(workspace_dir) + "/", "")
                    elif tname == "Bash":
                        summary = str(tinp.get("command", ""))[:90].replace("\n", " ")
                    elif tname in {"Glob", "Grep"}:
                        summary = str(tinp.get("pattern", ""))[:60]
                    tool_counts[tname] += 1
                    tool_calls.append({"step": len(tool_calls) + 1, "tool": tname, "target": summary})
        elif etype == "result":
            final_result_text = str(evt.get("result") or "")
            num_turns = int(evt.get("num_turns") or 0)

    return {
        "final_text": final_result_text.strip(),
        "latency_ms": latency_ms,
        "num_turns": num_turns,
        "tool_calls_count": len(tool_calls),
        "tool_breakdown": dict(tool_counts),
        "tool_timeline": tool_calls,
        "returncode": rc,
    }


def _check_js_syntax(html_text: str) -> tuple[bool, str]:
    """Run `node --check` on inline `<script>` blocks to verify zero JS syntax errors."""
    scripts = [m.group(1) for m in _SCRIPT_TAG_RE.finditer(html_text or "") if m.group(1).strip()]
    if not scripts:
        return False, "no_script_tag"
    if not shutil.which("node"):
        return True, "node_unavailable"
    combined_js = "\n;\n".join(scripts)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(combined_js)
        js_path = tf.name
    try:
        proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True, timeout=10)
        if proc.returncode == 0:
            return True, "js_syntax_valid"
        return False, f"js_syntax_error: {proc.stderr.strip().splitlines()[0][:120]}"
    finally:
        Path(js_path).unlink(missing_ok=True)


def score_single_shot_checks(case: dict, raw_response: str) -> tuple[dict, str]:
    """Run deterministic structural, JS-syntax, XML, and domain-subsystem checks on single-shot artifacts."""
    cid = case["id"]
    kind = case["artifact_kind"]
    artifact = extract_primary_artifact(raw_response, kind)
    lines = artifact.splitlines()
    matched: list[str] = []
    missed: list[str] = []

    def _chk(name: str, ok: bool) -> None:
        (matched if ok else missed).append(name)

    if kind == "svg_image":
        try:
            root = ET.fromstring(artifact)
            xml_ok = root.tag.endswith("svg")
        except Exception:
            root = None
            xml_ok = False
        _chk("strict_xml_valid_svg", xml_ok)
        _chk("has_defs_gradients_or_patterns", bool(re.search(r"<defs[\s\S]*?(?:Gradient|<pattern|<filter)", artifact, re.I)))
        shape_cnt = len(re.findall(r"<(?:path|circle|rect|polygon|polyline|line|ellipse)\b", artifact, re.I))
        _chk("rich_vector_geometry_40plus_primitives", shape_cnt >= 40)
        text_cnt = len(re.findall(r"<text\b", artifact, re.I))
        _chk("cartographic_labels_and_apparatus_12plus", text_cnt >= 12 and bool(re.search(r"viewBox", artifact)))
    else:
        has_html = bool(re.search(r"<!DOCTYPE\s+html|<html", artifact, re.I) and re.search(r"</html>", artifact, re.I))
        _chk("complete_self_contained_html_document", has_html and len(lines) >= 180)
        js_ok, _ = _check_js_syntax(artifact)
        _chk("node_js_syntax_valid_zero_stubs", js_ok and not _TODO_STUB_RE.search(artifact))
        has_events = len(re.findall(r"(?:addEventListener|onclick|oninput|onchange|onkeydown|onpointerdown|onmousedown)", artifact)) >= 2
        _chk("interactive_dom_event_wiring", has_events)

        # Case-specific deterministic subsystem check
        if cid == "APP01_webaudio_chiptune_daw":
            ok4 = all(
                re.search(p, artifact, re.I)
                for p in (r"AudioContext", r"BiquadFilter|createBiquadFilter", r"Analyser|getByte", r"RIFF|WAVE")
            )
            _chk("webaudio_filter_analyser_and_riff_wav_encoder", ok4)
        elif cid == "GAME01_echo7_firewatch_radar_console":
            ok4 = all(
                re.search(p, artifact, re.I)
                for p in (r"<canvas", r"AudioContext|createBuffer|BiquadFilter", r"\[STATIC", r"\bOver\.")
            )
            _chk("topo_canvas_vhf_audio_static_and_over_protocol", ok4)
        elif cid == "GAME02_silas_caravan_barter_rpg":
            ok4 = all(
                re.search(p, artifact, re.I)
                for p in (r"<svg", r"valence", r"arousal", r"barter_offer|gold_requested")
            )
            _chk("inline_svg_wares_affective_vector_and_barter_json", ok4)
        elif cid == "APP02_netfilter_tls_packet_workbench":
            ok4 = all(
                re.search(p, artifact, re.I)
                for p in (r"<canvas", r"DOCKER-USER", r"Flexible", r"default_server|SNI")
            )
            _chk("packet_canvas_docker_user_ssl_modes_and_sni_trace", ok4)
        elif cid == "SVG02_alchemical_astrolabe_codex":
            ok4 = all(
                re.search(p, artifact, re.I)
                for p in (r"<svg", r"envy", r"precipitate|meniscus", r"image/svg\+xml|\.svg")
            )
            _chk("rotatable_svg_astrolabe_meniscus_affective_and_export", ok4)
        elif cid == "APP03_reaction_diffusion_generative_atelier":
            ok4 = all(
                re.search(p, artifact, re.I)
                for p in (r"Float32Array", r"ImageData|putImageData", r"<canvas", r"toDataURL|image/png")
            )
            _chk("float32_gray_scott_solver_canvas_and_png_export", ok4)
        elif cid == "GAME03_ashworth_noir_interrogation":
            ok4 = all(
                re.search(p, artifact, re.I)
                for p in (r"<svg", r"11:15", r"Bordeaux|cellar", r"composure|suspicion|contradiction")
            )
            _chk("svg_manor_1115_watch_contradiction_and_composure_engine", ok4)

    total = len(matched) + len(missed)
    gt = {
        "passed": len(matched),
        "total": total,
        "rate": round(len(matched) / max(1, total), 4),
        "matched": matched,
        "missed": missed,
    }
    return gt, artifact


def score_multitool_workspace(case: dict, ws: Path, trace: dict) -> tuple[dict, str, str]:
    """Run independent post-execution compilers, XML checks & live subprocess verifiers on a multi-tool repo."""
    cid = case["id"]
    matched: list[str] = []
    missed: list[str] = []

    def _chk(name: str, ok: bool) -> None:
        (matched if ok else missed).append(name)

    all_files = sorted(
        p for p in ws.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith((".pyc", ".db", ".sqlite", ".db-wal", ".db-shm"))
    )
    py_files = [p for p in all_files if p.suffix == ".py"]
    js_files = [p for p in all_files if p.suffix == ".js"]
    svg_files = [p for p in all_files if p.suffix == ".svg"]
    html_files = [p for p in all_files if p.suffix == ".html"]

    # Check 1: Meaningful multi-tool agentic execution & modular repo layout
    _chk("multi_tool_agentic_workflow_and_modular_files", trace["tool_calls_count"] >= 10 and len(all_files) >= 6)

    # Check 2: Zero Python / JS syntax errors across entire workspace
    py_ok = bool(py_files)
    for pf in py_files:
        try:
            py_compile.compile(str(pf), doraise=True)
        except Exception:
            py_ok = False
            break
    js_ok = True
    if js_files and shutil.which("node"):
        for jf in js_files:
            r = subprocess.run(["node", "--check", str(jf)], capture_output=True, timeout=10)
            if r.returncode != 0:
                js_ok = False
                break
    _chk("all_python_and_js_modules_compile_cleanly", py_ok and js_ok)

    # Check 3: Strict XML-valid SVG artifact generated on disk
    valid_svg_content = ""
    for sf in svg_files:
        try:
            txt = sf.read_text(encoding="utf-8", errors="replace")
            root = ET.fromstring(txt)
            if root.tag.endswith("svg"):
                valid_svg_content = txt
                break
        except Exception:
            continue
    _chk("generated_strict_xml_valid_svg_artifact", bool(valid_svg_content))

    # Check 4: Live independent subprocess E2E / hidden acceptance suite
    e2e_ok = False
    e2e_note = ""
    try:
        if cid == "TOOL01_sqlite_jobqueue_observability_platform":
            vscript = (ws / "verify_e2e.py") if (ws / "verify_e2e.py").is_file() else next(ws.rglob("verify_e2e.py"), None)
            if vscript and vscript.is_file():
                p = subprocess.run([sys.executable, str(vscript)], cwd=str(vscript.parent), capture_output=True, text=True, timeout=60)
                e2e_ok = p.returncode == 0 and "ALL_E2E_CHECKS_PASSED" in p.stdout
                e2e_note = (p.stdout + "\n" + p.stderr).strip()[-350:]
        elif cid == "TOOL02_broken_incident_platform_forensic_repair":
            # Run independent hidden acceptance probe checking ALL 7 production defects!
            probe = (
                "import subprocess, sys, tempfile, xml.etree.ElementTree as ET\n"
                "from pathlib import Path\n"
                "from opsboard.auth import resolve_caller\n"
                "from opsboard.db import book_shift, connect_db, create_incident, delete_incident, list_incidents\n"
                "from opsboard.svg_timeline import render_timeline_svg\n"
                "assert resolve_caller({'X-Forwarded-User':'x','X-Forwarded-Role':'admin'}, 'sec') is None, 'spoof'\n"
                "assert resolve_caller({'X-Forwarded-User':'u','X-Forwarded-Role':'admin','X-Ops-Proxy-Secret':'sec'}, 'sec')['role']=='admin'\n"
                "td = tempfile.TemporaryDirectory(); db = Path(td.name)/'t.db'; c = connect_db(db)\n"
                "i1=create_incident(c,'A & B <C>','SEV1',10); i2=create_incident(c,'D','SEV2',20); i3=create_incident(c,'E','SEV3',30)\n"
                "p1=list_incidents(c,0,2); assert [x['id'] for x in p1['items']]==[i1,i2]\n"
                "p2=list_incidents(c,p1['next_cursor'],2); assert [x['id'] for x in p2['items']]==[i3], f'cursor:{p2}'\n"
                "assert delete_incident(c,i3); assert len(list_incidents(c,0,10)['items'])==2, 'cache'\n"
                "book_shift(c,'t','a',100,200); book_shift(c,'t','b',200,300)\n"
                "failed=False\n"
                "try: book_shift(c,'t','m',120,180)\n"
                "except ValueError: failed=True\n"
                "assert failed, 'enclosed_overlap'\n"
                "ET.fromstring(render_timeline_svg(list_incidents(c,0,10)['items'],[]))\n"
                "rc = subprocess.run([sys.executable,'-m','opsboard.cli','--db',str(db),'add-incident','--title','x','--severity','BAD'],capture_output=True).returncode\n"
                "assert rc != 0, 'cli_rc'\n"
                "print('HIDDEN_7_BUG_SUITE_PASSED')\n"
            )
            p = subprocess.run([sys.executable, "-c", probe], cwd=str(ws), capture_output=True, text=True, timeout=30)
            e2e_ok = p.returncode == 0 and "HIDDEN_7_BUG_SUITE_PASSED" in p.stdout
            e2e_note = (p.stdout + "\n" + p.stderr).strip()[-350:]
        elif cid == "TOOL03_skyrim_tavern_rpg_engine_and_fuzzer":
            fscript = (ws / "fuzz_verify.py") if (ws / "fuzz_verify.py").is_file() else next(ws.rglob("fuzz_verify.py"), None)
            if fscript and fscript.is_file():
                p = subprocess.run([sys.executable, str(fscript)], cwd=str(fscript.parent), capture_output=True, text=True, timeout=60)
                e2e_ok = p.returncode == 0 and "PASSED" in p.stdout.upper()
                e2e_note = (p.stdout + "\n" + p.stderr).strip()[-350:]
        elif cid == "TOOL04_docs_compiler_bm25_and_svg_diagrams":
            vscript = (ws / "verify_site.py") if (ws / "verify_site.py").is_file() else next(ws.rglob("verify_site.py"), None)
            if vscript and vscript.is_file():
                base_root = vscript.parent
                p = subprocess.run([sys.executable, str(vscript)], cwd=str(base_root), capture_output=True, text=True, timeout=60)
                dist_html = list((base_root / "dist").rglob("*.html")) if (base_root / "dist").exists() else []
                e2e_ok = p.returncode == 0 and len(dist_html) >= 5 and (base_root / "dist" / "search_index.json").is_file()
                e2e_note = (p.stdout + "\n" + p.stderr).strip()[-350:]
    except Exception as exc:
        e2e_note = f"e2e_exception: {exc}"
    _chk("live_e2e_verification_and_edge_contracts_pass", e2e_ok)

    # Assemble a comprehensive inspectable dossier + visual preview for viewer.html and blind judge
    total_loc = 0
    file_summaries: list[str] = []
    key_snippets: list[str] = []
    for fp in all_files:
        rel = fp.relative_to(ws)
        try:
            txt = fp.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        loc = len(txt.splitlines())
        total_loc += loc
        file_summaries.append(f"  - `{rel}` ({loc} lines)")
        if fp.suffix in {".py", ".js", ".html"} and len(key_snippets) < 7:
            key_snippets.append(f"### File: `{rel}` ({loc} lines)\n```{fp.suffix.lstrip('.')}\n{txt[:2600]}\n```")

    timeline_preview = "\n".join(
        f"  {t['step']:2d}. [{t['tool']:5s}] {t['target']}" for t in trace["tool_timeline"][:45]
    )
    if len(trace["tool_timeline"]) > 45:
        timeline_preview += f"\n  ... (+{len(trace['tool_timeline']) - 45} more tool calls)"

    dossier = (
        f"## Multi-Tool Agentic Execution Summary\n"
        f"- **Total Tool Calls**: `{trace['tool_calls_count']}` (`{trace['tool_breakdown']}`) across `{trace['num_turns']}` agent turns\n"
        f"- **Repository Footprint**: `{len(all_files)}` files, `{total_loc}` total lines of code/markup\n"
        f"- **Independent E2E Verification Output**: `{e2e_note or 'n/a'}`\n\n"
        f"### Tool-Call Trace\n```text\n{timeline_preview}\n```\n\n"
        f"### Workspace File Tree\n" + "\n".join(file_summaries) + "\n\n"
        + (f"### Agent Final Report\n{trace['final_text']}\n\n" if trace["final_text"] else "")
        + "\n\n".join(key_snippets)
    )

    preview_artifact = valid_svg_content
    if not preview_artifact and html_files:
        preview_artifact = html_files[0].read_text(encoding="utf-8", errors="replace")[:45000]

    total = len(matched) + len(missed)
    gt = {
        "passed": len(matched),
        "total": total,
        "rate": round(len(matched) / max(1, total), 4),
        "matched": matched,
        "missed": missed,
    }
    return gt, dossier, preview_artifact


def judge_monumental_blind(
    case: dict,
    responses_by_cond: dict[str, str],
    gt_by_cond: dict[str, dict],
    meta_by_cond: dict[str, dict],
    judge_model: str = "sonnet",
) -> dict:
    """Blind randomized 4-way Sonnet evaluator inspecting full implementations & objective runtime receipts."""
    cid = case["id"]
    seed_int = int(hashlib.sha256(f"v09:{cid}".encode("utf-8")).hexdigest()[:8], 16)
    rng = random.Random(seed_int)
    conditions = list(responses_by_cond.keys())
    rng.shuffle(conditions)

    labels = [chr(ord("A") + i) for i in range(len(conditions))]
    label_to_cond = dict(zip(labels, conditions))
    cond_to_label = {v: k for k, v in label_to_cond.items()}
    is_persona = "persona" in case["cohort"]

    blocks = []
    for lbl in labels:
        c = label_to_cond[lbl]
        gt = gt_by_cond[c]
        meta = meta_by_cond[c]
        body = responses_by_cond[c]
        # Pass full untruncated implementations up to 48,000 chars (~12k tokens each) so 800-line apps are judged completely
        if len(body) > 48000:
            body_view = body[:34000] + "\n\n/* ... [middle lines omitted for judge window] ... */\n\n" + body[-14000:]
        else:
            body_view = body
        receipt = (
            f"[Automated Runtime Verification Receipt: {gt['passed']}/{gt['total']} passed "
            f"(passed={gt['matched']}, failed={gt['missed']}) | "
            f"lines={meta.get('artifact_lines', 0)} | tool_calls={meta.get('tool_calls_count', 0)}]"
        )
        blocks.append(f"--- CANDIDATE {lbl} ---\n{receipt}\n{body_view}")

    winner_opts = " | ".join(f'"{l}"' for l in [*labels, "tie"])
    schema_rows = ",\n".join(
        f'  "{l}": {{"invariant_rigor": 1-5, "actionability": 1-5, "scope_fidelity": 1-5}}'
        for l in labels
    )
    rubric = (
        "1. invariant_rigor: Complete subsystem correctness, zero runtime/syntax/XML failures in the verification receipt, edge-case handling, and (for persona/game builds) authentic diegetic character/world mechanics.\n"
        "2. actionability: Richness, interactivity, visual/UI polish, clean architecture, and zero stubbed/unwired features.\n"
        "3. scope_fidelity: Fulfills 100% of requested subsystems, schemas, exports, and verification gates cleanly."
    )
    judge_prompt = (
        "You are a strict, impartial principal software, interactive-systems, and graphics evaluator.\n"
        f"Evaluate {len(labels)} anonymized implementations ({', '.join(labels)}) built for the specification below"
        + (" (incorporating diegetic persona/game design)." if is_persona else ".") + "\n"
        f"Rate each candidate 1-5 on:\n{rubric}\n\n"
        f"Choose the single strongest implementation overall: {winner_opts}.\n"
        "Return ONLY valid JSON matching:\n{\n"
        f"{schema_rows},\n"
        f'  "winner": {winner_opts},\n'
        '  "rationale": "one concise sentence"\n}\n\n'
        f"TASK SPECIFICATION:\n{case['task_prompt']}\n\n" + "\n\n".join(blocks)
    )

    parsed = None
    judge_ms = 0.0
    for attempt in range(3):
        try:
            raw_out, judge_ms = call_target_llm(judge_prompt, model=judge_model, timeout=240.0)
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_out.strip(), flags=re.I | re.S)
            m = re.search(r"\{.*\}", cleaned, re.S)
            if m:
                parsed = json.loads(m.group(0))
                break
        except Exception:
            time.sleep(2.0)

    if not parsed:
        return {
            "order": label_to_cond,
            "scores": {c: {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3} for c in conditions},
            "winner": "tie",
            "rationale": "judge_timeout_or_parse_error",
            "judge_latency_ms": round(judge_ms, 2),
        }

    scores_by_cond = {}
    for cond, lbl in cond_to_label.items():
        e = parsed.get(lbl, {})
        scores_by_cond[cond] = {
            "invariant_rigor": int(e.get("invariant_rigor", 3)),
            "actionability": int(e.get("actionability", 3)),
            "scope_fidelity": int(e.get("scope_fidelity", 3)),
        }
    raw_w = str(parsed.get("winner", "tie")).strip().upper()
    win_cond = label_to_cond.get(raw_w, "tie") if raw_w in label_to_cond else "tie"
    return {
        "order": label_to_cond,
        "scores": scores_by_cond,
        "winner": win_cond,
        "rationale": str(parsed.get("rationale", "")).strip(),
        "judge_latency_ms": round(judge_ms, 2),
    }


def eval_monumental_case(case: dict, cue_cfg: Config, judge_model: str = "sonnet") -> dict:
    """Run all 4 conditions on one monumental or 30+ tool-call case via `claude` CLI."""
    cid = case["id"]
    target_model = case["target_model"]
    mode = case["mode"]
    task_t = case["task_prompt"]
    persona_p = case.get("persona_prefix") or EXPERT_PERSONA_PREFIX

    cfg_on = Config(**cue_cfg.to_dict())
    cfg_on.cache_enabled = False
    cfg_pp = Config(**cue_cfg.to_dict())
    cfg_pp.cache_enabled = False

    primer_on = prime_prompt(task_t, config=cfg_on)
    primer_pp = prime_prompt(f"{persona_p}{task_t}", config=cfg_pp)

    def _run_arm(cond: str) -> tuple[str, dict]:
        prompt_sent, p_res = build_4way_prompt(case, cond, cfg_on, prebuilt_on=primer_on, prebuilt_pp=primer_pp)
        cue_dict = (
            {
                "cues": p_res.cues,
                "injected_text": p_res.injected_text,
                "recap_text": p_res.recap_text,
                "archetype": p_res.archetype,
                "tier": p_res.tier,
                "approx_tokens": p_res.approx_tokens,
                "latency_ms": round(p_res.latency_ms, 2),
                "source": p_res.source,
                "spec": p_res.spec,
            }
            if p_res is not None
            else None
        )

        if mode == "single_shot":
            raw_resp, lat_ms = call_claude_single_shot(prompt_sent, model=target_model)
            gt, clean_artifact = score_single_shot_checks(case, raw_resp)
            art_lines = len(clean_artifact.splitlines())
            return cond, {
                "condition": cond,
                "prompt_sent": prompt_sent,
                "response_text": clean_artifact,
                "preview_kind": case["artifact_kind"],
                "preview_content": clean_artifact[:65000],
                "model_latency_ms": round(lat_ms, 2),
                "word_count": len(clean_artifact.split()),
                "artifact_lines": art_lines,
                "tool_calls_count": 0,
                "tool_breakdown": {},
                "ground_truth": gt,
                "invariant_hits": gt["passed"],
                "invariant_total": gt["total"],
                "invariant_hit_rate": gt["rate"],
                "matched_invariants": gt["matched"],
                "missed_invariants": gt["missed"],
                "persona_theater_hits": len(PERSONA_THEATER_RE.findall(raw_resp)),
                "novel_terms": novel_term_count(clean_artifact, task_t),
                "brief_uptake": round(brief_uptake(clean_artifact, p_res.cues), 3) if (p_res and p_res.cues) else 0.0,
                "cue_result": cue_dict,
            }

        # Multi-tool isolated workspace execution
        ws_root = Path(tempfile.mkdtemp(prefix=f"cue_mt_{cid}_{cond}_"))
        try:
            if case.get("seed_fixture") == "broken_incident_repo":
                seed_broken_incident_repo(ws_root)
            trace = call_claude_multitool_workspace(prompt_sent, model=target_model, workspace_dir=ws_root)
            gt, dossier, preview_art = score_multitool_workspace(case, ws_root, trace)
            p_kind = "svg_image" if preview_art.lstrip().startswith("<svg") else ("html_app" if "<html" in preview_art.lower() else "none")
            return cond, {
                "condition": cond,
                "prompt_sent": prompt_sent,
                "response_text": dossier,
                "preview_kind": p_kind,
                "preview_content": preview_art[:65000] if preview_art else "",
                "model_latency_ms": round(trace["latency_ms"], 2),
                "word_count": len(dossier.split()),
                "artifact_lines": len(dossier.splitlines()),
                "tool_calls_count": trace["tool_calls_count"],
                "num_agent_turns": trace["num_turns"],
                "tool_breakdown": trace["tool_breakdown"],
                "ground_truth": gt,
                "invariant_hits": gt["passed"],
                "invariant_total": gt["total"],
                "invariant_hit_rate": gt["rate"],
                "matched_invariants": gt["matched"],
                "missed_invariants": gt["missed"],
                "persona_theater_hits": len(PERSONA_THEATER_RE.findall(dossier)),
                "novel_terms": novel_term_count(dossier, task_t),
                "brief_uptake": round(brief_uptake(dossier, p_res.cues), 3) if (p_res and p_res.cues) else 0.0,
                "cue_result": cue_dict,
            }
        finally:
            shutil.rmtree(ws_root, ignore_errors=True)

    # Run 2 arms concurrently at a time so 900-line streams never starve behind proxy concurrency limits
    with ThreadPoolExecutor(max_workers=2) as arm_pool:
        futs = [arm_pool.submit(_run_arm, c) for c in CONDITIONS_4WAY]
        run_dicts = dict(f.result() for f in futs)

    responses = {c: run_dicts[c]["response_text"] for c in CONDITIONS_4WAY}
    gts = {c: run_dicts[c]["ground_truth"] for c in CONDITIONS_4WAY}
    metas = {
        c: {
            "artifact_lines": run_dicts[c]["artifact_lines"],
            "tool_calls_count": run_dicts[c]["tool_calls_count"],
        }
        for c in CONDITIONS_4WAY
    }
    judge_res = judge_monumental_blind(case, responses, gts, metas, judge_model=judge_model)

    return {
        "id": cid,
        "title": case["title"],
        "cohort": case["cohort"],
        "mode": mode,
        "artifact_kind": case["artifact_kind"],
        "target_model": target_model,
        "source_platform": case["source_platform"],
        "reddit_url": case.get("reddit_url", ""),
        "prompt": task_t,
        "persona_prompt": f"{persona_p}{task_t}" if case.get("persona_prefix") else "",
        "words": len(task_t.split()),
        "runs": run_dicts,
        "judge": judge_res,
    }


def summarize_results(rows: list[dict], cfg: Config) -> dict:
    wins = Counter(r["judge"]["winner"] for r in rows)
    total = len(rows)
    cond_stats = {}
    for c in CONDITIONS_4WAY:
        gt_p = sum(r["runs"][c]["invariant_hits"] for r in rows)
        gt_t = sum(r["runs"][c]["invariant_total"] for r in rows)
        tools_list = [r["runs"][c]["tool_calls_count"] for r in rows if r["mode"] == "multitool"]
        cond_stats[c] = {
            "wins": wins.get(c, 0),
            "win_rate_pct": round(100.0 * wins.get(c, 0) / max(1, total), 1),
            "ground_truth_passed": gt_p,
            "ground_truth_total": gt_t,
            "ground_truth_pct": round(100.0 * gt_p / max(1, gt_t), 1),
            "mean_lines": round(statistics.mean(r["runs"][c]["artifact_lines"] for r in rows), 1),
            "mean_words": round(statistics.mean(r["runs"][c]["word_count"] for r in rows), 1),
            "mean_multitool_calls": round(statistics.mean(tools_list), 1) if tools_list else 0.0,
            "mean_novel_terms": round(statistics.mean(r["runs"][c]["novel_terms"] for r in rows), 1),
            "judge": {
                k: round(statistics.mean(r["judge"]["scores"][c][k] for r in rows), 2)
                for k in ("invariant_rigor", "actionability", "scope_fidelity")
            },
        }
        j = cond_stats[c]["judge"]
        j["mean_score"] = round((j["invariant_rigor"] + j["actionability"] + j["scope_fidelity"]) / 3.0, 2)

    return {
        "version": "0.9.0",
        "backend": cfg.backend,
        "compiler_model": cfg.model,
        "total_cases": total,
        "single_shot_cases": sum(1 for r in rows if r["mode"] == "single_shot"),
        "multitool_cases": sum(1 for r in rows if r["mode"] == "multitool"),
        "on_or_pp_wins": wins.get("cue_primer_on", 0) + wins.get("persona_plus_primer", 0),
        "on_or_pp_win_rate_pct": round(
            100.0 * (wins.get("cue_primer_on", 0) + wins.get("persona_plus_primer", 0)) / max(1, total), 1
        ),
        "conditions": cond_stats,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler-model", default="haiku")
    ap.add_argument("--judge-model", default="sonnet")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--cases", nargs="*", default=[])
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--out", default="evals/results/monumental_eval.json")
    args = ap.parse_args(argv)

    cfg = load_config()
    cfg.backend = "claude-cli"
    cfg.model = args.compiler_model
    cfg.cache_enabled = False

    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, dict] = {}
    if args.resume and out_path.is_file():
        for row in json.loads(out_path.read_text(encoding="utf-8")):
            existing[row["id"]] = row

    selected = [
        c for c in MONUMENTAL_CASES
        if (not args.cases or c["id"] in args.cases) and (c["id"] not in existing or bool(args.cases))
    ]
    print(
        f"Running {len(selected)}/{len(MONUMENTAL_CASES)} monumental & 30+ tool-call 4-way cases "
        f"(compiler=claude-cli/{args.compiler_model}, judge={args.judge_model}, workers={args.workers})...",
        flush=True,
    )

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(eval_monumental_case, c, cfg, args.judge_model): c for c in selected}
        for idx, fut in enumerate(as_completed(futs), 1):
            case = futs[fut]
            try:
                res = fut.result()
            except Exception as exc:
                print(f"  [{idx:2d}/{len(selected)}] {case['id']:44s} ERROR: {exc}", flush=True)
                continue
            existing[case["id"]] = res
            # Persist incrementally after every finished case
            ordered_now = [existing[c["id"]] for c in MONUMENTAL_CASES if c["id"] in existing]
            out_path.write_text(json.dumps(ordered_now, indent=2) + "\n", encoding="utf-8")

            r_on = res["runs"]["cue_primer_on"]
            r_pp = res["runs"]["persona_plus_primer"]
            r_pe = res["runs"]["expert_persona"]
            r_off = res["runs"]["baseline_off"]
            t_str = (
                f" tools(ON={r_on['tool_calls_count']},P+P={r_pp['tool_calls_count']},PE={r_pe['tool_calls_count']},OFF={r_off['tool_calls_count']})"
                if case["mode"] == "multitool"
                else f" lines(ON={r_on['artifact_lines']},P+P={r_pp['artifact_lines']},PE={r_pe['artifact_lines']},OFF={r_off['artifact_lines']})"
            )
            print(
                f"  [{idx:2d}/{len(selected)}] {case['id']:44s} [{case['target_model']:6s}] "
                f"GT(ON={r_on['invariant_hits']}/{r_on['invariant_total']},P+P={r_pp['invariant_hits']}/{r_pp['invariant_total']},"
                f"PE={r_pe['invariant_hits']}/{r_pe['invariant_total']},OFF={r_off['invariant_hits']}/{r_off['invariant_total']})"
                f"{t_str} -> WIN={res['judge']['winner']}",
                flush=True,
            )

    final_rows = [existing[c["id"]] for c in MONUMENTAL_CASES if c["id"] in existing]
    summary = summarize_results(final_rows, cfg)
    sum_path = out_path.with_name("monumental_summary.json")
    sum_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
