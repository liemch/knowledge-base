#!/usr/bin/env python3
"""
gen-repo-skills.py — Generate per-repo, stack-tuned dev skills + a stack profile.

Called by `/kb-generate` Bước 5.9. For each service in `_meta/config/scan-config.yml`
it writes, into `<code_root>/<service.path>/.claude/`:

  - `stack-profile.md`   : the matching `_meta/stack-profiles/<stack>.md` with the
                           `<!-- BEGIN: repo-specifics -->` block filled from the actual repo
                           (solution file, package.json scripts, go.mod, …).
  - `skills/<name>/SKILL.md` : a THIN wrapper (from `_templates/repo-skills/_wrapper.SKILL.md.template`)
                           for each dev skill *optimal for this repo*. The canonical flow stays in
                           `_templates/repo-skills/<name>.md` (single source of truth).
  - `rules/<name>.md`    : path-scoped convention rules (from `_meta/stack-profiles/<stack>.rules.yml`),
                           each with `paths:` frontmatter so it loads ONLY when the agent touches a
                           matching file — cheaper + better-timed than convention prose in CLAUDE.md.

ADAPTIVE selection (not a fixed pile): every code repo gets the always-useful skills
(`verify`, `add-feature`, `update-feature`). A skill whose flow template declares
`requires: req-workflow` (i.e. `implement-req`) is generated ONLY when the KB actually uses the
REQ workflow (a populated `09-requirements/` or manifest features carrying `requirement_ids`),
so it is never a dead command.

With `--codex`, the same selected skill wrappers are also written to `.agents/skills/`.
The stack profile and path-scoped rules stay in `.claude/`.

IDEMPOTENT + safe: a target file is written only when absent or previously generated (frontmatter
`metadata.generated-by` equals `gen-repo-skills.py` or the profile marker is present on a profile).
Symlinked Codex targets are skipped.

Usage:
    ./_meta/scripts/gen-repo-skills.py                 # generate for every service
    ./_meta/scripts/gen-repo-skills.py --service web   # one service
    ./_meta/scripts/gen-repo-skills.py --codex         # also generate Codex wrappers
    ./_meta/scripts/gen-repo-skills.py --dry-run       # print the plan (skills + reason), write nothing
    ./_meta/scripts/gen-repo-skills.py --check         # validate generated artifacts; exit 1 on problems
    ./_meta/scripts/gen-repo-skills.py --codex --drift # check both sets of wrappers
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from collections.abc import Iterator
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML required: pip install pyyaml\n")
    sys.exit(2)

# Make kb_tools importable when run standalone (CI lightweight jobs don't `pip install -e .`).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

KB = kb_root(Path(__file__).resolve())
PROFILES_DIR = KB / "_meta" / "stack-profiles"
REPO_SKILLS_DIR = KB / "_templates" / "repo-skills"
WRAPPER_TEMPLATE = REPO_SKILLS_DIR / "_wrapper.SKILL.md.template"
SCAN_CONFIG = KB / "_meta" / "config" / "scan-config.yml"
MANIFEST = KB / "_meta" / "manifest.yml"

GENERATOR_NAME = "gen-repo-skills.py"
PROFILE_MARKER = "<!-- gen-repo-skills.py: stack-profile -->"
CLAUDE_SKILLS = Path(".claude/skills")
CODEX_SKILLS = Path(".agents/skills")
REPO_SPECIFICS_RE = re.compile(
    r"<!-- BEGIN: repo-specifics -->.*?<!-- END: repo-specifics -->", re.DOTALL
)

# scan-config `language` value -> stack-profile stem. Anything else -> "_generic".
LANGUAGE_TO_PROFILE = {
    "dotnet": "dotnet",
    "typescript-react": "react",
    "angular": "angular",
    "flutter": "flutter",
    "python": "python",
    "go": "go",
}


# --------------------------------------------------------------------------- helpers
def parse_frontmatter(text: str) -> dict:
    """Return the YAML frontmatter of a markdown file as a dict ({} if none)."""
    header = re.match(r"---[ \t]*\n(.*?)^---[ \t]*$", text, re.MULTILINE | re.DOTALL)
    if not header:
        return {}
    try:
        data = yaml.safe_load(header.group(1))
        return data if isinstance(data, dict) else {}
    except yaml.YAMLError:
        return {}


def profile_stem_for(language: str) -> str:
    return LANGUAGE_TO_PROFILE.get((language or "").strip().lower(), "_generic")


def kb_uses_req_workflow() -> bool:
    """True if the KB actually uses the REQ workflow (so /implement-req is not a dead command)."""
    backlog = KB / "09-requirements" / "backlog"
    if backlog.is_dir() and any(backlog.glob("REQ-*.md")):
        return True
    if MANIFEST.exists():
        try:
            data = yaml.safe_load(MANIFEST.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            return False
        for feat in data.get("features", []) or []:
            if isinstance(feat, dict) and feat.get("requirement_ids"):
                return True
    return False


def discover_skill_templates() -> list[dict]:
    """Each dev-skill flow template under _templates/repo-skills/ (excludes the wrapper)."""
    skills = []
    for path in sorted(REPO_SKILLS_DIR.glob("*.md")):
        if path.name.startswith("_"):
            continue
        fm = parse_frontmatter(path.read_text(encoding="utf-8"))
        if fm.get("flow") != "repo-skill":
            continue
        skills.append(
            {
                "name": fm.get("name", path.stem),
                "description": fm.get("description", ""),
                "requires": fm.get("requires"),
                "template": path,
            }
        )
    return skills


def select_skills_for_repo(all_skills: list[dict], req_workflow: bool) -> tuple[list[dict], list[tuple[str, str]]]:
    """Return (selected, skipped[(name, reason)]) — the adaptive, optimal set for a code repo."""
    selected, skipped = [], []
    for sk in all_skills:
        if sk["requires"] == "req-workflow" and not req_workflow:
            skipped.append((sk["name"], "KB has no REQ workflow (empty 09-requirements/, no requirement_ids) — would be a dead command"))
            continue
        selected.append(sk)
    return selected, skipped


# ------------------------------------------------------------------------- path-scoped rules
def load_stack_rules(stem: str) -> list[dict]:
    """Path-scoped convention rules for a stack, from `_meta/stack-profiles/<stem>.rules.yml`.

    Each rule -> a `.claude/rules/<name>.md` with `paths:` frontmatter, so it loads only when the
    agent touches a matching file (cheaper + better-timed than convention prose in CLAUDE.md).
    Missing sidecar (e.g. `_generic`) -> no rules; that is fine, not an error.
    """
    src = PROFILES_DIR / f"{stem}.rules.yml"
    if not src.exists():
        return []
    try:
        data = yaml.safe_load(_read(src)) or {}
    except yaml.YAMLError:
        return []
    rules = []
    for r in data.get("rules", []) or []:
        if not isinstance(r, dict):
            continue
        name, paths, body = r.get("name"), r.get("paths"), r.get("body")
        if not name or not isinstance(paths, list) or not paths or not body:
            continue
        rules.append({
            "name": str(name),
            "paths": [str(p) for p in paths],          # conventional fallback globs
            "derive_from": r.get("derive_from"),         # scanner category to derive real globs from
            "body": str(body).rstrip(),
        })
    return rules


# Scanner categories whose detected `file` paths can seed a rule's real globs.
SCAN_CATEGORIES = {"endpoints", "rpc_methods", "workers", "web_routes"}
_WILDCARD_RE = re.compile(r"[*?\[]")


def _glob_base(glob: str) -> str | None:
    """The leading literal directory of a glob (before the first wildcard), or None if it has none.

    `src/components/**/*.tsx` -> `src/components`; `**/Controllers/*.cs` -> None (can't be probed).
    """
    m = _WILDCARD_RE.search(glob)
    head = glob[: m.start()] if m else glob
    base = head.rsplit("/", 1)[0] if "/" in head else (head if m is None else "")
    return base or None


def derive_globs_from_scan(inv: dict | None, category: str) -> list[str]:
    """Real directory globs for a scanner category, from the files the scanner actually detected.

    The detector records `file` relative to the repo root (e.g. `src/Api/Controllers/Foo.cs`), so the
    rule binds to THIS repo's real layout instead of a hard-coded convention. Empty/absent -> [].
    """
    if not inv:
        return []
    dirs: set[str] = set()
    for rec in inv.get(category) or []:
        f = rec.get("file")
        if not f:
            continue
        parent = str(Path(str(f)).parent).replace("\\", "/")
        dirs.add("" if parent in ("", ".") else parent)
    return sorted(f"{d}/**" if d else "**" for d in dirs)


def _prune_to_repo(paths: list[str], repo: Path) -> list[str]:
    """Keep a glob only if its literal base dir exists in the repo (globs with no checkable base
    are kept as a best-effort fallback). Drops conventions that don't fit THIS repo's structure."""
    if not repo.is_dir():
        return paths
    kept = []
    for p in paths:
        base = _glob_base(p)
        if base is None or (repo / base).exists():
            kept.append(p)
    return kept


def resolve_rule_paths(rule: dict, repo: Path, inv: dict | None) -> list[str]:
    """The path-globs to actually ship for THIS repo: scanner-derived where the scanner has ground
    truth, else the conventional globs — then pruned to what really exists. [] -> skip the rule."""
    cat = rule.get("derive_from")
    derived = derive_globs_from_scan(inv, str(cat)) if cat in SCAN_CATEGORIES else []
    candidate = derived or rule["paths"]
    return _prune_to_repo(candidate, repo)


def render_rule(rule: dict, paths: list[str], repo_id: str, stack_display: str) -> str:
    """A `.claude/rules/<name>.md`: `paths:` frontmatter (path-scoped) + the rule body."""
    paths_fm = "[" + ", ".join(json.dumps(p) for p in paths) + "]"
    return (
        "---\n"
        f"paths: {paths_fm}\n"
        "metadata:\n"
        f"  repo: {repo_id}\n"
        f"  stack: {stack_display}\n"
        f"  generated-by: {GENERATOR_NAME}\n"
        "---\n\n"
        f"# {rule['name']}\n\n"
        f"{rule['body']}\n"
    )


def _scan_inventories(only: str | None = None) -> dict:
    """Per-service scanner inventory ({sid: inv_dict}) so rules bind to each repo's real layout.

    Best-effort: if the scanner can't run (no code tree at generation time, scan error), return {}
    and rules fall back to their conventional globs. Never fails generation."""
    try:
        from kb_tools.scan import scan_all
        return (scan_all(only_service=only, root=KB).get("services") or {})
    except Exception as exc:  # noqa: BLE001 — generation must survive any scan failure
        sys.stderr.write(f"note: scanner unavailable ({exc}); rules fall back to conventional globs\n")
        return {}


# --------------------------------------------------------------- repo-specifics detection
def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _pkg_manager(repo: Path) -> tuple[str, str]:
    if (repo / "pnpm-lock.yaml").exists():
        return "pnpm", "pnpm"
    if (repo / "yarn.lock").exists():
        return "yarn", "yarn"
    return "npm", "npm run"


def detect_repo_specifics(stem: str, repo: Path, svc: dict) -> list[str]:
    """Return markdown bullet lines describing THIS repo's real build/test/lint commands."""
    if not repo.is_dir():
        return [f"- (repo path `{repo}` not found at generation time — confirm commands from the repo)"]

    if stem == "dotnet":
        slns = sorted(repo.glob("*.sln")) or sorted(repo.glob("**/*.sln"))
        sln = slns[0].name if slns else None
        tfm = ""
        for csproj in list(repo.glob("**/*.csproj"))[:8]:
            m = re.search(r"<TargetFramework>([^<]+)</TargetFramework>", _read(csproj))
            if m:
                tfm = m.group(1).strip()
                break
        target = f" {sln}" if sln else ""
        return [
            f"- **Build:** `dotnet build{target}`",
            f"- **Test:** `dotnet test{target}`",
            "- **Lint/format:** `dotnet format --verify-no-changes`",
            f"- **Solution:** {sln or '> TODO (no .sln found)'}"
            + (f" · **TargetFramework:** {tfm}" if tfm else ""),
        ]

    if stem in ("react", "angular"):
        pkg = _read(repo / "package.json")
        scripts: dict[str, str] = {}
        try:
            scripts = (json.loads(pkg).get("scripts") or {}) if pkg else {}
        except json.JSONDecodeError:
            scripts = {}
        pm_name, run = _pkg_manager(repo)

        def cmd(name: str, default: str) -> str:
            return f"{run} {name}" if name in scripts else default

        if stem == "react":
            return [
                f"- **Build:** `{cmd('build', run + ' build')}`",
                f"- **Test:** `{cmd('test', run + ' test')}`",
                f"- **Lint:** `{cmd('lint', run + ' lint')}`",
                f"- **Package manager:** {pm_name}",
            ]
        return [
            f"- **Build:** `{cmd('build', 'ng build')}`",
            f"- **Test:** `{cmd('test', 'ng test --watch=false --browsers=ChromeHeadless')}`",
            f"- **Lint:** `{cmd('lint', 'ng lint')}`",
            f"- **Package manager:** {pm_name}",
        ]

    if stem == "flutter":
        name = ""
        m = re.search(r"^name:\s*(\S+)", _read(repo / "pubspec.yaml"), re.MULTILINE)
        if m:
            name = m.group(1)
        return [
            "- **Build:** `flutter build apk --debug`",
            "- **Test:** `flutter test`",
            "- **Lint:** `flutter analyze`",
            f"- **Package:** {name or '> TODO (no pubspec.yaml name)'}",
        ]

    if stem == "python":
        framework = (svc.get("framework") or "").strip()
        has_pyproject = (repo / "pyproject.toml").exists()
        install = "pip install -e ." if has_pyproject else "pip install -r requirements.txt"
        return [
            f"- **Build/install:** `{install}`",
            "- **Test:** `pytest -q`",
            "- **Lint:** `ruff check .`",
            f"- **Framework:** {framework or '> TODO (set scan-config `framework`: fastapi|flask|django-rest)'}",
        ]

    if stem == "go":
        module = ""
        m = re.search(r"^module\s+(\S+)", _read(repo / "go.mod"), re.MULTILINE)
        if m:
            module = m.group(1)
        lint = "golangci-lint run" if (repo / ".golangci.yml").exists() or (repo / ".golangci.yaml").exists() else "go vet ./..."
        return [
            "- **Build:** `go build ./...`",
            "- **Test:** `go test ./...`",
            f"- **Lint:** `{lint}`",
            f"- **Module:** {module or '> TODO (no go.mod)'}",
        ]

    # generic
    found = [f for f in ("Makefile", "package.json", "pyproject.toml", "go.mod", "pom.xml", "build.gradle") if (repo / f).exists()]
    return [
        "- **Build:** `> TODO (confirm from repo)`",
        "- **Test:** `> TODO (confirm from repo)`",
        "- **Lint:** `> TODO (confirm from repo)`",
        f"- **Build files detected:** {', '.join(found) if found else 'none — read CI config'}",
    ]


# --------------------------------------------------------------------------- writing
def _should_write(target: Path, *, profile: bool = False) -> tuple[bool, str]:
    """Idempotency gate: write if absent or previously generated by us; never clobber team files."""
    if not target.exists():
        return True, "create"
    text = _read(target)
    if profile:
        generated = PROFILE_MARKER in text
    else:
        metadata = parse_frontmatter(text).get("metadata")
        generated = isinstance(metadata, dict) and metadata.get("generated-by") == GENERATOR_NAME
    if generated:
        return True, "refresh"
    return False, "skip (team file)"


def _repo_specifics_block(stem: str, repo: Path, svc: dict) -> str:
    """The exact `<!-- BEGIN: repo-specifics -->…END` block for THIS repo (used by gen + drift)."""
    bullets = detect_repo_specifics(stem, repo, svc)
    return "<!-- BEGIN: repo-specifics -->\n" + "\n".join(bullets) + "\n<!-- END: repo-specifics -->"


def render_profile(stem: str, repo: Path, svc: dict) -> str:
    base = _read(PROFILES_DIR / f"{stem}.md")
    block = _repo_specifics_block(stem, repo, svc)
    if REPO_SPECIFICS_RE.search(base):
        base = REPO_SPECIFICS_RE.sub(lambda _: block, base, count=1)
    # Stamp the file as ours (so refreshes are idempotent; never clobbers a team copy).
    if PROFILE_MARKER not in base:
        base = base.rstrip() + f"\n\n{PROFILE_MARKER}\n"
    return base


def render_wrapper(template: str, skill: dict, repo_id: str, stack_display: str, kbdir: str) -> str:
    flow_rel = f"{kbdir}/_templates/repo-skills/{skill['name']}.md"
    out = template
    out = out.replace("{{SKILL_NAME}}", skill["name"])
    out = out.replace("{{SKILL_DESCRIPTION}}", skill["description"].replace("\n", " ").strip())
    out = out.replace("{{REPO_ID}}", repo_id)
    out = out.replace("{{STACK_DISPLAY}}", stack_display)
    out = out.replace("{{KBDIR}}", kbdir)
    out = out.replace("{{FLOW_TEMPLATE_REL}}", flow_rel)
    return out


def _skill_targets(repo: Path, skills: list[dict], roots: tuple[Path, ...]) -> Iterator[tuple[dict, Path, bool]]:
    for relative_root in roots:
        root = repo / relative_root
        for skill in skills:
            target = root / skill["name"] / "SKILL.md"
            symlinked = relative_root == CODEX_SKILLS and any(
                path.is_symlink() for path in (root.parent, root, target.parent, target)
            )
            yield skill, target, symlinked


def generate_for_service(svc: dict, code_root: Path, kbdir: str, skills: list[dict], wrapper_tpl: str,
                         dry_run: bool, inv: dict | None = None, *,
                         skill_roots: tuple[Path, ...] = (CLAUDE_SKILLS,)) -> dict:
    repo_id = svc.get("id", "?")
    path = svc.get("path", "")
    language = svc.get("language", "")
    stem = profile_stem_for(language)
    stack_display = parse_frontmatter(_read(PROFILES_DIR / f"{stem}.md")).get("display", stem)
    repo = (code_root / path).resolve()
    claude = repo / ".claude"

    actions = []  # (relpath, status)

    # 1) stack-profile.md
    prof_target = claude / "stack-profile.md"
    write, status = _should_write(prof_target, profile=True)
    actions.append((prof_target.relative_to(code_root).as_posix(), status))
    if write and not dry_run:
        prof_target.parent.mkdir(parents=True, exist_ok=True)
        prof_target.write_text(render_profile(stem, repo, svc), encoding="utf-8")

    # 2) skill wrappers
    for skill, skill_target, symlinked in _skill_targets(repo, skills, skill_roots):
        write, status = (False, "skip (symlink)") if symlinked else _should_write(skill_target)
        actions.append((skill_target.relative_to(code_root).as_posix(), status))
        if write and not dry_run:
            skill_target.parent.mkdir(parents=True, exist_ok=True)
            skill_target.write_text(
                render_wrapper(wrapper_tpl, skill, repo_id, stack_display, kbdir), encoding="utf-8"
            )

    # 3) path-scoped convention rules — globs bound to THIS repo's real layout (scanner-derived,
    #    then pruned to what exists); a rule that matches nothing in the repo is not shipped.
    emitted_rules = []
    for rule in load_stack_rules(stem):
        paths = resolve_rule_paths(rule, repo, inv)
        if not paths:
            continue  # convention doesn't fit this repo's structure -> no dead rule
        emitted_rules.append(rule["name"])
        rule_target = claude / "rules" / f"{rule['name']}.md"
        write, status = _should_write(rule_target)
        actions.append((rule_target.relative_to(code_root).as_posix(), status))
        if write and not dry_run:
            rule_target.parent.mkdir(parents=True, exist_ok=True)
            rule_target.write_text(render_rule(rule, paths, repo_id, stack_display), encoding="utf-8")

    return {
        "id": repo_id,
        "path": path,
        "language": language,
        "profile": stem,
        "skills": [s["name"] for s in skills],
        "rules": emitted_rules,
        "actions": actions,
    }


# --------------------------------------------------------------------------- check
def check() -> int:
    """Validate the shipped library + any generated artifacts are well-formed. Exit 1 on problems."""
    problems = []
    # Shipped profiles: required sections + language frontmatter.
    required_sections = ["## Verify", "## Layout", "## Conventions", "<!-- BEGIN: repo-specifics -->"]
    seen_languages = set()
    for stem in list(LANGUAGE_TO_PROFILE.values()) + ["_generic"]:
        p = PROFILES_DIR / f"{stem}.md"
        if not p.exists():
            problems.append(f"missing profile: {p.relative_to(KB).as_posix()}")
            continue
        text = _read(p)
        fm = parse_frontmatter(text)
        if "language" not in fm:
            problems.append(f"{p.name}: frontmatter missing `language`")
        else:
            seen_languages.add(str(fm["language"]))
        for sec in required_sections:
            if sec not in text:
                problems.append(f"{p.name}: missing `{sec}`")
    for lang in LANGUAGE_TO_PROFILE:
        if lang not in seen_languages:
            problems.append(f"no profile declares language: {lang}")
    # Wrapper template placeholders.
    wtxt = _read(WRAPPER_TEMPLATE)
    for ph in ("{{SKILL_NAME}}", "{{SKILL_DESCRIPTION}}", "{{REPO_ID}}", "{{STACK_DISPLAY}}", "{{KBDIR}}", "{{FLOW_TEMPLATE_REL}}"):
        if ph not in wtxt:
            problems.append(f"wrapper template missing placeholder {ph}")
    # Flow templates well-formed.
    skills = discover_skill_templates()
    if not skills:
        problems.append("no repo-skill flow templates found")
    for sk in skills:
        if not sk["description"]:
            problems.append(f"flow template {sk['name']}.md: empty description")

    # Path-scoped rule sidecars (optional per stack) are well-formed when present.
    n_rules = 0
    for stem in list(LANGUAGE_TO_PROFILE.values()) + ["_generic"]:
        src = PROFILES_DIR / f"{stem}.rules.yml"
        if not src.exists():
            continue
        try:
            data = yaml.safe_load(_read(src)) or {}
        except yaml.YAMLError as exc:
            problems.append(f"{src.name}: invalid YAML ({exc})")
            continue
        raw = data.get("rules", []) or []
        if not isinstance(raw, list) or not raw:
            problems.append(f"{src.name}: `rules:` must be a non-empty list")
            continue
        seen: set[str] = set()
        for i, r in enumerate(raw):
            if not isinstance(r, dict):
                problems.append(f"{src.name}: rule #{i} is not a mapping")
                continue
            nm = r.get("name")
            if not nm:
                problems.append(f"{src.name}: rule #{i} missing `name`")
            elif nm in seen:
                problems.append(f"{src.name}: duplicate rule name `{nm}`")
            else:
                seen.add(nm)
            if not isinstance(r.get("paths"), list) or not r.get("paths"):
                problems.append(f"{src.name}: rule `{nm}` needs a non-empty `paths` list")
            if not r.get("body"):
                problems.append(f"{src.name}: rule `{nm}` missing `body`")
            df = r.get("derive_from")
            if df is not None and df not in SCAN_CATEGORIES:
                problems.append(f"{src.name}: rule `{nm}` has unknown derive_from `{df}` "
                                f"(allowed: {', '.join(sorted(SCAN_CATEGORIES))})")
        n_rules += len(load_stack_rules(stem))

    if problems:
        sys.stderr.write("gen-repo-skills --check FAILED:\n  " + "\n  ".join(problems) + "\n")
        return 1
    print(f"gen-repo-skills --check OK: {len(skills)} skill templates, "
          f"{len(LANGUAGE_TO_PROFILE) + 1} profiles, {n_rules} path-scoped rules, wrapper valid.")
    return 0


# --------------------------------------------------------------------------- drift
def compute_drift(services: list[dict], code_root: Path, selected: list[dict], inventories: dict | None = None,
                  *, skill_roots: tuple[Path, ...] = (CLAUDE_SKILLS,)) -> list[tuple[str, str]]:
    """Report repos whose generated kit no longer matches reality (pure → unit-testable).

    Staleness signals include:
      - stack-profile's auto-detected build/test block != what we'd detect from the repo NOW
        (the repo's commands/solution/scripts changed) → "stale";
      - a skill the adaptive rule now selects has no SKILL.md in the repo → "missing skill"
        (e.g. the project started using the REQ workflow after onboarding);
      - a path-scoped rule is missing, or a Codex wrapper is blocked by a symlink.
    A team-owned profile (no generator marker) disables drift checks for the Claude kit.
    """
    issues: list[tuple[str, str]] = []
    for svc in services:
        sid = svc.get("id", "?")
        stem = profile_stem_for(svc.get("language", ""))
        repo = (code_root / svc.get("path", "")).resolve()
        claude = repo / ".claude"
        prof = claude / "stack-profile.md"
        if not prof.exists():
            issues.append((sid, "stack-profile missing — run /kb-generate Bước 5.9"))
            continue
        text = _read(prof)
        generated_profile = PROFILE_MARKER in text
        if generated_profile and _repo_specifics_block(stem, repo, svc) not in text:
            issues.append((sid, "stack-profile STALE: repo build/test/layout changed — regenerate"))
        roots = skill_roots if generated_profile else tuple(root for root in skill_roots if root == CODEX_SKILLS)
        for skill, target, symlinked in _skill_targets(repo, selected, roots):
            if symlinked:
                issues.append((sid, f"symlinked skill path {target.relative_to(repo).as_posix()} — check destination"))
            elif not target.exists():
                location = f" at {target.relative_to(repo).as_posix()}" if target.is_relative_to(repo / CODEX_SKILLS) else ""
                issues.append((sid, f"missing now-optimal skill /{skill['name']}{location} — regenerate"))
        if not generated_profile:
            continue
        inv = (inventories or {}).get(sid)
        for rule in load_stack_rules(stem):
            if not resolve_rule_paths(rule, repo, inv):
                continue  # rule wouldn't be shipped for this repo's layout — not expected
            if not (claude / "rules" / f"{rule['name']}.md").exists():
                issues.append((sid, f"missing path-scoped rule {rule['name']} — regenerate"))
    return issues


def _report_drift(issues: list[tuple[str, str]], repo_count: int, *, codex: bool, service: str | None) -> int:
    if not issues:
        print(f"gen-repo-skills --drift OK: {repo_count} repo(s) in sync with their generated kit.")
        return 0
    sys.stderr.write("gen-repo-skills --drift found stale kits:\n")
    for sid, msg in issues:
        sys.stderr.write(f"  • {sid}: {msg}\n")
    codex_flag = " --codex" if codex else ""
    service_flag = f" --service {shlex.quote(service)}" if service else " [--service <id>]"
    sys.stderr.write(f"Fix: python3 _meta/scripts/gen-repo-skills.py{codex_flag}{service_flag}\n")
    return 1


# --------------------------------------------------------------------------- main
def load_services() -> tuple[list[dict], Path]:
    if not SCAN_CONFIG.exists():
        sys.stderr.write(f"scan-config not found: {SCAN_CONFIG} (run /kb-generate Bước 2 first)\n")
        sys.exit(2)
    cfg = yaml.safe_load(_read(SCAN_CONFIG)) or {}
    services = cfg.get("services", []) or []
    code_root = (KB / (cfg.get("code_root") or "..")).resolve()
    return services, code_root


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--service", help="only this service id")
    ap.add_argument("--codex", action="store_true", help="include .agents/skills/ wrappers")
    ap.add_argument("--dry-run", action="store_true", help="print the plan; write nothing")
    ap.add_argument("--check", action="store_true", help="validate library + artifacts; exit 1 on problems")
    ap.add_argument("--drift", action="store_true", help="report repos whose generated kit is stale; exit 1 on drift")
    ap.add_argument("--json", action="store_true", help="machine-readable plan")
    args = ap.parse_args(argv)

    if args.check:
        return check()
    skill_roots = (CLAUDE_SKILLS, CODEX_SKILLS) if args.codex else (CLAUDE_SKILLS,)

    services, code_root = load_services()
    if args.service is not None:
        services = [s for s in services if s.get("id") == args.service]
        if not services:
            sys.stderr.write(f"no service with id={args.service}\n")
            return 2

    req_workflow = kb_uses_req_workflow()
    all_skills = discover_skill_templates()
    selected, skipped = select_skills_for_repo(all_skills, req_workflow)
    # Scan once so rule globs bind to each repo's real layout (best-effort; {} -> conventional).
    inventories = _scan_inventories(args.service)
    if args.drift:
        issues = compute_drift(services, code_root, selected, inventories, skill_roots=skill_roots)
        return _report_drift(issues, len(services), codex=args.codex, service=args.service)

    kbdir = f"../{KB.name}"  # how a repo refers back to the KB (sibling dir)
    wrapper_tpl = _read(WRAPPER_TEMPLATE)
    results = [
        generate_for_service(svc, code_root, kbdir, selected, wrapper_tpl, args.dry_run,
                             inv=inventories.get(svc.get("id", "")), skill_roots=skill_roots)
        for svc in services
    ]

    plan = {
        "code_root": str(code_root),
        "kbdir": kbdir,
        "req_workflow": req_workflow,
        "selected_skills": [s["name"] for s in selected],
        "skipped_skills": [{"name": n, "reason": r} for n, r in skipped],
        "repos": results,
        "dry_run": args.dry_run,
    }

    if args.json:
        print(json.dumps(plan, indent=2))
        return 0

    mode = "PLAN (dry-run)" if args.dry_run else "GENERATED"
    print(f"gen-repo-skills — {mode}")
    print(f"  KB: {KB.name}   code_root: {code_root}")
    print(f"  REQ workflow in use: {req_workflow}  →  skills: {', '.join(plan['selected_skills']) or '(none)'}")
    for name, reason in skipped:
        print(f"  skipped /{name}: {reason}")
    for res in results:
        print(f"\n  • {res['id']}  [{res['language']} → {res['profile']}]")
        print(f"      rules: {', '.join(res['rules']) or '(none for this stack)'}")
        for rel, status in res["actions"]:
            print(f"      {status:18} {rel}")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
