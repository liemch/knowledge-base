"""scan-config ``extract:`` + ``ref`` — config-driven extraction."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from conftest import needs_symlinks
from kb_tools.fsutil import checkout_ref
from kb_tools.inventory import Endpoint, ServiceInventory
from kb_tools.scan import scan_all
from kb_tools.scanners.extract import _permissions, parse_routes

CONFIG = r"""
code_root: ".."
services:
  - id: api
    path: api
    language: dotnet
    extract:
      permissions:
        attribute_regex: '\bNeeds\(\s*Act\.(?P<action>\w+)\s*,\s*(?P<codes>[^)]*)\)'
        constant_files: [Codes.cs]
      jobs:
        - regex: '\bJob<(?P<handler>\w+)>\(\s*"(?P<name>\w+)"\s*,\s*"(?P<cron>[^"]+)"'
      tables:
        context_glob: '**/*DbContext.cs'
      topics:
        - '\bTopics\[\s*"(?P<key>\w+)"'
"""

SOURCES = {
    "Codes.cs": 'public static class Codes { public const string ROOT = "APP"; public const string ORDER = ROOT + ".ORDER"; }',
    "OrderController.cs": """
[ApiController]
[Route("api/order")]
public class OrderController : ControllerBase
{
    [HttpGet("list")]
    [Needs(Act.VIEW, Codes.ORDER)]
    public Task<X> List() => null;

    // [Needs(Act.DELETE, Codes.ORDER)]
    [HttpPost("free")]
    public Task<X> Free() => null;
}
""",
    "Jobs.cs": 'Job<SweepWorker>("sweep", "0 2 * * *");',
    "Kafka.cs": 'var t = options.Topics["OrderCreated"];',
    "Cti/Order.cs": 'namespace App.Cti;\n[Table("ORDERS", Schema = "CTI")]\npublic class Order {}',
    "Fcm/Order.cs": 'namespace App.Fcm;\n[Table("FCM_ORDERS")]\npublic class Order {}',
    "AppDbContext.cs": """
using App.Fcm;
public class AppDbContext
{
    public DbSet<Order> Orders { get; set; }
    public DbSet<Note> Notes { get; set; }
    void M(ModelBuilder b) { b.HasDefaultSchema("FCM"); }
}
""",
}


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True, capture_output=True,
    )


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    api = tmp_path / "api"
    for rel, text in SOURCES.items():
        (api / rel).parent.mkdir(parents=True, exist_ok=True)
        (api / rel).write_text(text, encoding="utf-8")
    _git(api, "init", "-q", "-b", "main")
    _git(api, "add", "-A")
    _git(api, "commit", "-qm", "x")
    kb = tmp_path / "kb"
    (kb / "_meta" / "config").mkdir(parents=True)
    (kb / "_meta" / "config" / "scan-config.yml").write_text(CONFIG, encoding="utf-8")
    return kb


def test_extracts_everything_configured(workspace):
    api = scan_all(root=workspace)["services"]["api"]
    assert api["permissions"] == ["APP.ORDER:VIEW"]
    assert [e.get("permission") for e in api["endpoints"]] == ["APP.ORDER:VIEW", None]
    assert [(w["name"], w["schedule"]) for w in api["workers"]] == [("sweep (SweepWorker)", "0 2 * * *")]
    assert [t["key"] for t in api["topics"]] == ["OrderCreated"]
    tables = {t["entity"]: (t["schema"], t["table"], t["source"]) for t in api["tables"]}
    assert tables == {"Order": ("FCM", "FCM_ORDERS", "attribute"), "Note": ("FCM", "Notes", "dbset-name")}


def test_ref_scans_committed_code_not_working_tree(workspace):
    config = workspace / "_meta" / "config" / "scan-config.yml"
    config.write_text("scan_ref: main\n" + CONFIG, encoding="utf-8")
    (workspace.parent / "api" / "Jobs.cs").write_text("// gone", encoding="utf-8")
    api = scan_all(root=workspace)["services"]["api"]
    assert api["ref"] == "main"
    assert len(api["source_commit"]) == 40
    assert api["workers"]


@needs_symlinks
def test_link_leaving_the_repo_is_skipped(workspace):
    repo = workspace.parent / "api"
    (repo / "outside.md").symlink_to("../kb/_meta/config/scan-config.yml")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "link")
    with checkout_ref(repo, "main") as (tree, _):
        assert not (tree / "outside.md").exists()
        assert (tree / "Jobs.cs").is_file()


def test_unknown_ref_is_refused(workspace):
    with pytest.raises(ValueError), checkout_ref(workspace.parent / "api", "origin/nope"):
        pass


def test_permission_stays_on_its_endpoint_when_the_detector_skips_one():
    text = '[HttpPost("a")]\n[Needs(Act.ADD, "X")]\nvoid A() {}\n\n[HttpPost("b")]\n[Needs(Act.DEL, "Y")]\nvoid B() {}\n'
    endpoint = Endpoint(method="POST", path="/api/b", handler="B", file="c.cs")
    inv = ServiceInventory(id="s", language="dotnet", path=".", endpoints=[endpoint])
    spec = {"attribute_regex": r"Needs\(Act\.(?P<action>\w+),\s*(?P<codes>[^)]*)\)"}
    _permissions(inv, {"c.cs": text}, spec)
    assert endpoint.permission == "Y:DEL"


def test_routes_nest_and_skip_wrappers():
    text = """
export const r = () => [{ path: "contract", children: [
  { path: "", element: <Guard p={x.y}><List /></Guard> },
  { path: ":id", element: <Detail /> },
]}];
"""
    routes = {r.path: r.component for r in parse_routes(text, "r.tsx", ["Guard"])}
    assert routes == {"/contract": "List", "/contract/:id": "Detail"}
