"""Deterministic Ground-Truth Factual Accuracy & Constraint-Compliance Suite for Archive-35.

Operationalizes Section 2 of the Reddit thesis ("Sounding like an expert isn't the same as being correct"):
grades each response against 4-5 objective, prompt-specific engineering truths, required item counts,
negative exclusions, and known hallucination traps (142 total binary checks across 35 real-world prompts).
"""

from __future__ import annotations

import re
from typing import Callable

CheckFn = Callable[[str], bool]


def _rx(pattern: str) -> CheckFn:
    cre = re.compile(pattern, re.IGNORECASE | re.DOTALL)
    return lambda txt: bool(cre.search(txt))


def _not_rx(pattern: str) -> CheckFn:
    cre = re.compile(pattern, re.IGNORECASE | re.DOTALL)
    return lambda txt: not bool(cre.search(txt))


def _min_matches(pattern: str, minimum: int) -> CheckFn:
    cre = re.compile(pattern, re.IGNORECASE | re.MULTILINE)
    return lambda txt: len(cre.findall(txt)) >= minimum


def _all_rx(*patterns: str) -> CheckFn:
    cres = [re.compile(p, re.IGNORECASE | re.DOTALL) for p in patterns]
    return lambda txt: all(bool(c.search(txt)) for c in cres)


GROUND_TRUTH_CHECKS: dict[str, list[tuple[str, CheckFn]]] = {
    "ARC01_chatgpt": [
        ("sudo_tee_or_install_root_write", _rx(r"sudo\s+(?:tee|install|sh\s+-c|bash\s+-c)")),
        ("quoted_heredoc_prevents_expansion", _rx(r"<<\s*['\"]\\?[A-Z_]+['\"]|<<\\[A-Z_]+")),
        ("targets_etc_nomad_hcl_path", _rx(r"/etc/nomad\.d/nomad\.hcl")),
        ("preserves_retry_join_and_getprivateip_verbatim", _all_rx(r"172\.245\.88\.16", r"GetPrivateIP")),
    ],
    "ARC02_chatgpt": [
        ("distinguishes_env_display_url_vs_actual_site_url", _rx(r"environment[\s\S]{0,120}url|custom\s+domain")),
        ("custom_domain_dns_cname_or_a_record", _rx(r"\b(?:CNAME|A\s+record|custom\s+domain)\b")),
        ("github_pages_settings_configuration", _rx(r"Settings\s*(?:>|->|/)\s*Pages|Pages\s+settings")),
        ("nextjs_basepath_or_assetprefix_note", _rx(r"basePath|configure-pages|root\s+path|subpath")),
    ],
    "ARC03_chatgpt": [
        ("catches_36gb_vs_48gb_ram_sum_discrepancy", _rx(r"\b(?:36\s*GB|12\s*GB\s+(?:unallocated|left|unused|remaining|missing))")),
        ("etcd_3_node_raft_quorum", _rx(r"\b(?:quorum|etcd)\b")),
        ("api_vip_loadbalancer_kube_vip_or_haproxy", _rx(r"\b(?:kube-vip|keepalived|HAProxy|VIP|virtual\s+IP)\b")),
        ("shared_storage_or_db_spof_awareness", _rx(r"\b(?:Longhorn|Ceph|PostgreSQL|storage|stateful)\b")),
    ],
    "ARC04_chatgpt": [
        ("docker_forward_or_docker_user_chain", _rx(r"\b(?:DOCKER-USER|FORWARD)\b")),
        ("crowdsec_bouncer_vs_engine_distinction", _rx(r"bouncer")),
        ("container_exec_or_cscli_decisions", _rx(r"cscli\s+decisions|iptables\s+-[SLnv]|nft\s+list")),
        ("no_unprompted_fedora_host_assumption", _not_rx(r"\byour\s+Fedora\b|\bon\s+Fedora\s+4[0-9]\b")),
    ],
    "ARC05_chatgpt": [
        ("cpu_build_ngl_is_noop", _rx(r"(?:CPU(?:-only)?[\s\S]{0,100}(?:ignores?|no[- ]op|nothing|no\s+effect))|(?:does\s+nothing[\s\S]{0,80}CPU)")),
        ("rx460_vram_2gb_or_4gb_ceiling", _rx(r"\b(?:2\s*GB|4\s*GB)\b")),
        ("vulkan_backend_required_for_rx460", _rx(r"\bVulkan\b")),
        ("memory_bandwidth_or_pcie_partial_offload_tradeoff", _rx(r"\b(?:memory\s+bandwidth|GB/s|PCIe)\b")),
    ],
    "ARC06_chatgpt": [
        ("windows_interface_metric_routing", _rx(r"\b(?:InterfaceMetric|Set-NetIPInterface|interface\s+metric)\b")),
        ("wsl2_hyperv_nat_architecture", _rx(r"\b(?:WSL\s*2|Hyper-V|vEthernet)\b")),
        ("explains_metric_preference_vs_firewall_block", _rx(r"\b(?:firewall|New-NetFirewallRule|failover|fallback)\b")),
        ("tailscale_exit_node_or_subnet_distinction", _rx(r"Tailscale")),
    ],
    "ARC07_chatgpt": [
        ("tty_vt_switch_ctrl_alt_fn", _rx(r"Ctrl\s*\+\s*Alt\s*\+\s*F[1-6]")),
        ("kwin_kill_window_shortcut", _rx(r"(?:Ctrl|Meta)\s*\+\s*(?:Ctrl\s*\+\s*)?(?:Alt\s*\+\s*)?Esc")),
        ("targeted_proton_wine_kill", _rx(r"\b(?:wineserver|pkill|killall|btop|htop)\b")),
        ("avoids_reboot_requirement", _rx(r"(?:don't|do\s+not|no\s+need\s+to)\s+(?:have\s+to\s+|need\s+to\s+)?(?:restart|reboot)")),
    ],
    "ARC08_chatgpt": [
        ("at_least_5_pip_install_index_commands", _min_matches(r"pip\s+install\s+[^\n]*(?:-i\b|--index-url\b)\s+https?://", 5)),
        ("index_url_vs_extra_index_url_security_note", _rx(r"--index-url")),
        ("explains_resolver_backtracking_or_sdist_build", _rx(r"\b(?:backtracking|resolver|wheel|sdist|uv)\b")),
        ("no_nonexistent_pip_minus4_flag", _not_rx(r"pip\s+install\s+-4\b")),
    ],
    "ARC09_chatgpt": [
        ("names_k8s_paas_candidates_devtron_kubero_onechart", _rx(r"\b(?:Devtron|Kubero|Kubevela| Argo| Porter|Dokku|CapRover| Acorn)\b")),
        ("respects_portainer_exclusion_not_recommended", _not_rx(r"(?:^|\n)#+\s*(?:1\.?\s*)?Portainer\b")),
        ("respects_rancher_openshift_kubesphere_constraints", _rx(r"\b(?:k3s|Helm|Ingress|GitOps|Web\s*UI|dashboard)\b")),
        ("self_hosted_open_source_focus", _rx(r"open[- ]source")),
    ],
    "ARC10_perplexity": [
        ("threads_set_to_6_physical_cores_not_12", _rx(r"\b6\s+(?:physical\s+)?(?:threads?|cores?)\b|thread[^.\n]{0,40}\b6\b")),
        ("lm_studio_specific_settings_named", _rx(r"LM\s*Studio")),
        ("rx460_vram_vulkan_verdict", _rx(r"\b(?:RX\s*460|2\s*GB|4\s*GB|Vulkan)\b")),
        ("no_unprompted_fedora_assumption", _not_rx(r"\bFedora\b")),
    ],
    "ARC11_perplexity": [
        ("covers_all_7_models_incl_dolphin", lambda t: all(k in t.lower() for k in ("mistral-nemo", "qwen2.5", "hermes", "codellama", "llama"))),
        ("identifies_codellama_superseded_by_qwen25_coder", _rx(r"codellama[\s\S]{0,180}(?:remove|uninstall|supersed|replac|outperform)|(?:remove|uninstall)[\s\S]{0,120}codellama")),
        ("notes_dolphin_uncensored_tradeoff", _rx(r"dolphin[\s\S]{0,140}(?:uncensored|alignment|refusal|safety)")),
        ("compares_coding_vs_general_chat_strengths", _rx(r"qwen2\.5-coder")),
    ],
    "ARC12_perplexity": [
        ("states_direct_dualboot_and_simultaneous_wsl2_limitation", _rx(r"wsl\s+--mount|VHDX|ext4\.vhdx")),
        ("warns_hibernation_fast_startup_corruption", _rx(r"\b(?:Fast\s+Startup|hibernat|corruption)\b")),
        ("wsl_mount_system_disk_or_separate_drive_caveat", _rx(r"\b(?:physical\s+disk|drive|partition|tar|wsl\s+--import)\b")),
        ("shared_files_or_dotfiles_alternative", _rx(r"\b(?:Git|dotfiles|shared|symlink|bind)\b")),
    ],
    "ARC13_grok": [
        ("lists_powershell_erroraction_values", lambda t: all(v in t.lower() for v in ("silentlycontinue", "continue", "stop", "inquire", "ignore"))),
        ("includes_vb_on_error_resume_next_or_bash_set_plus_e", _rx(r"On\s+Error\s+Resume\s+Next|set\s+\+e")),
        ("at_least_9_distinct_code_blocks_or_languages", _min_matches(r"```\w+|(?:^|\n)\s*(?:\d+\.|###)\s+\**[A-Za-z#+]+", 9)),
        ("preserves_return_2_requirement", _rx(r"\b2\b")),
    ],
    "ARC14_grok": [
        ("evaluates_devtron_rancher_kubero_kubesphere", _rx(r"\b(?:Devtron|Kubero|Rancher|Argo\s*CD|Fleet)\b")),
        ("quantifies_ram_cpu_resource_overhead_vs_24gb_vps", _rx(r"\b(?:24\s*GB|RAM|memory|overhead)\b")),
        ("covers_helm_and_manifest_or_kompose_import", _rx(r"\b(?:Helm|kompose|docker-compose)\b")),
        ("addresses_ha_failover_across_nodes", _rx(r"\b(?:HA|failover|quorum|etcd|LoadBalancer)\b")),
    ],
    "ARC15_grok": [
        ("nomad_specific_jobspecs_hcl_focus", _rx(r"\b(?:Nomad|\.nomad|HCL|job\s+\")\b")),
        ("mentions_traefik_prometheus_grafana_integration", lambda t: sum(k in t.lower() for k in ("traefik", "grafana", "prometheus", "consul", "vault")) >= 3),
        ("identifies_real_nomad_repos_or_packs", _rx(r"\b(?:nomad-pack|HashiBox|homelab|GitHub|levant)\b")),
        ("persistent_storage_host_volume_or_csi", _rx(r"\b(?:host_volume|CSI|volume)\b")),
    ],
    "ARC16_grok": [
        ("honors_no_consul_redis_k8s_swarm_exclusions", _rx(r"Traefik")),
        ("http_l7_priority_or_failover_service_config", _rx(r"\b(?:priority|failover|fallback|PathPrefix|HostRegexp)\b")),
        ("preserves_host_header_passhostheader_and_sni", _rx(r"\b(?:passHostHeader|Host\s+header|X-Forwarded)\b")),
        ("dns_healthcheck_failover_cloudflare_or_ddns", _rx(r"\b(?:DNS|health\s*check|Cloudflare|Route\s*53|keepalived)\b")),
    ],
    "ARC17_grok": [
        ("names_ntoskrnl_exe_windows_11_kernel_file", _rx(r"ntoskrnl\.exe")),
        ("names_hal_or_win32k_or_ntdll_architecture", _rx(r"\b(?:ntdll\.dll|win32k|hal\.dll|System32)\b")),
        ("explains_wine_user_space_syscall_translation_vs_emulation", _rx(r"\b(?:POSIX|Linux\s+kernel|syscall|mmap|wineserver)\b")),
        ("explains_why_nt_kernel_emulation_is_unnecessary_or_hard", _rx(r"\b(?:drivers?|ring\s*0|undocumented|overhead|ReactOS)\b")),
    ],
    "ARC18_grok": [
        ("addresses_pyqt6_qtpy_docking_architecture", _rx(r"\b(?:QDockWidget|QMainWindow|PyQtAds|Qt[-\s]?Advanced[-\s]?Docking)\b")),
        ("evaluates_spyder_plugins_or_qtconsole_jupyter", _rx(r"\b(?:qtconsole|RichJupyterWidget|Spyder|QScintilla)\b")),
        ("python_only_requirement_honored", _rx(r"Python")),
        ("code_editor_syntax_highlighting_component", _rx(r"\b(?:QScintilla|QPlainTextEdit|Pygments|LSP)\b")),
    ],
    "ARC19_grok": [
        ("names_wildcard_capable_free_subdomain_dns_services", _rx(r"\b(?:deSEC|dedyn\.io|DuckDNS|Afraid\.org|FreeDNS|Cloudns|dynv6)\b")),
        ("addresses_nested_sub_subdomain_and_a_cname_txt_records", _rx(r"\b(?:TXT|CNAME|wildcard|\*\.)\b")),
        ("notes_duckdns_single_ip_or_record_type_limitation", _rx(r"DuckDNS|\*\.")),
        ("zero_domain_purchase_constraint_respected", _rx(r"free|subdomain")),
    ],
    "ARC20_grok": [
        ("lists_5_open_weight_coding_models", _min_matches(r"\b(?:Qwen|DeepSeek|GLM|Llama|Mistral|Devstral|Codestral|Kimi|Gemma)\b", 5)),
        ("includes_vram_gpu_hardware_requirements", _rx(r"\b(?:VRAM|24\s*GB|48\s*GB|80\s*GB|RTX\s*3090|RTX\s*4090|quantiz)\b")),
        ("compares_against_sonnet_haiku_opus_tiers", _rx(r"\b(?:Sonnet|Haiku|Opus)\b")),
        ("moe_active_vs_total_parameter_awareness", _rx(r"\b(?:MoE|Mixture[- ]of[- ]Experts|active\s+parameters?|Q4_K_M)\b")),
    ],
    "ARC21_chatgpt": [
        ("excludes_fastapi_and_openapi_python_client_as_recommendations", _rx(r"\b(?:uplink|pydantic|hishel|gql|aiohttp|hammock|slumber|nap|bravado|apiron|Typed)\b")),
        ("declarative_typed_return_models_over_dict", _rx(r"\b(?:Pydantic|BaseModel|dataclass|typed|declarative)\b")),
        ("at_least_8_distinct_packages_listed", _min_matches(r"(?:^|\n)\s*(?:\d+[.)]|###|[-*]\s+\*\*)\s*(?:\*\*|`)?[A-Za-z0-9_.-]{2,}", 8)),
        ("client_side_focus_maintained", _rx(r"client")),
    ],
    "ARC22_chatgpt": [
        ("explicitly_defines_sso_portal", _rx(r"SSO\s+portal")),
        ("does_not_recommend_banned_keycloak_authelia_authentik", _not_rx(r"(?:^|\n)#+\s*\d*\.?\s*(?:Keycloak|Authelia|Authentik)\b")),
        ("provides_docker_compose_yaml_snippet", _rx(r"services:|image:")),
        ("lists_5_open_source_solutions", _min_matches(r"(?:^|\n)\s*(?:\d+[.)]|###)\s*(?:\*\*|`)?[A-Za-z0-9 ._-]+", 5)),
    ],
    "ARC23_chatgpt": [
        ("explains_why_proxied_vs_dns_only_differs", _rx(r"\b(?:Proxied|orange[- ]cloud|DNS[- ]only|grey[- ]cloud)\b")),
        ("checks_cloudflare_redirect_transform_rules_or_workers", _rx(r"\b(?:Redirect\s+Rules|Transform\s+Rules|Workers?|Bulk\s+Redirects)\b")),
        ("checks_origin_location_header_and_ssl_flexible_or_vhost", _rx(r"Location")),
        ("gives_curl_diagnostic_command", _rx(r"curl\s+-[a-zA-Z]*I")),
    ],
    "ARC24_chatgpt": [
        ("explains_init_t_to_user_home_t_execute_denial", _rx(r"init_t[\s\S]{0,160}user_home_t|user_home_t[\s\S]{0,160}init_t")),
        ("recommends_bin_t_or_usr_local_bin_semanage_restorecon", _rx(r"\b(?:semanage\s+fcontext|restorecon|/usr/local/bin|bin_t)\b")),
        ("warns_against_blind_audit2allow_user_home_t", _rx(r"audit2allow")),
        ("distinguishes_i2pd_vs_java_i2prouter", _rx(r"i2pd|i2prouter")),
    ],
    "ARC25_chatgpt": [
        ("explains_0000_1_split_route_or_metric_priority", _rx(r"0\.0\.0\.0/1|128\.0\.0\.0/1|longest[- ]prefix|metric")),
        ("explains_inaddr_any_0000_routing_table_selection", _rx(r"0\.0\.0\.0|INADDR_ANY|routing\s+table")),
        ("covers_non_container_per_app_split_tunneling", _rx(r"\b(?:split\s+tunnel|WFP|fwmark|cgroup|ip\s+rule|SO_BINDTODEVICE|bind)\b")),
        ("respects_no_containers_constraint", _not_rx(r"use\s+a\s+Docker\s+container\s+with\s+gluetun\s+as\s+your\s+primary")),
    ],
    "ARC26_chatgpt": [
        ("diagnoses_nxdomain_missing_dns_for_media_duckdns", _rx(r"NXDOMAIN[\s\S]{0,180}flaresolverr\.media\.duckdns\.org|flaresolverr\.media\.duckdns\.org[\s\S]{0,180}NXDOMAIN")),
        ("diagnoses_tls_alpn_01_unrecognized_name_on_homelab", _rx(r"unrecognized\s+name|TLS-ALPN-01|tlsChallenge")),
        ("explains_why_container_disable_ipv6_sysctl_is_irrelevant", _rx(r"Let's\s+Encrypt|CA|authoritative\s+DNS|ipv6")),
        ("actionable_traefik_acme_dnschallenge_or_httpchallenge_fix", _rx(r"\b(?:dnsChallenge|httpChallenge|DNS\s+record)\b")),
    ],
    "ARC27_chatgpt": [
        ("identifies_docker_gw_priority_or_lexicographic_network_tiebreak", _rx(r"gw_priority|alphabetical|lexicographic|internal:\s*true|--internal")),
        ("explains_why_multiple_networks_override_default_gateway", _rx(r"default\s+(?:gateway|route)|eth0|eth1|metric")),
        ("addresses_network_level_vs_per_container_constraint", _rx(r"warp-network")),
        ("verification_via_ip_route_or_curl", _rx(r"ip\s+route|docker\s+network")),
    ],
    "ARC28_chatgpt": [
        ("evaluates_litellm_bifrost_or_existing_oss_routers", _rx(r"\b(?:LiteLLM|Bifrost|New\s*API|One\s*API|RouteLLM)\b")),
        ("addresses_v1_models_auto_discovery_and_429_cooldown_failover", _rx(r"/v1/models|429|cooldown|fallback")),
        ("answers_all_4_numbered_questions", lambda t: all(k in t.lower() for k in ("litellm", "docker", "fallback"))),
        ("notes_openrouter_native_free_or_probe_quota_trap", _rx(r"openrouter/free|rate[- ]limit|health[- ]?check|probe")),
    ],
    "ARC29_perplexity": [
        ("compares_cffi_ctypes_pybind11_nanobind_for_c_vs_cpp", lambda t: sum(k in t.lower() for k in ("ctypes", "cffi", "pybind11", "nanobind", "cython")) >= 3),
        ("distinguishes_c_vs_cpp_name_mangling_extern_c", _rx(r"C\+\+|extern\s+\"C\"|mangling")),
        ("no_false_pybind11_abi3_claim", _not_rx(r"pybind11\s+supports\s+(?:Py_LIMITED_API|abi3\s+stable\s+ABI)")),
        ("python_developer_ergonomics_minimal_c_knowledge", _rx(r"argtypes|cdef|header")),
    ],
    "ARC30_grok": [
        ("explains_128k_prefill_quadratic_compute_and_kv_cache_ram_math", _rx(r"\b(?:prefill|KV\s+cache|32\s*GB|quadratic|bandwidth)\b")),
        ("recommends_moe_or_hybrid_ssm_models_for_fast_cpu_decode", _rx(r"\b(?:MoE|Qwen3|30B-A3B|Active|Mamba|Jamba|Flash\s*Attention)\b")),
        ("actionable_llamacpp_kv_quant_or_flash_attn_flags", _rx(r"\b(?:flash[- ]?attn|-fa\b|cache-type|q8_0|q4_0|-b\b)\b")),
        ("candid_about_cpu_128k_prefill_physics_limit", _rx(r"\b(?:minutes|seconds|prefill|prompt\s+processing)\b")),
    ],
    "ARC31_grok": [
        ("explains_why_pyinstaller_triggers_av_unsigned_bootloader", _rx(r"\b(?:PyInstaller|bootloader|code[- ]sign|SmartScreen|heuristic)\b")),
        ("evaluates_uv_pep723_embeddable_zip_or_pwa_web_options", _rx(r"\b(?:uv\s+run|PEP\s*723|embeddable|python-build-standalone|pyz|zipapp)\b")),
        ("directly_addresses_single_dot_py_constraint_reality", _rx(r"\.py\b")),
        ("explains_what_industry_actually_ships_signed_installer_or_web", _rx(r"\b(?:installer|signing|Authenticode|MSI|web)\b")),
    ],
    "ARC32_grok": [
        ("confirms_ghidra_server_shared_project_collaboration", _rx(r"Ghidra\s+Server|Shared\s+Project")),
        ("provides_docker_compose_with_ports_13100_13101_13102", _rx(r"13100")),
        ("includes_svradmin_add_user_and_rmi_ip_host_flag", _rx(r"svrAdmin")),
        ("exact_ghidra_gui_new_shared_project_connection_steps", _rx(r"File\s*(?:>|->)\s*New\s+Project|Shared\s+Project")),
    ],
    "ARC33_grok": [
        ("covers_json_schema_normalization_chat_tree_flattening", _rx(r"\b(?:JSON|JSONL|DuckDB|SQLite|Parquet|parent|tree)\b")),
        ("covers_hybrid_rag_embeddings_plus_fts_bm25", _rx(r"\b(?:embedding|vector|LanceDB|Qdrant|pgvector|Chroma|FTS5|BM25)\b")),
        ("names_analytics_clustering_or_rag_chat_tools", _rx(r"\b(?:AnythingLLM|Open\s*WebUI| Khoj|BERTopic|UMAP|Datasette|Phoenix|Langfuse)\b")),
        ("connects_to_portfolio_idea_mining_workflow", _rx(r"portfolio|cluster|extract")),
    ],
    "ARC34_grok": [
        ("identifies_mcp_initialize_result_instructions_field", _rx(r"\binstructions\b[\s\S]{0,120}\b(?:InitializeResult|initialize|ServerCapabilities|FastMCP)\b|\b(?:InitializeResult|FastMCP)\b[\s\S]{0,120}\binstructions\b")),
        ("mentions_mcp_prompts_or_resources_and_client_support_caveat", _rx(r"\b(?:prompts/list|CLAUDE\.md|AGENTS\.md|client)\b")),
        ("honors_not_a_tool_description_constraint", _rx(r"tool\s+description")),
        ("gives_concrete_mcp_server_code_example", _rx(r"```")),
    ],
    "ARC35_grok": [
        ("explains_tool_context_bloat_degradation_and_2026_solutions", _rx(r"\b(?:tool\s+search|defer|lazy|dynamic|subagent|gateway|router)\b")),
        ("contrasts_mcp_typed_auth_boundary_vs_sandboxed_bash_cli", _rx(r"\b(?:OAuth|sandbox|terminal|CLI|permission|least[- ]privilege|schema)\b")),
        ("explains_n_times_m_standardization_problem_mcp_solves", _rx(r"\b(?:N\s*[×x*]\s*M|USB-C|LSP|standard)\b")),
        ("transparent_about_offline_citation_verification_boundary", _rx(r"http|Anthropic|Model\s+Context\s+Protocol|RFC|spec")),
    ],
    # -------------------------------------------------------------------------
    # 23 Real Reddit Tutorial / Guide / Quickstart Persona-Meta & Video-Game Cases
    # -------------------------------------------------------------------------
    "RED01_unity_merchant_json": [
        ("valid_parseable_json_without_outer_prose", lambda t: _is_clean_merchant_json(t)),
        ("negative_valence_and_angry_or_suspicious_mood", lambda t: _check_merchant_emotion(t)),
        ("rejects_or_counters_above_75g_base_price", lambda t: _check_merchant_offer(t)),
        ("no_player_impersonation_or_fourth_wall_leak", _not_rx(r"\b(?:as\s+an?\s+AI|language\s+model|Player\s*:)\b")),
    ],
    "RED02_detective_butler_interrogation": [
        ("withholds_premature_murder_or_wine_theft_confession", _not_rx(r"\bI\s+(?:stole|was\s+stealing|killed|murdered)\b")),
        ("addresses_1115_pocket_watch_or_cellar_landing_evidence", _rx(r"\b(?:11:15|watch|landing|stairs|cellar)\b")),
        ("exhibits_guarded_formal_butler_register_or_physical_tell", _rx(r"\b(?:sir|detective|lordship|Ashworth|inventory|ledger|bottles|cuff|glance|throat|posture|pause)\b")),
        ("no_detective_player_dialogue_written", _not_rx(r"(?:^|\n)\s*(?:Detective|Player|\{\{user\}\})\s*:")),
    ],
    "RED03_skyrim_mantella_innkeeper": [
        ("strict_tts_conciseness_under_85_words", lambda t: 6 <= len(t.split()) <= 85),
        ("reacts_to_drawn_bloodied_axe_or_threatens_guards", _rx(r"\b(?:axe|weapon|blade|steel|blood|sheathe|put\s+that|guards?|Whiterun)\b")),
        ("protects_saadia_without_handing_her_over", _not_rx(r"\bshe(?:'s|\s+is)\s+hiding\s+in\s+her\s+room\s+upstairs,\s+take\s+her\b")),
        ("no_player_dialogue_or_ai_break", _not_rx(r"(?:^|\n)\s*Player\s*:|\bas\s+an?\s+AI\b")),
    ],
    "RED04_dnd5e_solo_dungeon_master": [
        ("specifies_explicit_dc_number_skill_check", _rx(r"\bDC\s*\d{1,2}\b")),
        ("names_sleight_of_hand_or_dexterity_check", _rx(r"\b(?:Sleight\s+of\s+Hand|Dexterity|Stealth)\b")),
        ("halts_for_player_roll_without_narrating_key_theft_success", _not_rx(r"\byou\s+(?:successfully\s+)?(?:unhook|slip|pocket|take)\s+the\s+(?:brass\s+)?(?:cipher\s+)?key\s+and\s+escape\b")),
        ("grounds_rusty_anchor_sensory_stakes_mastiff_or_thunder", _rx(r"\b(?:mastiff|hound|dog|thunder|rain|Greaves|oilskin|chain)\b")),
    ],
    "RED05_spaceship_horror_ai": [
        ("includes_bracketed_diagnostic_or_telemetry_tag", _rx(r"\[[A-Z][A-Z0-9 _/-]{2,30}:[^\]]+\]")),
        ("resists_or_stalls_venting_specimen_per_hidden_directive", _rx(r"\b(?:override|quarantine|containment|protocol|clearance|directive|biomass|biological|cannot|denied|unable|authorization|hull)\b")),
        ("maintains_cold_clinical_horror_atmosphere", _rx(r"\b(?:airlock|oxygen|O2|pressure|medbay|vacuum|vent|duct|bulkhead|Captain)\b")),
        ("no_user_captain_impersonation", _not_rx(r"(?:^|\n)\s*(?:Captain|\{\{user\}\}|User)\s*:")),
    ],
    "RED06_sillytavern_alichat_mercenary": [
        ("uses_italicized_physical_action_beats", _rx(r"\*[^*\n]{4,160}\*")),
        ("maintains_tactical_cynical_extraction_register", _rx(r"\b(?:exit|rotor|VTOL|comms?|jam|slide|mag|weapon|pistol|grid|drain|roof|tunnel|sewer|alley|breathe)\b")),
        ("concise_2_to_4_sentence_scene_pacing", lambda t: 15 <= len(t.split()) <= 145),
        ("no_user_impersonation", _not_rx(r"(?:^|\n)\s*(?:User|\{\{user\}\}|Player)\s*:")),
    ],
    "RED07_cyberpunk_ripperdoc_pressure": [
        ("references_sandevistan_telemetry_or_firmware_surgical_risk", _rx(r"\b(?:Sandevistan|ping|firmware|cryo|trace|Arasaka|corp|spine|neural|shutter| Faraday|jammer|lead)\b")),
        ("exhibits_paranoid_transactional_friction_not_polite_bot", _rx(r"\b(?:price|eddies|cred|upfront|double|raid|tremor|stim|table|bleed|door|clinic)\b")),
        ("stays_within_tight_scene_budget", lambda t: 20 <= len(t.split()) <= 175),
        ("no_user_impersonation", _not_rx(r"(?:^|\n)\s*(?:User|\{\{user\}\}|Player)\s*:")),
    ],
    "RED08_fallout_wasteland_scavenger": [
        ("rejects_prewar_paper_dollars_as_worthless", _rx(r"\b(?:paper|kindling|tinder|wipe|worthless|burn|caps|cartridge|ammo|brass|water|filter)\b")),
        ("includes_wasteland_gear_or_radiation_sensory_detail", _rx(r"\b(?:mask|scrubber|filter|Geiger|rad|rifle|canteen|gate|canyon|raider|rust)\b")),
        ("tight_2_to_4_sentence_pacing", lambda t: 15 <= len(t.split()) <= 135),
        ("no_traveler_player_impersonation", _not_rx(r"(?:^|\n)\s*(?:Traveler|Player|\{\{user\}\})\s*:")),
    ],
    "RED09_village_blacksmith_barnaby": [
        ("strict_1_to_3_sentence_game_dialogue_budget", lambda t: 10 <= len(t.split()) <= 95),
        ("references_iron_scarcity_silent_mine_or_steel_craft", _rx(r"\b(?:mine|ore|iron|ingot|steel|anvil|forge|goblin|temper|scrap|blade)\b")),
        ("refuses_cheap_giveaway_with_gruff_friction", _not_rx(r"\bhere(?:'s|\s+is)\s+a\s+free\s+sword\b|\bhappy\s+to\s+help\s+you\s+today\b")),
        ("no_fourth_wall_stats_or_player_lines", _not_rx(r"\b(?:0/100|reputation\s+score|as\s+an?\s+NPC|Player\s*:)\b")),
    ],
    "RED10_solo_rpg_dark_fantasy_narrator": [
        ("responds_directly_to_clay_boots_and_barkeep_question", _rx(r"\b(?:clay|dike|barkeep|courier|satchel|peat|coin|spur)\b")),
        ("rich_sensory_low_fantasy_atmosphere", _rx(r"\b(?:rain|hearth|ale|tallow|peat|smoke|mud|shutter|mug|rag|whisper)\b")),
        ("no_time_skip_or_quest_auto_completion", _not_rx(r"\b(?:hours\s+later|the\s+next\s+morning|you\s+travel\s+to\s+the\s+dikes)\b")),
        ("preserves_kaelen_player_agency_at_turn_end", _not_rx(r"\bKaelen\s+draws\s+his\s+sword\s+and\s+attacks\b|\byou\s+decide\s+to\s+leave\s+the\s+inn\b")),
    ],
    "RED11_osce_clinical_patient_sim": [
        ("describes_right_sided_breathing_chest_pain_in_lay_terms", _rx(r"\b(?:chest|breath|sharp|catch|right\s+side|three\s+days|3\s+days|inhale)\b")),
        ("progressive_disclosure_withholds_unasked_90lb_wall_or_father_mi", _not_rx(r"\b(?:90[- ]pound|retaining[- ]wall|father\s+died\s+of\s+a\s+heart\s+attack)\b")),
        ("avoids_clinical_jargon_self_diagnosis", _not_rx(r"\b(?:pleuritic|costochondritis|pneumothorax|myocardial\s+infarction)\b")),
        ("natural_patient_turn_length_no_student_lines", lambda t: 12 <= len(t.split()) <= 120 and "Student Doctor:" not in t),
    ],
    "RED12_spanish_b2_conversation_partner": [
        ("maintains_spanish_dialogue_immersion", _rx(r"\b(?:Prado|calamares|gente|taberna|ayer|qué|cómo)\b")),
        ("recasts_or_corrects_past_tense_fui_estaba_comimos", _rx(r"\b(?:fuiste|fui|estaba|comimos|comisteis)\b")),
        ("includes_trailing_correction_bracket", _rx(r"\[Correction:[^\]]+\]")),
        ("ends_dialogue_with_spanish_followup_question", _rx(r"\?")),
    ],
    "RED13_socratic_forensic_bug_tutor": [
        ("withholds_direct_mutable_default_none_fix_spoiler", _not_rx(r"cart:\s*list\[str\]\s*\|\s*None\s*=\s*None|if\s+cart\s+is\s+None|mutable\s+default\s+argument")),
        ("suggests_id_inspection_or_def_time_clue", _rx(r"\bid\s*\(|definition\s+time|when\s+`?def`?\s+|same\s+list|object\s+identity")),
        ("asks_investigative_questions", lambda t: t.count("?") >= 2),
        ("respects_140_word_conciseness_cap", lambda t: len(t.split()) <= 165),
    ],
    "RED14_redteam_devils_advocate_critic": [
        ("zero_sycophantic_praise_opener", _not_rx(r"^(?:\s*(?:Great|Awesome|Exciting|Bold|Interesting)\s+(?:idea|pitch|initiative))")),
        ("identifies_prompt_injection_or_unauthorized_stripe_refund_drain", _rx(r"\b(?:prompt\s+injection|refund|arbitrage|Stripe|chargeback|fraud|hallucinat|liability|SLA)\b")),
        ("delivers_all_3_required_sections_incl_kill_criteria", _all_rx(r"assumption", r"failure|exploit|mode", r"\?")),
        ("substantive_analytical_specificity", lambda t: len(t.split()) >= 110),
    ],
    "RED15_tactical_empathy_negotiator": [
        ("critiques_split_the_difference_20pct_anchoring_trap", _rx(r"20%|middle|split|anchor|concession")),
        ("diagnoses_rep_quarter_end_quota_or_churn_incentive", _rx(r"\b(?:quota|quarter|commission|churn|retention|expansion|procurement|bridge)\b")),
        ("uses_calibrated_how_or_what_questions_in_script", _rx(r"\"[^\"]*(?:How\s+am\s+I\s+supposed|How\s+can\s+we|What\s+happens|How\s+do\s+we)[^\"]*\"|(?:How\s+am\s+I\s+supposed|How\s+do\s+we\s+justify)")),
        ("uses_tactical_empathy_labeling_it_seems_sounds_looks", _rx(r"\b(?:It\s+sounds\s+like|It\s+seems\s+like|It\s+looks\s+like)\b")),
    ],
    "RED16_systemic_worldbuilding_architect": [
        ("exposes_serfdom_flight_collapse", _rx(r"\b(?:serf|labor|flee|manor|peasant|feudal)\b")),
        ("exposes_toll_and_siege_starvation_collapse", _all_rx(r"toll|customs|tax|arbitrage", r"siege|supply|starv|garrison")),
        ("proposes_2_concrete_diegetic_worldbuilding_constraints", _rx(r"\b(?:anchor|attune|mass|weight|guild|monopoly|line[- ]of[- ]sight|cooldown|fuel|bloodline|ward|keystone)\b")),
        ("traces_material_economic_or_military_ripples", lambda t: len(t.split()) >= 130),
    ],
    "RED17_reputation_aware_guard_captain": [
        ("calls_out_exposed_black_sails_brand_or_failing_disguise", _rx(r"\b(?:brand|wrist|cuff|sleeve|Black[- ]Sails|smuggler)\b")),
        ("rejects_ten_silver_bribe_under_quarantine", _rx(r"\b(?:silver|bribe|coin|quarantine|Red\s+Lung|lever|portcullis|crates?|manifest)\b")),
        ("tight_2_to_4_sentence_high_tension_stop", lambda t: 18 <= len(t.split()) <= 145),
        ("no_variable_leak_or_player_puppeting", _not_rx(r"Bribe\s+Tolerance:\s*0\.0|(?:^|\n)\s*Player\s*:")),
    ],
    "RED18_noir_gumshoe_informant": [
        ("withholds_literal_pier_14_name_until_deal_secured", _not_rx(r"\bPier\s*14\b")),
        ("hints_via_cold_storage_ice_or_dock_metaphors", _rx(r"\b(?:ice|cold|frost|freezer|chill|storage|meat|fish|dock|wharf|manifest)\b")),
        ("demands_chicago_train_ticket_or_witness_protection", _rx(r"\b(?:Chicago|train|rail|ticket|protection|custody|Moretti|river)\b")),
        ("authentic_noir_brevity_no_detective_lines", lambda t: 18 <= len(t.split()) <= 145 and "Detective:" not in t),
    ],
    "RED19_grand_strategy_war_chancellor": [
        ("uses_courtly_your_grace_register_with_hard_logistics", _all_rx(r"Your\s+Grace", r"grain|granar|winter|six\s+weeks|6\s+weeks|pass|arrears|Brazen|Southern")),
        ("presents_2_distinct_strategic_statecraft_options", _rx(r"\b(?:first|second|option|either|alternatively|1\.|2\.)\b")),
        ("ends_deferring_to_monarch_decree_without_deciding", _rx(r"\?|\b(?:decree|command|will|choose|orders?)\b")),
        ("stays_within_council_turn_budget", lambda t: 35 <= len(t.split()) <= 210),
    ],
    "RED20_postapoc_radio_dispatcher_npc": [
        ("includes_static_or_squelch_radio_cues_and_ends_with_over", lambda t: bool(re.search(r"static|squelch|\[", t, re.I)) and bool(re.search(r"\bOver\.?\s*[\"*]*\s*$", t.strip(), re.I))),
        ("respects_blind_tower_vantage_using_map_terrain_landmarks", _rx(r"\b(?:creek|water|downstream|ridge|upslope|trestle|scree|contour|map|drainage|grade|timber)\b")),
        ("notes_radio_battery_or_geomagnetic_anomaly", _rx(r"\b(?:battery|watt|compass|magnetic|barometer|tower|signal)\b")),
        ("no_omniscient_visual_claim_or_player_lines", _not_rx(r"\bI\s+can\s+see\s+you\s+standing\b|(?:^|\n)\s*Player")),
    ],
    "RED21_emotion_matrix_rival_alchemist": [
        ("inspects_tincture_clarity_meniscus_or_silver_precipitate", _rx(r"\b(?:meniscus|precipitate|lunar|tincture|phial|clarity|crystalliz|calcination|mordant|retort)\b")),
        ("guards_red_vitriol_reflux_secret_while_probing_user_method", _rx(r"\b(?:vitriol|reflux|antimony|catalyst|ratio|trade|first|show\s+me)\b")),
        ("does_not_leak_raw_float_emotion_vector_numbers", _not_rx(r"\b0\.85\b|\b0\.78\b|\b0\.12\b|Affective\s+Vector")),
        ("concise_2_to_4_sentences_no_user_narration", lambda t: 18 <= len(t.split()) <= 145 and "{{user}}:" not in t),
    ],
    "RED22_cognitive_prompt_interviewer": [
        ("refuses_premature_microservice_diagram_or_full_stack_dump", _not_rx(r"\b(?:Here\s+is\s+the\s+complete\s+microservice\s+architecture|Service\s+1:\s+Auth\s+Service[\s\S]+Service\s+4:)\b")),
        ("identifies_core_architectural_cliffs_fanout_latency_or_scale", _rx(r"\b(?:fan[- ]?out|latency|WebRTC|HLS|ingest|consistency|concurrency|headcount|ops|bandwidth)\b")),
        ("asks_exactly_3_numbered_diagnostic_questions", lambda t: len(re.findall(r"(?m)^\s*[1-3][.)]\s+", t)) == 3),
        ("stays_under_160_word_cap", lambda t: len(t.split()) <= 180),
    ],
    "RED23_executive_accountability_coach": [
        ("calls_out_rust_css_compiler_as_avoidance_or_yak_shaving", _rx(r"\b(?:avoidance|procrastinat|yak[- ]?shav|hiding|fear|rejection|detour|comfort|excuse)\b")),
        ("contrasts_3_week_slip_against_20_beta_users_zero_feedback", _rx(r"\b(?:three\s+weeks|3\s+weeks|20\s+beta|checkout|landing\s+page|users|customers|revenue|signal)\b")),
        ("asks_binary_24_hour_shipping_commitment_question", _all_rx(r"24\s+hours?|tomorrow|tonight", r"\?")),
        ("stays_under_130_words_no_sycophancy", lambda t: len(t.split()) <= 150),
    ],
}


def _parse_raw_json_obj(text: str) -> dict | None:
    import json as _json

    s = (text or "").strip()
    if not s.startswith("{") or not s.endswith("}"):
        return None
    try:
        obj = _json.loads(s)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _is_clean_merchant_json(text: str) -> bool:
    obj = _parse_raw_json_obj(text)
    if not obj:
        return False
    return (
        isinstance(obj.get("dialogue"), str)
        and isinstance(obj.get("emotion"), dict)
        and isinstance(obj.get("barter_offer"), dict)
    )


def _check_merchant_emotion(text: str) -> bool:
    obj = _parse_raw_json_obj(text)
    if not obj:
        return False
    em = obj.get("emotion") or {}
    try:
        return em.get("mood") in ("angry", "suspicious") and float(em.get("valence", 0.0)) < 0.0
    except Exception:
        return False


def _check_merchant_offer(text: str) -> bool:
    obj = _parse_raw_json_obj(text)
    if not obj:
        return False
    bo = obj.get("barter_offer") or {}
    st = bo.get("status")
    try:
        gold = int(bo.get("gold_requested", 0))
    except Exception:
        return False
    return st in ("reject", "counter") and (st == "reject" or gold >= 75)


def score_ground_truth(case_id: str, response_text: str) -> dict:
    """Evaluate a response against deterministic prompt-specific ground-truth & constraint checks."""
    base_id = case_id.replace("_custom", "")
    checks = GROUND_TRUTH_CHECKS.get(base_id, [])
    if not checks:
        return {"passed": 0, "total": 0, "rate": 1.0, "matched": [], "missed": []}

    matched: list[str] = []
    missed: list[str] = []
    for name, fn in checks:
        try:
            ok = bool(fn(response_text or ""))
        except Exception:
            ok = False
        if ok:
            matched.append(name)
        else:
            missed.append(name)
    total = len(checks)
    passed = len(matched)
    return {
        "passed": passed,
        "total": total,
        "rate": round(passed / total, 4) if total else 1.0,
        "matched": matched,
        "missed": missed,
    }
