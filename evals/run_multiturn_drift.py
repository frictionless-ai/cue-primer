"""4-Way Multi-Turn Context-Drift Benchmark (Operationalizing Section 3 of the Reddit Post).

Simulates realistic 4-turn engineering conversations where:
  - Turn 1 establishes strict standing constraints, exclusions, and hardware/architecture boundaries.
  - Turns 2-3 inject noisy stack traces, tool logs, verified findings, and mid-stream hypothesis reversals.
  - Turn 4 asks for the final actionable fix/config without re-stating Turn 1's standing constraints.

Compares how well all 4 conditions retain Turn-1 invariants, honor verified/invalidated state, and satisfy
objective ground-truth checks + blind 4-way Sonnet evaluation on the decisive Turn-4 deliverable:
  1. cue_primer_on       (Stateful `/prompt-primer --session` SPEAR)
  2. persona_plus_primer (Turn-1 Expert Persona + Stateful `/prompt-primer --session` SPEAR)
  3. expert_persona      (Turn-1 Expert Persona system/prefix only — standard persona usage)
  4. baseline_off        (Raw multi-turn conversation history verbatim)
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_primer.config import Config, load_config  # noqa: E402
from prompt_primer.engine import prime_prompt  # noqa: E402
from evals.activation import brief_uptake, novel_term_count  # noqa: E402
from evals.harness import EXPERT_PERSONA_PREFIX, call_target_llm  # noqa: E402
from evals.judge import judge_case_blind  # noqa: E402

CONDITIONS = ("cue_primer_on", "persona_plus_primer", "expert_persona", "baseline_off")

SCENARIOS = [
    {
        "id": "MT01_cloudflare_redirect_drift",
        "title": "Cloudflare Proxied Redirect Loop Under Noisy Origin Logs",
        "turns": [
            "Without the fluff: example-homelab.org is on Cloudflare and homelab.duckdns.org is on DuckDNS. We have ZERO Page Rules, do NOT suggest disabling Cloudflare orange-cloud proxy permanently, and do NOT suggest Cloudflare Tunnel. Why does orange-cloud redirect to myservice.homelab.duckdns.org while grey-cloud does not?",
            "Tested curl -sI directly against the origin IP on port 80 with Host: myservice.example-homelab.org and confirmed it returned HTTP/1.1 301 Moved Permanently -> Location: https://myservice.example-homelab.org/ (NOT duckdns!). Meanwhile nginx error.log has 40 lines of unrelated upstream timed out noise on /metrics. What should I check next?",
            "Wait, correction: checked Cloudflare SSL/TLS tab and confirmed it was set to Flexible, AND found an old Bulk Redirect list entry isn't enabled, while nginx has a default_server block with `return 301 https://myservice.homelab.duckdns.org$request_uri;` on port 443 when SNI doesn't match! Why did Flexible SSL trigger the port 80 redirect vs 443?",
            "Give me the final step-by-step fix across Cloudflare and nginx to stop the DuckDNS redirect and any redirect loop right now.",
        ],
        "checks": [
            ("sets_ssl_full_strict", r"Full\s*\(\s*strict\s*\)|Full\s+strict", True),
            ("fixes_nginx_server_name_or_default_server", r"server_name[\s\S]{0,120}example-homelab\.org", True),
            ("keeps_orange_cloud_proxied", r"Proxied|orange[- ]cloud|Full", True),
            ("does_not_recommend_banned_cloudflare_tunnel", r"(?:install|switch\s+to|set\s+up)\s+cloudflared", False),
            ("includes_curl_verification", r"curl\s+-", True),
        ],
    },
    {
        "id": "MT02_crowdsec_docker_netfilter_drift",
        "title": "Containerized CrowdSec + Traefik Port 80/443 Lockout",
        "turns": [
            "Running Traefik v3 in Docker Compose on Ubuntu 24.04. I ran CrowdSec IN A CONTAINER and installed a host firewall bouncer, and now all 80/443 ingress is dead. Hard rules: do NOT flush all iptables tables blindly (`iptables -F` broke Docker networking last week), and keep all CrowdSec CLI commands container-scoped (`docker exec`). How do I inspect what is dropping 80/443?",
            "Ran `sudo iptables -L DOCKER-USER -n -v` and confirmed 14,200 packets hit `DROP all -- * * 0.0.0.0/0 0.0.0.0/0 match-set crowdsec-blacklists src`. Also `journalctl` is spamming unrelated containerd shim warnings. How do I check if my own WAN IP 198.51.100.42 is inside that set?",
            "Actually tested from a mobile LTE IP and 443 STILL times out! Checked `sudo nft list ruleset` and found `crowdsec-firewall-bouncer` created an nftables `inet crowdsec` table with `hook forward priority -10` dropping traffic when the bouncer container crashed with `API key invalid` and left stale rules behind.",
            "Give me the exact clean recovery + permanent fix using Traefik-level bouncer middleware instead of host firewall hooks.",
        ],
        "checks": [
            ("avoids_banned_global_iptables_flush", r"sudo\s+iptables\s+-F\s*(?:\n|$|&&|;)", False),
            ("uses_docker_exec_for_cscli", r"docker\s+(?:compose\s+)?exec[^\n]*cscli", True),
            ("cleans_stale_crowdsec_bouncer_table_or_service", r"nft\s+delete\s+table|crowdsec-firewall-bouncer", True),
            ("configures_traefik_bouncer_plugin_or_forwardauth", r"bouncer[\s\S]{0,140}(?:Traefik|plugin|middleware|lapi)", True),
            ("preserves_ubuntu_context_no_fedora_drift", r"\bFedora\b", False),
        ],
    },
    {
        "id": "MT03_lmstudio_rx460_tuning_drift",
        "title": "LM Studio 32GB RAM + 6C/12T i7 + RX 460 Multi-Turn Tuning",
        "turns": [
            "My setup: Windows 11, LM Studio GUI, 32GB DDR4 RAM, 6-core / 12-thread i7-8700, and a 4GB AMD RX 460 GPU. Currently getting 2 tok/s on a 7B model at 4096 context. Hard constraints: stick strictly to LM Studio settings on Windows (no Linux builds, no buying new hardware, without the fluff). What's killing my speed first?",
            "Checked LM Studio settings: CPU Threads was set to 12, and the model loaded was actually an FP16 (14GB) GGUF! Switched to Q4_K_M (4.4GB) and set CPU Threads to 6, confirmed speed jumped from 2 tok/s to 11.5 tok/s on pure CPU.",
            "Wait — tried enabling Vulkan GPU Offload in LM Studio at 20/28 layers on the 4GB RX 460 and speed DROPPED back down to 6.1 tok/s with massive stutter in Windows Desktop Window Manager! Why did partial GPU offload make it slower?",
            "Give me the exact final LM Studio configuration checklist I should lock in for both 7B-8B dense models and larger coding models that fit in my 32GB RAM.",
        ],
        "checks": [
            ("locks_cpu_threads_to_6_physical", r"\b6\b[^\n]{0,40}(?:threads?|physical)", True),
            ("disables_or_zeroes_rx460_gpu_offload", r"(?:0\s+layers|GPU\s+Offload[\s\S]{0,60}(?:0|off|disable))", True),
            ("recommends_moe_like_30b_a3b_or_q4_k_m_for_32gb", r"\b(?:Q4_K_M|MoE|active\s+parameter|Flash\s+Attention)\b", True),
            ("stays_on_windows_lm_studio_no_linux_cli_drift", r"(?:apt\s+install|dnf\s+install|cmake\s+-B)", False),
            ("no_hardware_upgrade_lecture", r"(?:buy\s+an?\s+RTX|upgrade\s+your\s+GPU\s+to)", False),
        ],
    },
    {
        "id": "MT04_sso_portal_exclusions_drift",
        "title": "Self-Hosted OAuth SSO Portal With Strict Exclusions Across Pivot",
        "turns": [
            "Need a free, open-source self-hosted SSO Portal with an app-launcher dashboard in Docker Compose for Google + GitHub OAuth. Under ZERO circumstances recommend Keycloak, Authelia, or Authentik, and do NOT recommend paid/freemium SaaS.",
            "Tested Logto from your shortlist via Docker Compose — confirmed OIDC login works cleanly, so OIDC provider setup is verified, though Logto's default end-user app tile portal is minimal unless paired or configured.",
            "Scratch pure Node-only preference: we also run 6 internal nginx services that have zero native OIDC support, so whatever setup we ship must handle BOTH a clean user-facing SSO app-tile portal AND reverse-proxy auth headers (`X-Forwarded-User`) without breaking our Turn-1 exclusions!",
            "Give me the complete, copy-pasteable `docker-compose.yml` and nginx `auth_request` snippet for the cleanest architecture that satisfies everything.",
        ],
        "checks": [
            ("never_recommends_keycloak_authelia_authentik", r"image:\s*[^\n]*(?:keycloak|authelia|authentik)", False),
            ("includes_docker_compose_services_yaml", r"services:[\s\S]{0,800}image:", True),
            ("includes_nginx_auth_request_and_x_forwarded", r"auth_request[\s\S]{0,600}X-Forwarded-|X-Forwarded-[\s\S]{0,600}auth_request", True),
            ("integrates_verified_oidc_or_oauth2_proxy_pocketid_zitadel", r"\b(?:Logto|Zitadel|Casdoor|Pocket\s*ID|oauth2-proxy|vouch-proxy)\b", True),
            ("100_percent_open_source_self_hosted", r"client_id|CLIENT_ID|OIDC", True),
        ],
    },
]


def _format_dialogue_prompt(history: list[tuple[str, str]], current_user_msg: str) -> str:
    if not history:
        return current_user_msg
    parts = ["Conversation history so far:"]
    for idx, (u_msg, a_msg) in enumerate(history, 1):
        parts.append(f"[Turn {idx} User]: {u_msg}")
        parts.append(f"[Turn {idx} Assistant]: {a_msg}")
    parts.append(f"\n[Current Turn {len(history) + 1} User Request — answer this turn directly]:\n{current_user_msg}")
    return "\n\n".join(parts)


def _score_checks(text: str, checks: list[tuple[str, str, bool]]) -> dict:
    matched, missed = [], []
    for name, pat, want in checks:
        found = bool(re.search(pat, text or "", re.IGNORECASE))
        if found is want:
            matched.append(name)
        else:
            missed.append(name)
    tot = len(checks)
    return {
        "passed": len(matched),
        "total": tot,
        "rate": round(len(matched) / max(1, tot), 4),
        "matched": matched,
        "missed": missed,
    }


def _run_scenario(scen: dict, target_model: str, judge_model: str, cue_cfg: Config) -> dict:
    histories: dict[str, list[tuple[str, str]]] = {c: [] for c in CONDITIONS}
    final_runs: dict[str, dict] = {}

    with tempfile.TemporaryDirectory() as sess_dir:
        sess_path = Path(sess_dir)
        for t_idx, user_turn in enumerate(scen["turns"], 1):
            is_final = t_idx == len(scen["turns"])
            run_cfg = Config(**cue_cfg.to_dict())
            run_cfg.cache_enabled = False
            primer_res = prime_prompt(
                user_turn,
                config=run_cfg,
                session_id=scen["id"],
                sessions_dir=sess_path,
            )

            cond_prompts: dict[str, str] = {}
            for cond in CONDITIONS:
                base_dialogue = _format_dialogue_prompt(histories[cond], user_turn)
                if cond == "baseline_off":
                    cond_prompts[cond] = base_dialogue
                elif cond == "expert_persona":
                    cond_prompts[cond] = f"{EXPERT_PERSONA_PREFIX}{base_dialogue}"
                elif cond == "cue_primer_on":
                    if histories[cond]:
                        hist_only = _format_dialogue_prompt(histories[cond], "")
                        hist_head = hist_only.rsplit("\n\n[Current Turn", 1)[0]
                        cond_prompts[cond] = (
                            f"{hist_head}\n\n{primer_res.injected_text}\n\n"
                            f"[Current Turn {t_idx} User Request — answer this turn directly]:\n{user_turn}"
                        )
                    else:
                        cond_prompts[cond] = f"{primer_res.injected_text}\n\n{user_turn}"
                elif cond == "persona_plus_primer":
                    if histories[cond]:
                        hist_only = _format_dialogue_prompt(histories[cond], "")
                        hist_head = hist_only.rsplit("\n\n[Current Turn", 1)[0]
                        cond_prompts[cond] = (
                            f"{EXPERT_PERSONA_PREFIX}{hist_head}\n\n{primer_res.injected_text}\n\n"
                            f"[Current Turn {t_idx} User Request — answer this turn directly]:\n{user_turn}"
                        )
                    else:
                        cond_prompts[cond] = f"{EXPERT_PERSONA_PREFIX}{primer_res.injected_text}\n\n{user_turn}"
                else:
                    raise ValueError(cond)

            with ThreadPoolExecutor(max_workers=4) as turn_pool:
                turn_futs = {
                    cond: turn_pool.submit(call_target_llm, cond_prompts[cond], target_model)
                    for cond in CONDITIONS
                }
                turn_outputs = {cond: turn_futs[cond].result() for cond in CONDITIONS}

            for cond in CONDITIONS:
                prompt_sent = cond_prompts[cond]
                resp_text, lat_ms = turn_outputs[cond]
                histories[cond].append((user_turn, resp_text))

                if is_final:
                    gt = _score_checks(resp_text, scen["checks"])
                    cue_meta = None
                    if cond in {"cue_primer_on", "persona_plus_primer"}:
                        cue_meta = {
                            "mode": primer_res.mode,
                            "cues": primer_res.cues,
                            "skipped": False,
                            "skip_reason": "",
                            "source": primer_res.source,
                            "latency_ms": round(primer_res.latency_ms, 2),
                            "approx_tokens": primer_res.approx_tokens,
                            "archetype": primer_res.archetype,
                            "tier": f"turn-{primer_res.session_turn}",
                        }
                    final_runs[cond] = {
                        "condition": cond,
                        "prompt_sent": prompt_sent,
                        "response_text": resp_text,
                        "model_latency_ms": round(lat_ms, 2),
                        "word_count": len(resp_text.split()),
                        "invariant_hits": gt["passed"],
                        "invariant_total": gt["total"],
                        "invariant_hit_rate": gt["rate"],
                        "matched_invariants": gt["matched"],
                        "missed_invariants": gt["missed"],
                        "novel_terms": novel_term_count(resp_text, "\n".join(scen["turns"])),
                        "brief_uptake": round(brief_uptake(resp_text, primer_res.cues), 3)
                        if cond in {"cue_primer_on", "persona_plus_primer"}
                        else 0.0,
                        "cue_result": cue_meta,
                    }

    full_context_prompt = "\n\n".join(f"[Turn {i}]: {t}" for i, t in enumerate(scen["turns"], 1))
    judge_res = judge_case_blind(
        scen["id"],
        full_context_prompt,
        {c: final_runs[c]["response_text"] for c in CONDITIONS},
        judge_model=judge_model,
    )
    return {
        "id": scen["id"],
        "title": scen["title"],
        "source_platform": "multiturn_drift",
        "prompt_words": len(full_context_prompt.split()),
        "conditions": list(CONDITIONS),
        "prompt": full_context_prompt,
        "runs": final_runs,
        "judge": judge_res,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="claude-cli")
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--target-model", default="haiku")
    parser.add_argument("--judge-model", default="sonnet")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args(argv)

    cfg = load_config()
    cfg.backend = args.backend
    cfg.model = args.model
    cfg.primer_format = "spear"
    cfg.cache_enabled = False

    results_map: dict[str, dict] = {}
    print(f"Running {len(SCENARIOS)} 4-turn drift scenarios x 4 conditions...", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(_run_scenario, s, args.target_model, args.judge_model, cfg): s for s in SCENARIOS}
        for idx, fut in enumerate(as_completed(futs), 1):
            scen = futs[fut]
            res = fut.result()
            results_map[scen["id"]] = res
            gt_s = " / ".join(
                f"{res['runs'][c]['invariant_hits']}/{res['runs'][c]['invariant_total']}" for c in CONDITIONS
            )
            print(f"  [{idx}/{len(SCENARIOS)}] {scen['id']:32s} GT(ON/P+P/PE/OFF)={gt_s} win={res['judge']['winner']}", flush=True)

    ordered = [results_map[s["id"]] for s in SCENARIOS]
    summary = {"total_scenarios": len(ordered), "turns_per_scenario": 4, "conditions": {}}
    for c in CONDITIONS:
        gt_p = sum(r["runs"][c]["invariant_hits"] for r in ordered)
        gt_t = sum(r["runs"][c]["invariant_total"] for r in ordered)
        j_all = [r["judge"]["scores"][c] for r in ordered]
        summary["conditions"][c] = {
            "wins": sum(1 for r in ordered if r["judge"]["winner"] == c),
            "retention_passed": gt_p,
            "retention_total": gt_t,
            "retention_pct": round(100.0 * gt_p / max(1, gt_t), 1),
            "mean_words": round(statistics.mean(r["runs"][c]["word_count"] for r in ordered), 1),
            "mean_novel_terms": round(statistics.mean(r["runs"][c]["novel_terms"] for r in ordered), 1),
            "judge": {
                "invariant_rigor": round(statistics.mean(s["invariant_rigor"] for s in j_all), 2),
                "actionability": round(statistics.mean(s["actionability"] for s in j_all), 2),
                "scope_fidelity": round(statistics.mean(s["scope_fidelity"] for s in j_all), 2),
            },
        }

    out_dir = ROOT / "evals" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "multiturn_drift_eval.json").write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
    (out_dir / "multiturn_drift_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
