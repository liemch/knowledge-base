#!/usr/bin/env python3
"""
gen-agent-context.py — Deterministic helpers for `/kb-generate` Bước 5.8 (agent-context)
and the Bước 2 CHANGELOG reset safety net.

Called by `/kb-generate`:

  - `reset-changelog` : Bước 2 mục 5 — reset `CHANGELOG.md` to a clean project log the first
    time a KB is scaffolded without going through `scripts/init-knowledge.sh` (e.g. migrate).
    Marker-gated → idempotent, never clobbers project entries already present.
  - `link --root`     : Bước 5.8 — **FULL MIRROR** of the KB's `agents/`, `.claude/agents/`,
    `.claude/hooks/`, `.claude/skills/` into the workspace root's `.claude/`, plus a
    `settings.json` derived from the KB's own settings (full `permissions` + every hook wired
    on its real matcher). Never touches source code.
  - `link --service <path>` : same idea for a single sibling repo, but still **CURATED**
    (2 read-only agents + 3 hooks, no skills) — a different, not-yet-validated trade-off than
    the workspace root (see "Why root is full-mirror but a repo isn't" below).

Why the workspace root is a FULL mirror (not curated) as of 2026-07-16:
  Empirically found two facts that make the workspace root the ONLY place a session should
  start from: (1) Claude Code registers skills/slash-commands AND subagents fixed to the
  project root at session startup — `cd` mid-session does not re-scan a child directory's
  `.claude/skills`/`.claude/agents` (verified: `/kb-audit` → "Unknown command" in a session
  started at the workspace root before this fix; `/add-dir` doesn't help either — it only
  grants filesystem access, not skill registration). (2) `.claude/hooks/block-write-outside-kb.sh`
  finds the KB root by walking UP from cwd — from a session started INSIDE the KB, editing a
  sibling source repo (exactly what `kb-feature-task`/`kb-implement-from-req` are supposed to
  do) is **blocked** (exit 2); from a session started at the workspace root, the same hook's
  upward walk never finds the KB (a child, not an ancestor), falls back to treating cwd itself
  as the KB root, and every path under the workspace — KB included — passes. So starting
  inside the KB gives you working skills but a source-edit lane that's accidentally blocked;
  starting at the workspace root gives you both working skills (once mirrored here) AND
  unblocked source edits. Hence: mirror everything needed to work entirely from the workspace
  root, and treat "start a session inside the KB directory" as no longer the recommended flow.

This is the mechanical half of Bước 5.8 (mirror symlinks + settings.json); the prose content
of `CLAUDE.md` (What this workspace is, routing rule, service map, …) is still authored by the
skill from the manifest — that part is not deterministic and stays inline in `SKILL.md`.

Usage:
    ./_meta/scripts/gen-agent-context.py reset-changelog --project "Acme Orders"
    ./_meta/scripts/gen-agent-context.py link --root
    ./_meta/scripts/gen-agent-context.py link --service billing-api
    ./_meta/scripts/gen-agent-context.py link --root --dry-run
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

# Make kb_tools importable when run standalone (CI lightweight jobs don't `pip install -e .`).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

KB = kb_root(Path(__file__).resolve())
WS = KB.parent  # workspace root = code_root ('..') — Bước 2 asserts this convention

CHANGELOG_MARKER = (
    "<!-- project-changelog: reset at scaffold — engine dev history lives upstream "
    "(origin/main), not here -->"
)

# Curated allow-list for a SIBLING REPO (`link --service`) — read-only agents useful regardless
# of cwd. Unchanged / still curated: a repo's own `.claude/` is for that repo's dev-skills
# (gen-repo-skills.py), not a place to also expose every KB-authoring agent.
CURATED_AGENTS = ("kb-explore", "kb-navigator")
# Hooks shipped everywhere vs. root-only (block-git-at-root.sh only makes sense where there is
# no repo-local `.git`).
COMMON_HOOKS = ("inject-kb-routing.sh", "inject-kb-nudge.sh", "block-secret-read.sh")
ROOT_ONLY_HOOKS = ("block-git-at-root.sh",)

# Matcher for each hook, as wired in the KB's own `.claude/settings.json` — reused verbatim so
# the workspace-root mirror behaves identically (see module docstring for why root = full mirror).
HOOK_MATCHERS = {
    "block-git-at-root.sh": "Bash",
    "block-secret-read.sh": "Bash",
    "block-write-outside-kb.sh": "Edit|Write|MultiEdit",
    "block-drive-out-of-scope.sh": "mcp__claude_ai_Google_Drive__.*",
}

# `inject-kb-routing.sh`/`inject-kb-nudge.sh` are ALWAYS registered on SessionStart/UserPromptSubmit
# (hardcoded `ss`/`up` blocks in `mk_settings`) — they must be excluded from the PreToolUse guard
# set passed as `settings_hooks`, or they'd ALSO land on a `Bash` PreToolUse matcher (via
# `HOOK_MATCHERS.get(h, "Bash")`'s default), firing twice for the wrong event shape.
INJECT_HOOKS = ("inject-kb-routing.sh", "inject-kb-nudge.sh")

# `block-write-outside-kb.sh` finds "the KB root" by walking UP from cwd. At the workspace root
# that walk never reaches the KB (a child, not an ancestor), so it falls back to treating cwd
# itself as the KB root — every path under the workspace then passes `is_under_kb`, i.e. the hook
# is a structural no-op there REGARDLESS of whether it's wired in. Registering it anyway would be
# security theater (implies a guard that does nothing) — so the full mirror deliberately excludes
# it. This is a considered omission, not an oversight: don't add it back to `_all_hook_names()`'s
# root usage without re-solving the underlying no-op (e.g. teaching the hook to also treat "cwd is
# the parent of a directory with CLAUDE.md+_meta/manifest.yml" as being inside the KB).
ROOT_MIRROR_EXCLUDE_HOOKS = ("block-write-outside-kb.sh",)

DENY_KEEP_RE = re.compile(r"^Read|rm -rf|push --force|push -f")


def _all_agent_names() -> tuple[str, ...]:
    """Every real agent under `agents/*.md` except the index `README.md`."""
    return tuple(sorted(p.stem for p in (KB / "agents").glob("*.md") if p.name != "README.md"))


def _all_hook_names() -> tuple[str, ...]:
    """Every hook script under `.claude/hooks/*.sh`."""
    return tuple(sorted(p.name for p in (KB / ".claude" / "hooks").glob("*.sh")))


def _all_skill_names() -> tuple[str, ...]:
    """Every skill directory under `.claude/skills/` except the index `README.md`."""
    return tuple(
        sorted(p.name for p in (KB / ".claude" / "skills").iterdir() if p.is_dir())
    )


# --------------------------------------------------------------------------- reset-changelog
def reset_changelog(path: Path, project: str) -> str:
    """Reset CHANGELOG.md to a clean project log (idempotent — no-op if marker already present)."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if CHANGELOG_MARKER in text:
        return "✓ CHANGELOG.md đã là log dự án (marker có) — giữ nguyên, chỉ append"
    m = re.search(r"(?m)^## \[", text)
    preamble = text[: m.start()].rstrip() if m else "# Changelog"
    path.write_text(
        f"{preamble}\n\n{CHANGELOG_MARKER}\n\n## [Unreleased]\n\n### Added\n"
        f"- Khởi tạo knowledge base cho {project} (scaffold từ KB-template engine). "
        "Lịch sử phát triển engine nằm ở upstream git (`origin/main`), KHÔNG trộn vào changelog dự án này.\n",
        encoding="utf-8",
    )
    return f"✓ CHANGELOG.md reset → log dự án {project} (engine history giữ ở upstream)"


# --------------------------------------------------------------------------- rel_link
def rel_link(target: Path, linkpath: Path, dry_run: bool = False) -> str:
    """Relative symlink `linkpath` -> `target`. Never clobbers a real (non-symlink) team file."""
    if linkpath.exists() and not linkpath.is_symlink():
        return "skip (team file)"
    if dry_run:
        return "WOULD LINK" if not linkpath.exists() else "WOULD REFRESH"
    linkpath.parent.mkdir(parents=True, exist_ok=True)
    rel = os.path.relpath(target, linkpath.parent)
    if linkpath.is_symlink() or linkpath.exists():
        linkpath.unlink()
    linkpath.symlink_to(rel)
    return "linked"


# --------------------------------------------------------------------------- mk_settings
def mk_settings(
    base_settings: Path, out: Path, hooks: list[str], dry_run: bool = False, full_mirror: bool = False
) -> str:
    """`.claude/settings.json` for the workspace root / a repo, derived from the KB's own settings
    baseline, and registers the KB-first hook pair (SessionStart + UserPromptSubmit) + the given
    PreToolUse guard hooks.

    Two modes:
      - Curated (`full_mirror=False`, used by `link --service`): keeps only the always-safe deny
        rules (Read(...) + destructive git/rm), all guard hooks wired on a single `Bash` matcher.
      - Full mirror (`full_mirror=True`, used by `link --root` — see module docstring for why):
        copies the KB's ENTIRE `permissions` block (deny + allow) verbatim, and wires each hook
        on its REAL matcher (from `HOOK_MATCHERS`) exactly as the KB wires it for itself — so a
        session started at the workspace root behaves identically to one started inside the KB,
        for every guard except `block-write-outside-kb.sh` (which structurally can't tell "the
        workspace" from "the KB" once cwd starts a level up — see module docstring).
    """
    base = {}
    if base_settings.exists():
        try:
            base = json.loads(base_settings.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            base = {}

    if full_mirror:
        permissions = base.get("permissions") or {}
    else:
        deny = (base.get("permissions") or {}).get("deny") or []
        permissions = {"deny": [d for d in deny if DENY_KEEP_RE.search(d)]}

    ss = [{"type": "command", "command": "$CLAUDE_PROJECT_DIR/.claude/hooks/inject-kb-routing.sh", "timeout": 10}]
    up = [{"type": "command", "command": "$CLAUDE_PROJECT_DIR/.claude/hooks/inject-kb-nudge.sh", "timeout": 5}]

    if full_mirror:
        # Group hooks by their real matcher so each fires on the same event it does inside the KB.
        by_matcher: dict[str, list[dict]] = {}
        for h in hooks:
            matcher = HOOK_MATCHERS.get(h, "Bash")
            by_matcher.setdefault(matcher, []).append(
                {"type": "command", "command": f"$CLAUDE_PROJECT_DIR/.claude/hooks/{h}", "timeout": 10}
            )
        pretooluse = [{"matcher": m, "hooks": hk} for m, hk in by_matcher.items()]
    else:
        hk = [
            {"type": "command", "command": f"$CLAUDE_PROJECT_DIR/.claude/hooks/{h}", "timeout": 10}
            for h in hooks
        ]
        pretooluse = [{"matcher": "Bash", "hooks": hk}]

    result = {
        "$schema": base.get("$schema", "https://json.schemastore.org/claude-code-settings.json"),
        "permissions": permissions,
        "hooks": {
            "SessionStart": [{"hooks": ss}],
            "UserPromptSubmit": [{"hooks": up}],
            "PreToolUse": pretooluse,
        },
    }
    if dry_run:
        return "WOULD WRITE"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return "written"


# --------------------------------------------------------------------------- link (orchestrate)
def link_target(
    target_dir: Path,
    agents: tuple[str, ...],
    hooks: tuple[str, ...],
    settings_hooks: list[str],
    dry_run: bool,
    skills: tuple[str, ...] = (),
    full_mirror: bool = False,
) -> list[tuple[str, str]]:
    actions: list[tuple[str, str]] = []
    for a in agents:
        link = target_dir / "agents" / f"{a}.md"
        status = rel_link(KB / "agents" / f"{a}.md", link, dry_run)
        actions.append((str(link), status))
    for h in hooks:
        link = target_dir / "hooks" / h
        status = rel_link(KB / ".claude" / "hooks" / h, link, dry_run)
        actions.append((str(link), status))
    for s in skills:
        link = target_dir / "skills" / s
        status = rel_link(KB / ".claude" / "skills" / s, link, dry_run)
        actions.append((str(link), status))
    settings_out = target_dir / "settings.json"
    status = mk_settings(KB / ".claude" / "settings.json", settings_out, settings_hooks, dry_run, full_mirror=full_mirror)
    actions.append((str(settings_out), status))
    return actions


def link_root(dry_run: bool) -> list[tuple[str, str]]:
    """FULL MIRROR at the workspace root — every agent, every skill, and every hook EXCEPT
    `block-write-outside-kb.sh` (see `ROOT_MIRROR_EXCLUDE_HOOKS` — it's a structural no-op here
    and registering it anyway would be security theater). See module docstring for why the root
    is the one place that gets (almost) everything."""
    root_hooks = tuple(h for h in _all_hook_names() if h not in ROOT_MIRROR_EXCLUDE_HOOKS)
    # `settings_hooks` (PreToolUse guard registration) excludes the two inject-* hooks — they're
    # already wired on SessionStart/UserPromptSubmit inside `mk_settings` itself.
    guard_hooks = [h for h in root_hooks if h not in INJECT_HOOKS]
    return link_target(
        WS / ".claude",
        _all_agent_names(),
        root_hooks,
        guard_hooks,
        dry_run,
        skills=_all_skill_names(),
        full_mirror=True,
    )


def link_service(service_path: str, dry_run: bool) -> list[tuple[str, str]]:
    """CURATED at a sibling repo — unchanged (2 read-only agents, 3 hooks, no skills). A repo's
    own dev-skills come from `gen-repo-skills.py` (Bước 2), not from mirroring the KB here."""
    return link_target(
        WS / service_path / ".claude",
        CURATED_AGENTS,
        COMMON_HOOKS,
        ["block-secret-read.sh"],
        dry_run,
    )


# --------------------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_reset = sub.add_parser("reset-changelog", help="reset CHANGELOG.md to a clean project log (idempotent)")
    p_reset.add_argument("--path", default=str(KB / "CHANGELOG.md"), help="CHANGELOG.md path (default: KB root)")
    p_reset.add_argument("--project", required=True, help="project name for the seed entry")

    p_link = sub.add_parser("link", help="symlink curated agent-context (agents/hooks/settings.json)")
    scope = p_link.add_mutually_exclusive_group(required=True)
    scope.add_argument("--root", action="store_true", help="link workspace root (../)")
    scope.add_argument("--service", help="repo path (relative to workspace root) to link instead of root")
    p_link.add_argument("--dry-run", action="store_true", help="print the plan; write nothing")

    args = ap.parse_args(argv)

    if args.cmd == "reset-changelog":
        print(reset_changelog(Path(args.path), args.project))
        return 0

    if args.cmd == "link":
        actions = link_root(args.dry_run) if args.root else link_service(args.service, args.dry_run)
        mode = "PLAN (dry-run)" if args.dry_run else "LINKED"
        scope_label = "workspace root" if args.root else args.service
        print(f"gen-agent-context link — {mode} ({scope_label})")
        for path, status in actions:
            print(f"  {status:16} {path}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
