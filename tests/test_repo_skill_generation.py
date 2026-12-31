"""
test_repo_skill_generation.py — unit tests for `_meta/scripts/gen-repo-skills.py`
and the shipped stack-profile library + repo-skill templates.

Covers:
  - language -> profile mapping (incl. unknown -> _generic)
  - shipped library is well-formed (`--check` passes; required sections present)
  - adaptive skill selection (implement-req gated on the REQ workflow)
  - actual generation into a temp workspace: wrapper frontmatter valid, no leftover
    placeholders, references resolve, repo-specifics detected (dotnet .sln, npm scripts)
  - idempotency: our files refresh, hand-authored files are never clobbered
"""
from __future__ import annotations

import json

import pytest
import yaml

from conftest import load_script, needs_symlinks

gen = load_script("gen-repo-skills")


# --------------------------------------------------------------------------- mapping
def test_language_to_profile_mapping():
    assert gen.profile_stem_for("dotnet") == "dotnet"
    assert gen.profile_stem_for("typescript-react") == "react"
    assert gen.profile_stem_for("angular") == "angular"
    assert gen.profile_stem_for("flutter") == "flutter"
    assert gen.profile_stem_for("python") == "python"
    assert gen.profile_stem_for("go") == "go"
    # unknown / empty -> generic fallback
    assert gen.profile_stem_for("rust") == "_generic"
    assert gen.profile_stem_for("") == "_generic"
    assert gen.profile_stem_for("DOTNET") == "dotnet"  # case-insensitive


def test_every_scanner_language_has_a_profile():
    # Each profile file declares the scan-config `language` it serves.
    declared = set()
    for stem in list(gen.LANGUAGE_TO_PROFILE.values()) + ["_generic"]:
        fm = gen.parse_frontmatter((gen.PROFILES_DIR / f"{stem}.md").read_text(encoding="utf-8"))
        declared.add(str(fm.get("language")))
    for lang in gen.LANGUAGE_TO_PROFILE:
        assert lang in declared, f"no profile declares language {lang}"


# --------------------------------------------------------------------------- check()
def test_check_passes_on_shipped_library():
    assert gen.check() == 0


def test_discover_skill_templates():
    names = {s["name"] for s in gen.discover_skill_templates()}
    assert {"add-feature", "update-feature", "implement-req", "verify"} <= names
    for sk in gen.discover_skill_templates():
        assert sk["description"], f"{sk['name']} has empty description"


# --------------------------------------------------------------- adaptive selection
def test_implement_req_gated_on_req_workflow():
    skills = gen.discover_skill_templates()
    with_req, skipped_with = gen.select_skills_for_repo(skills, req_workflow=True)
    without_req, skipped_without = gen.select_skills_for_repo(skills, req_workflow=False)

    assert "implement-req" in {s["name"] for s in with_req}
    assert skipped_with == []

    assert "implement-req" not in {s["name"] for s in without_req}
    assert ("implement-req", ) == tuple(n for n, _ in skipped_without)
    # the always-useful skills survive both ways
    for base in ("add-feature", "update-feature", "verify"):
        assert base in {s["name"] for s in without_req}


# --------------------------------------------------------------- generation (dotnet)
def _gen_one(tmp_path, language, path_name, extra_files=None, req_workflow=True):
    code_root = tmp_path
    repo = code_root / path_name
    repo.mkdir(parents=True, exist_ok=True)
    for rel, content in (extra_files or {}).items():
        f = repo / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
    svc = {"id": path_name, "path": path_name, "language": language}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), req_workflow)
    wrapper_tpl = gen.WRAPPER_TEMPLATE.read_text(encoding="utf-8")
    result = gen.generate_for_service(svc, code_root, "../knowledge-base", skills, wrapper_tpl, dry_run=False)
    return code_root, repo, result


def test_generate_dotnet_repo(tmp_path):
    code_root, repo, result = _gen_one(
        tmp_path, "dotnet", "billing",
        extra_files={"Billing.sln": "Microsoft Visual Studio Solution File",
                     "src/Api.csproj": "<Project><PropertyGroup><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>"},
    )
    claude = repo / ".claude"
    assert (claude / "stack-profile.md").exists()
    assert result["profile"] == "dotnet"

    # profile has repo-specifics filled from the actual repo (sln name + TFM detected)
    profile = (claude / "stack-profile.md").read_text(encoding="utf-8")
    assert "Billing.sln" in profile
    assert "net8.0" in profile
    assert "{{" not in profile  # no unfilled placeholders
    assert gen.PROFILE_MARKER in profile

    # every selected skill produced a valid wrapper
    for name in ("add-feature", "update-feature", "implement-req", "verify"):
        skill_md = claude / "skills" / name / "SKILL.md"
        assert skill_md.exists(), f"missing {name}"
        text = skill_md.read_text(encoding="utf-8")
        assert "{{" not in text, f"{name}: unfilled placeholder"
        fm = gen.parse_frontmatter(text)
        assert fm["name"] == name                       # frontmatter name matches dir
        assert fm["description"]
        assert fm["metadata"]["generated-by"] == "gen-repo-skills.py"
        # reference to the canonical flow template resolves back into the KB
        assert f"../knowledge-base/_templates/repo-skills/{name}.md" in text
        assert "./.claude/stack-profile.md" in text

    # path-scoped rules emitted with `paths:` frontmatter pointing at .NET files
    assert "dotnet-controllers" in result["rules"]
    rule_md = claude / "rules" / "dotnet-controllers.md"
    assert rule_md.exists()
    rfm = gen.parse_frontmatter(rule_md.read_text(encoding="utf-8"))
    assert rfm["paths"] == ["**/Controllers/*Controller.cs"]
    assert rfm["metadata"]["generated-by"] == "gen-repo-skills.py"
    assert rfm["metadata"]["repo"] == "billing"
    assert "{{" not in rule_md.read_text(encoding="utf-8")


def test_generate_react_detects_package_scripts(tmp_path):
    pkg = json.dumps({"scripts": {"build": "vite build", "test": "vitest", "lint": "eslint ."},
                      "name": "web"})
    code_root, repo, result = _gen_one(
        tmp_path, "typescript-react", "web",
        extra_files={"package.json": pkg, "pnpm-lock.yaml": ""},
    )
    assert result["profile"] == "react"
    profile = (repo / ".claude" / "stack-profile.md").read_text(encoding="utf-8")
    assert "pnpm build" in profile          # script present + pnpm lockfile detected
    assert "pnpm test" in profile
    assert "**Package manager:** pnpm" in profile


def test_unknown_stack_uses_generic(tmp_path):
    code_root, repo, result = _gen_one(tmp_path, "rust", "engine", req_workflow=False)
    assert result["profile"] == "_generic"
    # implement-req gated out when no REQ workflow
    assert "implement-req" not in result["skills"]
    assert not (repo / ".claude" / "skills" / "implement-req").exists()
    assert (repo / ".claude" / "skills" / "verify" / "SKILL.md").exists()
    # no rules sidecar for _generic -> no rules dir is emitted (and that is not an error)
    assert result["rules"] == []
    assert not (repo / ".claude" / "rules").exists()


# --------------------------------------------------------------------- path-scoped rules
def test_load_stack_rules_well_formed_for_every_stack():
    # every stack that ships a rules sidecar yields name/paths(list)/body for each rule
    for stem in set(gen.LANGUAGE_TO_PROFILE.values()):
        rules = gen.load_stack_rules(stem)
        assert rules, f"{stem}: expected at least one path-scoped rule"
        names = [r["name"] for r in rules]
        assert len(names) == len(set(names)), f"{stem}: duplicate rule names"
        for r in rules:
            assert r["name"] and r["body"]
            assert isinstance(r["paths"], list) and r["paths"]
    assert gen.load_stack_rules("_generic") == []      # generic ships none on purpose
    assert gen.load_stack_rules("does-not-exist") == []  # missing sidecar -> empty, not error


def test_rules_are_idempotent_and_preserve_team_files(tmp_path):
    code_root, repo, _ = _gen_one(tmp_path, "go", "svc",
                                  extra_files={"go.mod": "module example.com/svc\n",
                                               "internal/http/handler.go": "package http\n"})
    claude = repo / ".claude"
    rule = claude / "rules" / "go-handlers.md"
    assert rule.exists()

    svc = {"id": "svc", "path": "svc", "language": "go"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)
    wrapper_tpl = gen.WRAPPER_TEMPLATE.read_text(encoding="utf-8")

    # 2nd run refreshes our rule, never "create"
    r2 = gen.generate_for_service(svc, code_root, "../knowledge-base", skills, wrapper_tpl, dry_run=False)
    rule_actions = [(rel, st) for rel, st in r2["actions"] if rel.endswith("rules/go-handlers.md")]
    assert rule_actions and all(st == "refresh" for _, st in rule_actions), rule_actions

    # a hand-authored rule (no marker) is left alone
    rule.write_text("---\npaths: [\"x\"]\n---\nTEAM RULE\n", encoding="utf-8")
    r3 = gen.generate_for_service(svc, code_root, "../knowledge-base", skills, wrapper_tpl, dry_run=False)
    assert "TEAM RULE" in rule.read_text(encoding="utf-8")
    assert any(st.startswith("skip") and rel.endswith("rules/go-handlers.md") for rel, st in r3["actions"])


def test_drift_flags_missing_rule(tmp_path):
    import shutil
    code_root, repo, _ = _gen_one(tmp_path, "go", "svc",
                                  extra_files={"go.mod": "module example.com/svc\n",
                                               "internal/http/handler.go": "package http\n"})
    svc = {"id": "svc", "path": "svc", "language": "go"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)
    assert gen.compute_drift([svc], code_root, skills) == []
    shutil.rmtree(repo / ".claude" / "rules")
    issues = gen.compute_drift([svc], code_root, skills)
    assert any("path-scoped rule" in m for _, m in issues), issues


# ------------------------------------------------- rules bind to the repo's REAL layout (not hard-coded)
def test_glob_base_and_prune(tmp_path):
    assert gen._glob_base("src/components/**/*.tsx") == "src/components"
    assert gen._glob_base("internal/http/**/*.go") == "internal/http"
    assert gen._glob_base("**/Controllers/*.cs") is None      # leading wildcard -> not probeable
    assert gen._glob_base("app/api/**/*.py") == "app/api"

    (tmp_path / "src" / "components").mkdir(parents=True)
    kept = gen._prune_to_repo(["src/components/**/*.tsx", "src/api/**/*.ts", "**/x.cs"], tmp_path)
    assert "src/components/**/*.tsx" in kept       # dir exists -> kept
    assert "src/api/**/*.ts" not in kept           # dir absent -> dropped
    assert "**/x.cs" in kept                        # no checkable base -> kept (best-effort)


def test_derive_globs_from_scan():
    inv = {"endpoints": [{"file": "src/Api/Controllers/FooController.cs"},
                         {"file": "src/Api/Controllers/BarController.cs"},
                         {"file": "src/Billing/Endpoints/PayController.cs"}],
           "rpc_methods": [], "workers": [], "web_routes": []}
    globs = gen.derive_globs_from_scan(inv, "endpoints")
    assert globs == ["src/Api/Controllers/**", "src/Billing/Endpoints/**"]  # real dirs, deduped+sorted
    assert gen.derive_globs_from_scan(None, "endpoints") == []
    assert gen.derive_globs_from_scan({"endpoints": []}, "endpoints") == []


def test_rules_pruned_when_structure_differs(tmp_path):
    # a React repo with NO src/ layout -> the src-scoped component/api rules are not shipped (no dead rules)
    code_root, repo, result = _gen_one(
        tmp_path, "typescript-react", "web",
        extra_files={"package.json": '{"name":"web"}'},
    )
    assert result["rules"] == []
    assert not (repo / ".claude" / "rules").exists()


def test_rules_bind_to_scanned_endpoint_dirs(tmp_path):
    # when the scanner found endpoints in a NON-conventional dir, the rule's paths follow the code
    code_root = tmp_path
    repo = code_root / "billing"
    (repo / "src" / "Modules" / "Pay").mkdir(parents=True)
    (repo / "src" / "Modules" / "Pay" / "PayController.cs").write_text("// x", encoding="utf-8")
    (repo / "Billing.sln").write_text("x", encoding="utf-8")
    svc = {"id": "billing", "path": "billing", "language": "dotnet"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)
    inv = {"endpoints": [{"file": "src/Modules/Pay/PayController.cs"}],
           "rpc_methods": [], "workers": [], "web_routes": []}
    gen.generate_for_service(svc, code_root, "../knowledge-base",
                             skills, gen.WRAPPER_TEMPLATE.read_text(encoding="utf-8"),
                             dry_run=False, inv=inv)
    rfm = gen.parse_frontmatter((repo / ".claude" / "rules" / "dotnet-controllers.md").read_text(encoding="utf-8"))
    assert rfm["paths"] == ["src/Modules/Pay/**"]   # derived from the real layout, not **/Controllers/**


def test_agent_refined_rule_survives_regen(tmp_path):
    # Bước 5.9b handoff: once a coding agent swaps `generated-by` -> `refined-by`, regen must NOT clobber it.
    code_root, repo, _ = _gen_one(tmp_path, "go", "svc",
                                  extra_files={"go.mod": "module example.com/svc\n",
                                               "internal/http/handler.go": "package http\n"})
    rule = repo / ".claude" / "rules" / "go-handlers.md"
    rule.write_text("---\npaths: [\"internal/http/**\"]\nmetadata:\n  refined-by: agent\n---\n"
                    "# go-handlers\n- REFINED to this repo's real convention\n", encoding="utf-8")

    svc = {"id": "svc", "path": "svc", "language": "go"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)
    wrapper_tpl = gen.WRAPPER_TEMPLATE.read_text(encoding="utf-8")
    res = gen.generate_for_service(svc, code_root, "../knowledge-base", skills, wrapper_tpl, dry_run=False)

    assert "REFINED to this repo's real convention" in rule.read_text(encoding="utf-8")
    assert any(st.startswith("skip") and rel.endswith("rules/go-handlers.md") for rel, st in res["actions"])
    # and a refined rule is not reported as drift (it still exists)
    assert not any("go-handlers" in m for _, m in gen.compute_drift([svc], code_root, skills))


# --------------------------------------------------------------------------- idempotency
def test_idempotent_refresh_and_team_file_preserved(tmp_path):
    code_root, repo, _ = _gen_one(tmp_path, "go", "svc",
                                  extra_files={"go.mod": "module example.com/svc\n"})
    claude = repo / ".claude"

    # 2nd run: our files are refreshed, not skipped
    svc = {"id": "svc", "path": "svc", "language": "go"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)
    wrapper_tpl = gen.WRAPPER_TEMPLATE.read_text(encoding="utf-8")
    result2 = gen.generate_for_service(svc, code_root, "../knowledge-base", skills, wrapper_tpl, dry_run=False)
    assert all(st in ("refresh",) for _, st in result2["actions"]), result2["actions"]

    # a hand-authored skill (no marker) must NOT be clobbered
    team_skill = claude / "skills" / "add-feature" / "SKILL.md"
    team_skill.write_text("---\nname: add-feature\n---\nTEAM CUSTOM, DO NOT TOUCH\n", encoding="utf-8")
    result3 = gen.generate_for_service(svc, code_root, "../knowledge-base", skills, wrapper_tpl, dry_run=False)
    team_after = team_skill.read_text(encoding="utf-8")
    assert "TEAM CUSTOM, DO NOT TOUCH" in team_after
    skip_seen = any(st.startswith("skip") and rel.endswith("add-feature/SKILL.md")
                    for rel, st in result3["actions"])
    assert skip_seen, result3["actions"]


def test_drift_clean_then_stale_on_repo_change(tmp_path):
    # generate a dotnet kit, then change the repo so the detected commands move → drift
    code_root, repo, _ = _gen_one(
        tmp_path, "dotnet", "billing",
        extra_files={"Billing.sln": "x", "src/Api.csproj": "<TargetFramework>net8.0</TargetFramework>"},
    )
    svc = {"id": "billing", "path": "billing", "language": "dotnet"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)

    # right after generation → no drift
    assert gen.compute_drift([svc], code_root, skills) == []

    # rename the solution → the auto-detected block changes → STALE
    (repo / "Billing.sln").unlink()
    (repo / "Payments.sln").write_text("x", encoding="utf-8")
    issues = gen.compute_drift([svc], code_root, skills)
    assert any("STALE" in m for _, m in issues), issues


def test_drift_missing_profile_and_missing_skill(tmp_path):
    code_root = tmp_path
    svc = {"id": "svc", "path": "svc", "language": "go"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)

    # nothing generated yet → profile missing
    (code_root / "svc").mkdir()
    issues = gen.compute_drift([svc], code_root, skills)
    assert any("missing" in m for _, m in issues)

    # generate, then delete one selected skill → "missing now-optimal skill"
    gen.generate_for_service(svc, code_root, "../knowledge-base", skills, gen.WRAPPER_TEMPLATE.read_text(encoding="utf-8"), dry_run=False)
    assert gen.compute_drift([svc], code_root, skills) == []
    import shutil
    shutil.rmtree(code_root / "svc" / ".claude" / "skills" / "verify")
    issues = gen.compute_drift([svc], code_root, skills)
    assert any("/verify" in m for _, m in issues), issues


def test_drift_skips_team_owned_profile(tmp_path):
    code_root = tmp_path
    repo = code_root / "svc"
    (repo / ".claude").mkdir(parents=True)
    # team-authored profile (no generator marker) must NOT be policed
    (repo / ".claude" / "stack-profile.md").write_text("# our own profile\n", encoding="utf-8")
    svc = {"id": "svc", "path": "svc", "language": "go"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)
    assert gen.compute_drift([svc], code_root, skills) == []
    issues = gen.compute_drift([svc], code_root, skills, skill_roots=(gen.CLAUDE_SKILLS, gen.CODEX_SKILLS))
    assert len(issues) == len(skills)
    assert all(".agents/skills/" in message for _, message in issues)


def test_dry_run_writes_nothing(tmp_path):
    code_root = tmp_path
    repo = code_root / "svc"
    repo.mkdir()
    svc = {"id": "svc", "path": "svc", "language": "go"}
    skills, _ = gen.select_skills_for_repo(gen.discover_skill_templates(), True)
    wrapper_tpl = gen.WRAPPER_TEMPLATE.read_text(encoding="utf-8")
    result = gen.generate_for_service(svc, code_root, "../knowledge-base", skills, wrapper_tpl, dry_run=True)
    assert not (repo / ".claude").exists()
    assert all(st == "create" for _, st in result["actions"])


@pytest.fixture
def cli_workspace(tmp_path, monkeypatch):
    kb = tmp_path / "knowledge-base"
    config = kb / "_meta" / "config" / "scan-config.yml"
    config.parent.mkdir(parents=True)
    config.write_text(yaml.safe_dump({
        "code_root": "..",
        "services": [
            {"id": name, "path": name, "language": "go"} for name in ("web", "api")
        ],
    }), encoding="utf-8")
    for name in ("web", "api"):
        repo = tmp_path / name
        repo.mkdir()
        (repo / "go.mod").write_text(f"module example.com/{name}\n", encoding="utf-8")
    monkeypatch.setattr(gen, "KB", kb)
    monkeypatch.setattr(gen, "SCAN_CONFIG", config)
    monkeypatch.setattr(gen, "MANIFEST", kb / "_meta" / "manifest.yml")
    return kb


def test_codex_cli_is_opt_in_and_reports_drift(cli_workspace, capsys):
    web = cli_workspace.parent / "web"
    api = cli_workspace.parent / "api"
    codex = web / ".agents" / "skills"
    claude = web / ".claude" / "skills"

    assert gen.main(["--codex", "--service", "web", "--dry-run", "--json"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert [repo["id"] for repo in plan["repos"]] == ["web"]
    assert plan["selected_skills"] == ["add-feature", "update-feature", "verify"]
    assert ["web/.agents/skills/verify/SKILL.md", "create"] in plan["repos"][0]["actions"]
    assert not (web / ".agents").exists()
    assert not (web / ".claude").exists()

    assert gen.main([]) == 0
    assert claude.is_dir()
    assert not codex.exists()
    assert gen.main(["--drift"]) == 0
    assert gen.main(["--codex", "--drift"]) == 1
    assert ".agents/skills/verify/SKILL.md" in capsys.readouterr().err

    assert gen.main(["--codex", "--service", "web"]) == 0
    assert not (api / ".agents").exists()
    assert not (web / ".agents" / "stack-profile.md").exists()
    assert not (web / ".agents" / "rules").exists()
    assert sorted(p.name for p in codex.iterdir()) == plan["selected_skills"]
    for name in plan["selected_skills"]:
        wrapper = (codex / name / "SKILL.md").read_text(encoding="utf-8")
        assert wrapper == (claude / name / "SKILL.md").read_text(encoding="utf-8")
        assert gen.parse_frontmatter(wrapper)["name"] == name
        assert f"../knowledge-base/_templates/repo-skills/{name}.md" in wrapper
        assert "./.claude/stack-profile.md" in wrapper

    codex_verify = codex / "verify" / "SKILL.md"
    codex_verify.write_text("# team-owned verify\n", encoding="utf-8")
    generated = codex / "add-feature" / "SKILL.md"
    generated_text = generated.read_text(encoding="utf-8")
    generated.write_text(generated_text + "stale generated text\n", encoding="utf-8")
    backlog = cli_workspace / "09-requirements" / "backlog"
    backlog.mkdir(parents=True)
    (backlog / "REQ-0001.md").write_text("# Example requirement\n", encoding="utf-8")
    assert gen.main(["--codex"]) == 0
    assert codex_verify.read_text(encoding="utf-8") == "# team-owned verify\n"
    assert generated.read_text(encoding="utf-8") == generated_text
    for root in (claude, codex):
        assert (root / "implement-req" / "SKILL.md").exists()
    for name in ("add-feature", "update-feature", "implement-req"):
        wrapper = (codex / name / "SKILL.md").read_text(encoding="utf-8")
        assert "../knowledge-base/agents/kb-explore.md" in wrapper
    assert gen.main(["--codex", "--drift"]) == 0


@pytest.mark.parametrize(("original", "action"), [
    ("---\nmetadata:\n  generated-by: 'gen-repo-skills.py'\n---\nOld scaffold\n", "refresh"),
    ("---\nname: verify\n---\nExample: generated-by: gen-repo-skills.py\n", "skip (team file)"),
    ("---\ngenerated-by: gen-repo-skills.py\n---\nTeam file\n", "skip (team file)"),
    ("---\nmetadata: 'generated-by: gen-repo-skills.py'\n---\nTeam file\n", "skip (team file)"),
    ("---\nmetadata:\n  generated-by: gen-repo-skills.py-other\n---\nTeam file\n", "skip (team file)"),
    ("---\nmetadata: [\n  generated-by: gen-repo-skills.py\n---\nTeam file\n", "skip (team file)"),
    ("---\nmetadata:\n  generated-by: gen-repo-skills.py\n---example\nTeam file\n", "skip (team file)"),
])
def test_skill_and_rule_refresh_require_exact_generator_metadata(cli_workspace, capsys, original, action):
    web = cli_workspace.parent / "web"
    handler = web / "internal" / "http" / "handler.go"
    handler.parent.mkdir(parents=True)
    handler.write_text("package http\n", encoding="utf-8")
    paths = [".agents/skills/verify/SKILL.md", ".claude/rules/go-handlers.md"]
    for path in paths:
        target = web / path
        target.parent.mkdir(parents=True)
        target.write_text(original, encoding="utf-8")

    assert gen.main(["--codex", "--service", "web", "--json"]) == 0
    actions = dict(json.loads(capsys.readouterr().out)["repos"][0]["actions"])
    for path in paths:
        assert actions[f"web/{path}"] == action
        result = (web / path).read_text(encoding="utf-8")
        if action == "refresh":
            assert "Old scaffold" not in result
        else:
            assert result == original


def test_codex_drift_respects_service_scope(cli_workspace, capsys):
    assert gen.main([]) == 0
    assert gen.main(["--drift", "--service", "web"]) == 0
    capsys.readouterr()
    assert gen.main(["--codex", "--drift", "--service", "web"]) == 1
    missing_web = capsys.readouterr().err

    assert gen.main(["--codex", "--service", "web"]) == 0
    assert gen.main(["--codex", "--drift", "--service", "web"]) == 0
    assert "1 repo(s) in sync" in capsys.readouterr().out
    assert gen.main(["--codex", "--drift"]) == 1
    missing_api = capsys.readouterr().err
    assert "api: missing now-optimal skill" in missing_api
    assert "web:" not in missing_api
    assert "web: missing now-optimal skill" in missing_web
    assert "api:" not in missing_web
    assert "gen-repo-skills.py --codex --service web" in missing_web
    assert gen.main(["--codex", "--drift", "--service", "unknown"]) == 2
    assert "no service with id=unknown" in capsys.readouterr().err
    assert gen.main(["--codex", "--drift", "--service", ""]) == 2


@needs_symlinks
@pytest.mark.parametrize(("link", "external_skill"), [
    (".agents", "skills/verify/SKILL.md"),
    (".agents/skills", "verify/SKILL.md"),
    (".agents/skills/verify", "SKILL.md"),
    (".agents/skills/verify/SKILL.md", ""),
    (".agents/skills/update-feature/SKILL.md", None),
])
def test_codex_generation_skips_symlinked_target(cli_workspace, capsys, link, external_skill):
    web = cli_workspace.parent / "web"
    external = cli_workspace.parent / "outside"
    symlink = web / link
    symlink.parent.mkdir(parents=True, exist_ok=True)
    original = "generated-by: gen-repo-skills.py\nOutside repo\n"
    if external_skill is not None:
        existing_wrapper = external / external_skill
        existing_wrapper.parent.mkdir(parents=True, exist_ok=True)
        existing_wrapper.write_text(original, encoding="utf-8")
    symlink.symlink_to(external, target_is_directory=bool(external_skill))

    assert gen.main(["--codex", "--service", "web", "--json"]) == 0
    actions = json.loads(capsys.readouterr().out)["repos"][0]["actions"]
    assert any(path.startswith(f"web/{link}") and status == "skip (symlink)" for path, status in actions)
    assert symlink.is_symlink()
    if external_skill is None:
        assert not external.exists()
    else:
        assert existing_wrapper.read_text(encoding="utf-8") == original
        if external_skill:
            assert [path for path in external.rglob("*") if path.is_file()] == [existing_wrapper]

    assert gen.main(["--codex", "--drift"]) == 1
    assert f"symlinked skill path {link}" in capsys.readouterr().err
