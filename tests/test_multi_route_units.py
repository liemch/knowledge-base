"""A controller with several class-level [Route]s exposes every method under each."""
from __future__ import annotations

import pytest

from kb_tools.inventory import Endpoint
from kb_tools.scanners import regex_scanners
from kb_tools.scanners.csharp_ast import TREE_SITTER_AVAILABLE, scan_dotnet_ast
from kb_tools.scanners.extract import _pair

CONTROLLER = '''namespace X;

[Route("api/accounts")]
[Route("api/dba")]
[ApiController]
public class AvatarController : ControllerBase
{
    [HttpPost("avatar")]
    public Task<IActionResult> Update() => null;

    [HttpGet]
    [Route("ignored-method-route")]
    public Task<IActionResult> List() => null;
}
'''
SCANNERS = [regex_scanners.scan_dotnet] + ([scan_dotnet_ast] if TREE_SITTER_AVAILABLE else [])


@pytest.mark.parametrize("scan", SCANNERS)
def test_every_class_route_is_listed(tmp_path, scan):
    (tmp_path / "AvatarController.cs").write_text(CONTROLLER, encoding="utf-8")
    inv = scan({"id": "api", "path": ".", "route_prefix": ""}, tmp_path, [], {})
    assert sorted((e.method, e.path) for e in inv.endpoints) == [
        ("GET", "/api/accounts"), ("GET", "/api/dba"),
        ("POST", "/api/accounts/avatar"), ("POST", "/api/dba/avatar"),
    ]


def test_each_alias_pairs_with_the_same_attribute():
    endpoints = [
        Endpoint(method="POST", path=p, handler="Update", file="a.cs")
        for p in ("/api/accounts/avatar", "/api/dba/avatar")
    ]
    pairs = list(_pair(endpoints, CONTROLLER))
    assert [e.path for e, _ in pairs] == [e.path for e in endpoints]
    assert pairs[0][1].start() == pairs[1][1].start()
