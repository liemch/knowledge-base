"""
test_scan_code_units.py — Unit tests for pure/deterministic functions in scan-code.py.

Covers:
- _nearest_method_name        (dotnet handler resolution)
- _python_nearest_def         (python handler resolution)
- _ts_nearest_method          (TypeScript method resolution)
- _ng_resolve                 (Angular HTTP-call path resolution)
- _ng_resolve_code            (Angular permission code resolution)
- _strip_ts_comments          (comment stripping)
- _fl_resolve                 (Flutter const interpolation)
- walk_files                  (file walker with ignore patterns)
- git_head                    (graceful fallback when not in a git repo)
- read_text                   (graceful OSError handling)
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from conftest import MINI_REPO_DIR, load_script

scan_code = load_script("scan-code")


# ---------------------------------------------------------------------------
# _nearest_method_name  (C# / dotnet)
# ---------------------------------------------------------------------------

class TestNearestMethodNameDotnet:
    def test_finds_public_async_method(self):
        snippet = """
            [HttpGet]
            public async Task<IActionResult> GetOrders(int page)
            {
        """
        name = scan_code._nearest_method_name(snippet, 0)
        assert name == "GetOrders"

    def test_finds_public_sync_method(self):
        snippet = "   public IActionResult CreateOrder([FromBody] object dto) {"
        assert scan_code._nearest_method_name(snippet, 0) == "CreateOrder"

    def test_finds_internal_method(self):
        snippet = "   internal IActionResult Process() {"
        assert scan_code._nearest_method_name(snippet, 0) == "Process"

    def test_returns_question_mark_when_no_method(self):
        snippet = "// no method here at all"
        assert scan_code._nearest_method_name(snippet, 0) == "?"

    def test_truncates_search_window_to_400_chars(self):
        # Beyond 400 chars the scanner won't look — pin current behaviour.
        long_gap = " " * 450
        snippet = long_gap + "public IActionResult FarAway() {"
        # The function starts looking at after_pos=0 and scans 400 chars.
        # `FarAway` is at offset 450 — outside the window → should return "?"
        assert scan_code._nearest_method_name(snippet, 0) == "?"


# ---------------------------------------------------------------------------
# _python_nearest_def  (Python FastAPI/Flask)
# ---------------------------------------------------------------------------

class TestPythonNearestDef:
    def test_finds_def_after_decorator(self):
        snippet = "\ndef list_items():\n    return []"
        assert scan_code._python_nearest_def(snippet, 0) == "list_items"

    def test_finds_async_def(self):
        snippet = "\nasync def create_order():\n    ..."
        assert scan_code._python_nearest_def(snippet, 0) == "create_order"

    def test_returns_question_mark_when_none(self):
        snippet = "# no def here"
        assert scan_code._python_nearest_def(snippet, 0) == "?"

    def test_window_limited_to_400_chars(self):
        # Pin current scanner behaviour: searches 400 chars after after_pos.
        long_gap = "#" * 450 + "\n"
        snippet = long_gap + "def far_away():"
        assert scan_code._python_nearest_def(snippet, 0) == "?"


# ---------------------------------------------------------------------------
# _ts_nearest_method  (TypeScript Angular)
# ---------------------------------------------------------------------------

class TestTsNearestMethod:
    def test_finds_method_name_before_call(self):
        text = "  getAll() {\n    return this.baseApiService.get('/api')\n  }"
        # Position right before "this.baseApiService.get"
        pos = text.index("this.baseApiService")
        name = scan_code._ts_nearest_method(text, pos)
        assert name == "getAll"

    def test_returns_question_mark_when_none(self):
        text = "const x = baseApiService.get('/url')"
        name = scan_code._ts_nearest_method(text, 0)
        assert name == "?"


# ---------------------------------------------------------------------------
# _strip_ts_comments
# ---------------------------------------------------------------------------

class TestStripTsComments:
    def test_removes_block_comment(self):
        text = "const a = 1; /* remove this */ const b = 2;"
        result = scan_code._strip_ts_comments(text)
        assert "remove this" not in result
        assert "const a = 1;" in result
        assert "const b = 2;" in result

    def test_removes_line_comment(self):
        text = "const x = 1; // line comment\nconst y = 2;"
        result = scan_code._strip_ts_comments(text)
        assert "line comment" not in result
        assert "const y = 2;" in result

    def test_preserves_url_double_slash(self):
        """URLs with :// must NOT be stripped (they're not comments)."""
        text = "const url = 'https://example.com/api';"
        result = scan_code._strip_ts_comments(text)
        assert "https://example.com" in result

    def test_removes_multiline_block_comment(self):
        text = "a /* block\nspanning\nlines */ b"
        result = scan_code._strip_ts_comments(text)
        assert "block" not in result
        assert "spanning" not in result
        assert "a" in result and "b" in result


# ---------------------------------------------------------------------------
# _ng_resolve  (Angular HTTP-call path resolver)
# ---------------------------------------------------------------------------

class TestNgResolve:
    def test_bare_literal_string_returns_stripped(self):
        result = scan_code._ng_resolve("'/api/v1/items'", {})
        assert result == "/api/v1/items"

    def test_identifier_resolved_from_consts(self):
        consts = {"basePath": "'/products/api/v1'"}
        result = scan_code._ng_resolve("basePath", consts)
        # Strips surrounding quotes from the const value
        assert result == "/products/api/v1"

    def test_template_literal_with_this_ref(self):
        consts = {"basePath": "'/products/api/v1'"}
        result = scan_code._ng_resolve("`${this.basePath}/items`", consts)
        assert result == "/products/api/v1/items"

    def test_template_literal_unknown_var_becomes_param(self):
        result = scan_code._ng_resolve("`/api/${unknown}`", {})
        assert result == "/api/:param"


# ---------------------------------------------------------------------------
# _ng_resolve_code  (Angular permission code resolver)
# ---------------------------------------------------------------------------

class TestNgResolveCode:
    def test_bare_literal_returned_unchanged(self):
        assert scan_code._ng_resolve_code("dashboard", {}) == "dashboard"

    def test_dotted_lower_returns_last_segment(self):
        # Repo convention: action code key == string value → last segment as fallback.
        result = scan_code._ng_resolve_code("permissions.readOrders", {})
        assert result == "readOrders"

    def test_resolved_from_perm_consts(self):
        perm_consts = {"PERM.VIEW": "view-orders"}
        assert scan_code._ng_resolve_code("PERM.VIEW", perm_consts) == "view-orders"


# ---------------------------------------------------------------------------
# _fl_resolve  (Flutter constant interpolation)
# ---------------------------------------------------------------------------

class TestFlResolve:
    def test_static_path_unchanged(self):
        assert scan_code._fl_resolve("/api/v1/products", {}) == "/api/v1/products"

    def test_interpolation_resolved(self):
        consts = {"base": "/api/v1"}
        result = scan_code._fl_resolve("${base}/orders", consts)
        assert result == "/api/v1/orders"

    def test_two_pass_chained_resolution(self):
        consts = {"base": "/api", "full": "${base}/v1"}
        result = scan_code._fl_resolve("${full}/users", consts)
        assert result == "/api/v1/users"

    def test_unknown_var_becomes_param(self):
        result = scan_code._fl_resolve("${unknown}/items", {})
        assert result == ":param/items"


# ---------------------------------------------------------------------------
# walk_files  (file walker with ignore patterns)
# ---------------------------------------------------------------------------

class TestWalkFiles:
    def test_yields_matching_suffix(self, tmp_path):
        (tmp_path / "a.py").write_text("x")
        (tmp_path / "b.txt").write_text("y")
        files = list(scan_code.walk_files(tmp_path, ".py", []))
        assert len(files) == 1
        assert files[0].suffix == ".py"

    def test_ignore_pattern_excludes_file(self, tmp_path):
        (tmp_path / "skip_me.py").write_text("x")
        (tmp_path / "keep_me.py").write_text("y")
        files = list(scan_code.walk_files(tmp_path, ".py", ["skip_me.py"]))
        names = [f.name for f in files]
        assert "skip_me.py" not in names
        assert "keep_me.py" in names

    def test_ignore_glob_pattern(self, tmp_path):
        (tmp_path / "test_foo.py").write_text("x")
        (tmp_path / "main.py").write_text("y")
        files = list(scan_code.walk_files(tmp_path, ".py", ["test_*.py"]))
        names = [f.name for f in files]
        assert "test_foo.py" not in names
        assert "main.py" in names

    def test_empty_dir_yields_nothing(self, tmp_path):
        assert list(scan_code.walk_files(tmp_path, ".py", [])) == []

    def test_recursive_walk(self, tmp_path):
        sub = tmp_path / "sub"
        sub.mkdir()
        (sub / "deep.py").write_text("x")
        files = list(scan_code.walk_files(tmp_path, ".py", []))
        assert any(f.name == "deep.py" for f in files)


# ---------------------------------------------------------------------------
# git_head  (graceful fallback)
# ---------------------------------------------------------------------------

class TestGitHead:
    def test_returns_unknown_for_non_git_dir(self, tmp_path):
        result = scan_code.git_head(tmp_path)
        assert result == "unknown"

    def test_returns_sha_for_git_repo(self):
        """The knowledge-base repo itself is a git repo — should return a SHA."""
        from conftest import REPO_ROOT
        result = scan_code.git_head(REPO_ROOT)
        # Should be a 40-char hex SHA or "unknown" (offline/no git).
        assert result == "unknown" or (len(result) == 40 and all(c in "0123456789abcdef" for c in result))


# ---------------------------------------------------------------------------
# read_text  (graceful OSError)
# ---------------------------------------------------------------------------

class TestReadText:
    def test_reads_valid_file(self, tmp_path):
        f = tmp_path / "hello.txt"
        f.write_text("hello world", encoding="utf-8")
        assert scan_code.read_text(f) == "hello world"

    def test_returns_empty_string_for_missing_file(self, tmp_path):
        missing = tmp_path / "no_such_file.txt"
        assert scan_code.read_text(missing) == ""

    def test_returns_empty_string_for_directory(self, tmp_path):
        # IsADirectoryError is caught
        assert scan_code.read_text(tmp_path) == ""


# ---------------------------------------------------------------------------
# Dotnet controller detection edge cases
# ---------------------------------------------------------------------------

class TestDotnetControllerEdgeCases:
    """Extra edge-case tests for the dotnet detector."""

    def test_non_controller_file_ignored(self, tmp_path):
        """A .cs file without Controller in the name produces no endpoints."""
        (tmp_path / "Helper.cs").write_text(
            '[HttpGet]\npublic IActionResult DoThing() {}'
        )
        svc = {"id": "test", "path": ""}
        inv = scan_code.scan_dotnet(svc, tmp_path, [], {})
        assert inv.endpoints == []

    def test_worker_without_schedule(self, tmp_path):
        """BackgroundService with no cron annotation → schedule is None."""
        (tmp_path / "Worker.cs").write_text(
            "public class MyWorker : BackgroundService { "
            "protected override async Task ExecuteAsync(CancellationToken ct) {} }"
        )
        svc = {"id": "test", "path": ""}
        inv = scan_code.scan_dotnet(svc, tmp_path, [], {})
        assert len(inv.workers) == 1
        assert inv.workers[0].schedule is None

    def test_permissions_deduplicated(self, tmp_path):
        """Duplicate permission strings are deduplicated in output."""
        (tmp_path / "Perms.cs").write_text(
            '// PermissionDefinitionProvider\n'
            'const string A = "Orders.View";\n'
            'const string B = "Orders.View";\n'
            'const string C = "Orders.Create";\n'
        )
        svc = {"id": "test", "path": ""}
        inv = scan_code.scan_dotnet(svc, tmp_path, [], {})
        assert inv.permissions.count("Orders.View") == 1

    def test_http_verb_handlefunc_becomes_wildcard(self, tmp_path):
        """Go-style: HandleFunc verb → '*' method."""
        # This is actually a GO scanner behaviour — verified here for clarity.
        (tmp_path / "routes.go").write_text(
            'r.HandleFunc("/ping", pingHandler)\n'
        )
        svc = {"id": "test", "path": ""}
        inv = scan_code.scan_go(svc, tmp_path, [], {})
        assert len(inv.endpoints) == 1
        assert inv.endpoints[0].method == "*"


# ---------------------------------------------------------------------------
# Python framework variants
# ---------------------------------------------------------------------------

class TestPythonFlaskDetector:
    def test_flask_route_with_methods(self, tmp_path):
        (tmp_path / "app.py").write_text(
            "@app.route('/users', methods=['GET', 'POST'])\ndef users(): pass\n"
        )
        svc = {"id": "test", "path": "", "framework": "flask"}
        inv = scan_code.scan_python(svc, tmp_path, [], {})
        methods = {e.method for e in inv.endpoints}
        assert "GET" in methods
        assert "POST" in methods

    def test_django_rest_path(self, tmp_path):
        (tmp_path / "urls.py").write_text(
            "path('api/users/', UserViewSet)\n"
        )
        svc = {"id": "test", "path": "", "framework": "django-rest"}
        inv = scan_code.scan_python(svc, tmp_path, [], {})
        assert len(inv.endpoints) == 1
        assert inv.endpoints[0].method == "*"
        assert inv.endpoints[0].path == "api/users/"


# ---------------------------------------------------------------------------
# Angular comment stripping does not ghost routes
# ---------------------------------------------------------------------------

class TestAngularCommentedRoutes:
    def test_commented_route_not_detected(self, tmp_path):
        """Routes inside /* */ comments must NOT be emitted."""
        routing_dir = tmp_path / "src"
        routing_dir.mkdir()
        (routing_dir / "app-routing.module.ts").write_text(
            "/*\n{ path: 'secret', component: HiddenComponent }\n*/\n"
            "const routes = [{ path: 'real', component: RealComponent }];\n"
        )
        svc = {
            "id": "ng",
            "path": "",
            "routing_glob": "src/*-routing.module.ts",
            "service_glob": "src/*.service.ts",
        }
        inv = scan_code.scan_angular(svc, tmp_path, [], {})
        paths = [r.path for r in inv.web_routes]
        assert "secret" not in paths
        assert "real" in paths


# ---------------------------------------------------------------------------
# Known bug documentation (do NOT fix here — tests-only lane)
# ---------------------------------------------------------------------------

class TestKnownBugDocumentation:
    """
    These tests DOCUMENT current (possibly buggy) behaviour.
    They assert what the code ACTUALLY does, not what it should do.
    A TODO(bug) comment accompanies each known issue.
    """

    def test_dotnet_controller_detected_for_real_controller(self, tmp_path):
        """
        Regression (was: scan-code.py line 159 dead-literal / always-true guard).

        Real MVC controllers — flagged by `[ApiController]` OR inheriting
        `ControllerBase` — must still be scanned for endpoints after the
        controller-guard fix. (The old guard also matched a regex-as-literal
        string `":\\s*ControllerBase"` and an always-true `or "Controller" in
        text`; both removed — see `kb_tools/scanners/regex_scanners.py` /
        `csharp_ast.py`.)
        """
        cs_file = tmp_path / "OrdersController.cs"
        cs_file.write_text(
            "[ApiController]\n"
            "[Route(\"api/v1/orders\")]\n"
            "public class OrdersController : ControllerBase\n"
            "{\n"
            "    [HttpGet]\n"
            "    public IActionResult GetAll() { return Ok(); }\n"
            "}\n"
        )
        svc = {"id": "test", "path": "", "route_prefix": ""}
        inv = scan_code.scan_dotnet(svc, tmp_path, [], {})
        assert len(inv.endpoints) == 1
        assert inv.endpoints[0].method == "GET"

    def test_dotnet_non_controller_file_not_scanned(self, tmp_path):
        """
        Regression for the false-positive the old guard allowed.

        A *Controller-named* file that is NOT a real controller (no
        `[ApiController]`, does not inherit `ControllerBase`) must produce NO
        endpoints. Before the fix, `or "Controller" in text` made the inner
        guard always true for any file with "Controller" in its name, so such
        files were wrongly scanned.
        """
        cs_file = tmp_path / "OrdersControllerConstants.cs"
        cs_file.write_text(
            "// Not a controller — just a constants holder named *Controller*.\n"
            "public static class OrdersControllerConstants\n"
            "{\n"
            "    public const string Tag = \"orders\";\n"
            "}\n"
        )
        svc = {"id": "test", "path": "", "route_prefix": ""}
        inv = scan_code.scan_dotnet(svc, tmp_path, [], {})
        assert inv.endpoints == []


# ---------------------------------------------------------------------------
# resolve_permission_constants  (composed C# const permission keys)
# ---------------------------------------------------------------------------

from kb_tools.scanners.regex_scanners import resolve_permission_constants  # noqa: E402


class TestComposedPermissionConstants:
    """Composed permission constants (Base + ".Action") — the literal-only regex
    misses these entirely, so a scanner without resolution emits 0 keys for the
    dominant ABP/.NET idiom. The resolver is framework-neutral: it works for any
    C# project that composes keys, and leaves literal-style projects unchanged.
    """

    ABP = (
        "public static class SalesPermissions\n"
        "{\n"
        '    public const string GroupName = "CrmSales";\n'
        "    public static class Opportunity\n"
        "    {\n"
        '        public const string Default = GroupName + ".Opportunity";\n'
        '        public const string View = Default + ".View";\n'
        '        public const string ViewAll = Default + ".ViewAll";\n'
        '        //public const string SelfAssign = Default + ".SelfAssign";\n'
        "    }\n"
        "    public static class Lead\n"
        "    {\n"
        '        public const string Default = GroupName + ".Lead";\n'
        '        public const string View = Default + ".View";\n'
        "    }\n"
        "}\n"
    )

    def test_resolves_abp_composed_keys(self):
        keys = set(resolve_permission_constants(self.ABP))
        assert "CrmSales.Opportunity.View" in keys
        assert "CrmSales.Opportunity.ViewAll" in keys
        assert "CrmSales.Lead.View" in keys  # per-class Default scoping is correct

    def test_drops_intermediate_roots(self):
        """GroupName + each class Default are referenced as bases → not leaves."""
        keys = set(resolve_permission_constants(self.ABP))
        assert "CrmSales" not in keys
        assert "CrmSales.Opportunity" not in keys
        assert "CrmSales.Lead" not in keys

    def test_ignores_commented_out_declaration(self):
        keys = set(resolve_permission_constants(self.ABP))
        assert "CrmSales.Opportunity.SelfAssign" not in keys

    def test_composed_single_dot_leaf_is_not_abp_specific(self):
        """Non-ABP shape (Group + '.Action', one dot) is still resolved."""
        text = (
            'const string Group = "Orders";\n'
            'const string View = Group + ".View";\n'
            'const string Edit = Group + ".Edit";\n'
        )
        assert set(resolve_permission_constants(text)) == {"Orders.View", "Orders.Edit"}

    def test_literal_only_file_unchanged(self):
        """Literal-style permissions resolve to the same value the regex already
        emits → no new/spurious keys for non-composed C# projects."""
        text = (
            'const string View = "Products.View";\n'
            'const string Create = "Products.Create";\n'
        )
        assert set(resolve_permission_constants(text)) == {"Products.View", "Products.Create"}

    def test_rejects_non_permission_shaped_values(self):
        """URL / path / version constants must never be harvested as permissions."""
        text = (
            'const string Host = "api.example.com";\n'
            'const string Url = Host + "/v2/orders";\n'
            'const string Ver = "1.2.3";\n'
        )
        assert resolve_permission_constants(text) == []

    def test_integration_through_scan_dotnet(self, tmp_path):
        """End-to-end: composed keys surface in ServiceInventory.permissions."""
        (tmp_path / "SalesPermissions.cs").write_text(self.ABP)
        svc = {"id": "test", "path": ""}
        inv = scan_code.scan_dotnet(svc, tmp_path, [], {})
        assert "CrmSales.Opportunity.ViewAll" in inv.permissions
        assert "CrmSales" not in inv.permissions
