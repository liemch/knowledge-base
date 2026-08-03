"""
test_gen_agent_context_units.py — `_meta/scripts/gen-agent-context.py`'s `link` command.

Covers the "workspace root = FULL MIRROR" design (2026-07-16, see the script's module
docstring for the empirical findings behind it): every agent, every skill, and every hook
EXCEPT `block-write-outside-kb.sh` get symlinked into the workspace root's `.claude/`, and
`settings.json` mirrors the KB's full `permissions` block with each hook wired on its real
matcher. `link --service` stays curated/unchanged (2 read-only agents, 3 hooks, no skills).

Regression coverage for a real bug caught while building this: `inject-kb-routing.sh` /
`inject-kb-nudge.sh` must appear ONLY under SessionStart/UserPromptSubmit — an earlier draft
also dumped them onto the `Bash` PreToolUse matcher because `_all_hook_names()` lists every
`.sh` file and `HOOK_MATCHERS.get(h, "Bash")` defaults anything unlisted to `Bash`.

The module resolves `KB`/`WS` from its own file location at import time (`kb_root(__file__)`),
so tests monkeypatch those two globals to point at a synthetic fixture tree instead of the
real repo — running this against the real filesystem would mutate the developer's actual
workspace root, which is exactly the footgun these tests exist to prevent.
"""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from conftest import load_script

gac = load_script("gen-agent-context")


@pytest.fixture
def kb(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A synthetic KB tree with just enough shape for `link_root`/`link_service` to run:
    agents/*.md, .claude/hooks/*.sh (all 6 real names), .claude/skills/<name>/SKILL.md,
    .claude/settings.json (with a deny+allow permissions block to mirror)."""
    root = tmp_path / "knowledge-base"
    ws = tmp_path  # workspace root = KB's parent, matching the real convention

    (root / "agents").mkdir(parents=True)
    for name in ("kb-explore", "kb-navigator", "kb-feature-task", "kb-drive"):
        (root / "agents" / f"{name}.md").write_text(f"# {name}\n", encoding="utf-8")
    (root / "agents" / "README.md").write_text("# index, not an agent\n", encoding="utf-8")

    hooks_dir = root / ".claude" / "hooks"
    hooks_dir.mkdir(parents=True)
    for name in (
        "inject-kb-routing.sh", "inject-kb-nudge.sh", "block-secret-read.sh",
        "block-git-at-root.sh", "block-write-outside-kb.sh", "block-drive-out-of-scope.sh",
    ):
        (hooks_dir / name).write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")

    skills_dir = root / ".claude" / "skills"
    skills_dir.mkdir(parents=True)
    (skills_dir / "README.md").write_text("# index, not a skill\n", encoding="utf-8")
    for name in ("kb-audit", "kb-feature-task"):
        (skills_dir / name).mkdir()
        (skills_dir / name / "SKILL.md").write_text(f"# {name} skill\n", encoding="utf-8")

    (root / ".claude" / "settings.json").write_text(
        json.dumps({
            "$schema": "https://json.schemastore.org/claude-code-settings.json",
            "permissions": {
                "deny": ["Read(**/.env.production)", "Bash(git push --force:*)"],
                "allow": ["Bash(python3:*)", "Bash(./_meta/scripts/*:*)"],
            },
        }),
        encoding="utf-8",
    )

    monkeypatch.setattr(gac, "KB", root)
    monkeypatch.setattr(gac, "WS", ws)
    yield root


def test_link_root_mirrors_every_agent_except_readme(kb: Path):
    gac.link_root(dry_run=False)
    linked = {p.name for p in (gac.WS / ".claude" / "agents").iterdir()}
    assert linked == {"kb-explore.md", "kb-navigator.md", "kb-feature-task.md", "kb-drive.md"}


def test_link_root_excludes_block_write_outside_kb_but_symlinks_the_rest(kb: Path):
    gac.link_root(dry_run=False)
    linked = {p.name for p in (gac.WS / ".claude" / "hooks").iterdir()}
    assert "block-write-outside-kb.sh" not in linked
    assert linked == {
        "inject-kb-routing.sh", "inject-kb-nudge.sh", "block-secret-read.sh",
        "block-git-at-root.sh", "block-drive-out-of-scope.sh",
    }


def test_link_root_mirrors_every_skill_except_readme(kb: Path):
    gac.link_root(dry_run=False)
    linked = {p.name for p in (gac.WS / ".claude" / "skills").iterdir()}
    assert linked == {"kb-audit", "kb-feature-task"}
    # A symlinked skill directory must resolve to real SKILL.md content, not a broken link.
    assert (gac.WS / ".claude" / "skills" / "kb-audit" / "SKILL.md").read_text(encoding="utf-8") == (
        "# kb-audit skill\n"
    )


def test_link_root_settings_json_no_duplicate_inject_hooks_on_pretooluse(kb: Path):
    """Regression test: inject-kb-routing.sh / inject-kb-nudge.sh must NOT also land on the
    `Bash` PreToolUse matcher — they belong exclusively to SessionStart/UserPromptSubmit."""
    gac.link_root(dry_run=False)
    settings = json.loads((gac.WS / ".claude" / "settings.json").read_text(encoding="utf-8"))

    session_start_cmds = [
        h["command"] for h in settings["hooks"]["SessionStart"][0]["hooks"]
    ]
    user_prompt_cmds = [
        h["command"] for h in settings["hooks"]["UserPromptSubmit"][0]["hooks"]
    ]
    assert any("inject-kb-routing.sh" in c for c in session_start_cmds)
    assert any("inject-kb-nudge.sh" in c for c in user_prompt_cmds)

    pretooluse_cmds = [
        h["command"]
        for entry in settings["hooks"]["PreToolUse"]
        for h in entry["hooks"]
    ]
    assert not any("inject-kb-routing.sh" in c for c in pretooluse_cmds)
    assert not any("inject-kb-nudge.sh" in c for c in pretooluse_cmds)
    # block-write-outside-kb.sh must never be registered at the root either.
    assert not any("block-write-outside-kb.sh" in c for c in pretooluse_cmds)


def test_link_root_settings_json_hooks_grouped_by_real_matcher(kb: Path):
    gac.link_root(dry_run=False)
    settings = json.loads((gac.WS / ".claude" / "settings.json").read_text(encoding="utf-8"))
    by_matcher = {entry["matcher"]: entry["hooks"] for entry in settings["hooks"]["PreToolUse"]}

    assert "mcp__claude_ai_Google_Drive__.*" in by_matcher
    assert any("block-drive-out-of-scope.sh" in h["command"] for h in by_matcher["mcp__claude_ai_Google_Drive__.*"])

    assert "Bash" in by_matcher
    bash_cmds = [h["command"] for h in by_matcher["Bash"]]
    assert any("block-git-at-root.sh" in c for c in bash_cmds)
    assert any("block-secret-read.sh" in c for c in bash_cmds)


def test_link_root_settings_json_mirrors_full_permissions(kb: Path):
    """Full mirror means BOTH deny and allow are copied — a deliberate, explicitly-confirmed
    scope decision (unlike the curated `link --service` path, which strips to deny-only)."""
    gac.link_root(dry_run=False)
    settings = json.loads((gac.WS / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert settings["permissions"]["deny"] == ["Read(**/.env.production)", "Bash(git push --force:*)"]
    assert settings["permissions"]["allow"] == ["Bash(python3:*)", "Bash(./_meta/scripts/*:*)"]


def test_link_root_dry_run_writes_nothing(kb: Path):
    gac.link_root(dry_run=True)
    assert not (gac.WS / ".claude").exists()


def test_link_root_is_idempotent_and_self_heals_a_renamed_agent(kb: Path):
    """Re-running after an agent rename (the real NHA/HRM bug this whole feature traces back
    to) must refresh the stale symlink instead of leaving it dangling or skipping it as if it
    were a hand-authored team file."""
    gac.link_root(dry_run=False)
    stale_link = gac.WS / ".claude" / "agents" / "kb-drive.md"
    assert stale_link.is_symlink()

    # Simulate the source agent being renamed (old target now gone).
    (kb / "agents" / "kb-drive.md").rename(kb / "agents" / "kb-drive-v2.md")

    gac.link_root(dry_run=False)  # re-run: kb-drive.md is now a broken symlink upstream
    assert not stale_link.exists()  # old name's symlink target no longer exists -> gone/broken
    new_link = gac.WS / ".claude" / "agents" / "kb-drive-v2.md"
    assert new_link.exists() and new_link.is_symlink()


def test_link_root_never_clobbers_a_real_team_authored_file(kb: Path):
    agents_dir = gac.WS / ".claude" / "agents"
    agents_dir.mkdir(parents=True)
    team_file = agents_dir / "kb-explore.md"
    team_file.write_text("# hand-authored, not a symlink\n", encoding="utf-8")

    gac.link_root(dry_run=False)
    assert not team_file.is_symlink()
    assert team_file.read_text(encoding="utf-8") == "# hand-authored, not a symlink\n"


def test_link_service_stays_curated_no_skills_no_write_outside_kb_hook(kb: Path):
    gac.link_service("some-service", dry_run=False)
    target = gac.WS / "some-service" / ".claude"
    linked_agents = {p.name for p in (target / "agents").iterdir()}
    linked_hooks = {p.name for p in (target / "hooks").iterdir()}

    assert linked_agents == {"kb-explore.md", "kb-navigator.md"}
    assert linked_hooks == {"inject-kb-routing.sh", "inject-kb-nudge.sh", "block-secret-read.sh"}
    assert not (target / "skills").exists()

    settings = json.loads((target / "settings.json").read_text(encoding="utf-8"))
    # Curated deny-only filter (DENY_KEEP_RE): Read(...)/destructive-git survive, `allow` is
    # dropped entirely — unlike the full-mirror root path.
    assert settings["permissions"] == {
        "deny": ["Read(**/.env.production)", "Bash(git push --force:*)"]
    }
    assert "allow" not in settings["permissions"]
