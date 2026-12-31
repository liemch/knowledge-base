from __future__ import annotations

import tomllib

import yaml

from conftest import REPO_ROOT, needs_repo_symlinks


@needs_repo_symlinks
def test_codex_loads_shared_skills_and_scripts():
    skills = REPO_ROOT / ".agents" / "skills"
    source = REPO_ROOT / ".claude" / "skills"
    assert not skills.readlink().is_absolute()
    assert skills.samefile(source)
    assert (skills / "kb-review/scripts/check-cross-file-sync.py").is_file()
    for skill in source.glob("*/SKILL.md"):
        frontmatter = yaml.safe_load(skill.read_text(encoding="utf-8").split("---", 2)[1])
        assert frontmatter["name"] == skill.parent.name
        assert frontmatter["description"].strip(), skill


@needs_repo_symlinks
def test_codex_roles_follow_the_shared_guides_and_read_only_restrictions():
    guides = {p.stem: p for p in (REPO_ROOT / "agents").glob("kb-*.md")}
    roles = {p.stem: p for p in (REPO_ROOT / ".codex/agents").glob("kb-*.toml")}
    assert guides and roles.keys() == guides.keys()
    for name, guide in guides.items():
        assert (REPO_ROOT / ".claude/agents" / guide.name).samefile(guide)
        header = yaml.safe_load(guide.read_text(encoding="utf-8").split("---", 2)[1])
        role = tomllib.loads(roles[name].read_text(encoding="utf-8"))
        assert role["name"] == header["name"] == name
        assert role["description"].strip(), name
        assert {"model", "model_reasoning_effort", "approval_policy"}.isdisjoint(role), name
        assert f"agents/{guide.name}" in role["developer_instructions"]
        tools = {tool.strip() for tool in header["tools"].split(",")}
        if tools.isdisjoint({"Edit", "Write"}):
            assert role["sandbox_mode"] == "read-only", name
