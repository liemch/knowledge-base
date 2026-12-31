# `tests/` — Deterministic engine test suite (pytest)

> Protects the ENGINE (scripts, hooks, schemas, benchmark) — the guarantee that Panel A of
> `/kb-audit` stays deterministic. CI (`.gitlab-ci.yml`) runs this on every MR to `dev`/`main`.

```bash
python3 -m pytest tests/ -q
```

| Group | Files | Guards |
|-------|-------|--------|
| Scanner | `test_scan_code_units`, `test_scanner_ast_vs_regex`, `test_scanner_empty_warning`, `test_golden_fixtures`, `test_gen_knowledge_golden` | `_meta/scripts/scan-code.py` + `gen-knowledge.py` output parity vs golden fixtures |
| Benchmark | `test_benchmark_units`, `test_benchmark_integration` | `_meta/scripts/kb-benchmark.py` rule behavior + verdict flips |
| Manifest & anchors | `test_manifest_schema`, `test_add_anchors_roundtrip`, `test_diff_manifest_units`, `test_frontmatter_units`, `test_check_cross_file_sync_units` | Schema validity, anchor round-trips, cross-file invariants |
| Hooks (fail-closed) | `test_block_drive_out_of_scope_hook`, `test_block_secret_read_hook`, `test_block_write_outside_kb_hook` | `.claude/hooks/*` security guards |
| Sync engine | `test_sync_validators_fail_closed`, `test_cli_argv_guards` | `_sync/*/scripts/` validators + CLI hardening |
| Upgrade / versioning | `test_kb_upgrade_safety`, `test_snapshot_version_drift` | `/kb-upgrade` safety, version-pin drift |
| Misc | `test_cli_smoke`, `test_export_okf`, `test_repo_skill_generation`, `test_meta_scripts_standalone_import` | CLI smoke, OKF export, repo-skill gen |

`fixtures/` holds golden inputs/outputs; update a golden file only together with the engine
change that legitimately shifts it, and say so in the commit.
