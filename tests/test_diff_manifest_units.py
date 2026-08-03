"""
test_diff_manifest_units.py — Unit tests for diff-manifest.py pure functions.

Covers:
- manifest_endpoints    (extract endpoint strings from manifest dict)
- manifest_permissions  (extract permission strings from manifest dict)
- manifest_grpc         (extract gRPC method strings from manifest dict)
- scan_endpoints        (extract endpoint strings from scan JSON)
- scan_permissions      (extract permission strings from scan JSON)
- scan_grpc             (extract gRPC method strings from scan JSON)
- diff                  (three-bucket diff: matches / undocumented / stale)
"""
from __future__ import annotations

import pytest

from conftest import load_script

diff_manifest = load_script("diff-manifest")


# ---------------------------------------------------------------------------
# Helpers — fixture dicts
# ---------------------------------------------------------------------------

def _manifest(features=None, services=None) -> dict:
    return {
        "features": features or [],
        "services": services or [],
    }


def _scan(services: dict | None = None) -> dict:
    return {"services": services or {}}


# ---------------------------------------------------------------------------
# manifest_endpoints
# ---------------------------------------------------------------------------

class TestManifestEndpoints:
    def test_empty_manifest_returns_empty_set(self):
        assert diff_manifest.manifest_endpoints(_manifest()) == set()

    def test_single_endpoint(self):
        m = _manifest(features=[{"endpoints": ["GET /orders"]}])
        assert diff_manifest.manifest_endpoints(m) == {"GET /orders"}

    def test_multiple_features_merged(self):
        m = _manifest(features=[
            {"endpoints": ["GET /orders", "POST /orders"]},
            {"endpoints": ["DELETE /orders/{id}"]},
        ])
        result = diff_manifest.manifest_endpoints(m)
        assert result == {"GET /orders", "POST /orders", "DELETE /orders/{id}"}

    def test_whitespace_stripped(self):
        m = _manifest(features=[{"endpoints": ["  GET /items  "]}])
        assert "GET /items" in diff_manifest.manifest_endpoints(m)

    def test_feature_without_endpoints_key_skipped(self):
        m = _manifest(features=[{"permissions": ["perm1"]}])
        assert diff_manifest.manifest_endpoints(m) == set()

    def test_feature_with_none_endpoints_skipped(self):
        # Regression: explicit-null list field (`endpoints: ~` in YAML) must be
        # treated as missing/empty — contributes nothing, returns empty set (no crash).
        # Bug: feat.get("endpoints", []) returns None (not the default) when the key
        # is present with a null value, so `for ep in None` raises TypeError.
        m = _manifest(features=[{"endpoints": None}])
        assert diff_manifest.manifest_endpoints(m) == set()


# ---------------------------------------------------------------------------
# manifest_permissions
# ---------------------------------------------------------------------------

class TestManifestPermissions:
    def test_empty_manifest_returns_empty(self):
        assert diff_manifest.manifest_permissions(_manifest()) == set()

    def test_extracts_permissions_from_features(self):
        m = _manifest(features=[
            {"permissions": ["Orders.View", "Orders.Create"]},
            {"permissions": ["Users.Admin"]},
        ])
        result = diff_manifest.manifest_permissions(m)
        assert result == {"Orders.View", "Orders.Create", "Users.Admin"}

    def test_strips_whitespace(self):
        m = _manifest(features=[{"permissions": ["  Orders.View  "]}])
        assert "Orders.View" in diff_manifest.manifest_permissions(m)

    def test_feature_with_none_permissions_skipped(self):
        # Regression: explicit-null list field (`permissions: ~` in YAML) must be
        # treated as missing/empty — contributes nothing, returns empty set (no crash).
        # Bug: feat.get("permissions", []) returns None when the key is present with a
        # null value, so `for p in None` raises TypeError.
        m = _manifest(features=[{"permissions": None}])
        assert diff_manifest.manifest_permissions(m) == set()


# ---------------------------------------------------------------------------
# manifest_grpc
# ---------------------------------------------------------------------------

class TestManifestGrpc:
    def test_empty_services_returns_empty(self):
        assert diff_manifest.manifest_grpc(_manifest()) == set()

    def test_extracts_exposed_grpc_methods(self):
        m = _manifest(services=[
            {"grpc_methods_exposed": ["OrderService.GetOrder", "OrderService.CreateOrder"]},
        ])
        result = diff_manifest.manifest_grpc(m)
        assert "OrderService.GetOrder" in result
        assert "OrderService.CreateOrder" in result

    def test_extracts_grpc_clients(self):
        m = _manifest(services=[
            {"grpc_clients": ["UserService.GetUser"]},
        ])
        assert "UserService.GetUser" in diff_manifest.manifest_grpc(m)

    def test_none_grpc_methods_skipped(self):
        m = _manifest(services=[{"grpc_methods_exposed": None, "grpc_clients": None}])
        assert diff_manifest.manifest_grpc(m) == set()


# ---------------------------------------------------------------------------
# scan_endpoints
# ---------------------------------------------------------------------------

class TestScanEndpoints:
    def test_empty_scan_returns_empty(self):
        assert diff_manifest.scan_endpoints(_scan()) == set()

    def test_extracts_from_single_service(self):
        s = _scan({"orders": {"endpoints": [
            {"method": "GET", "path": "/orders"},
            {"method": "POST", "path": "/orders"},
        ]}})
        result = diff_manifest.scan_endpoints(s)
        assert "GET /orders" in result
        assert "POST /orders" in result

    def test_merges_multiple_services(self):
        s = _scan({
            "orders": {"endpoints": [{"method": "GET", "path": "/orders"}]},
            "items": {"endpoints": [{"method": "GET", "path": "/items"}]},
        })
        result = diff_manifest.scan_endpoints(s)
        assert "GET /orders" in result
        assert "GET /items" in result

    def test_empty_endpoints_list(self):
        s = _scan({"svc": {"endpoints": []}})
        assert diff_manifest.scan_endpoints(s) == set()

    def test_service_with_none_endpoints_skipped(self):
        # Regression: explicit-null list field (`endpoints: ~` in YAML) on a scan
        # service must be treated as missing/empty — contributes nothing, returns
        # empty set (no crash).
        # Bug: s.get("endpoints", []) returns None when the key is present with a
        # null value, so `for ep in None` raises TypeError.
        s = _scan({"svc": {"endpoints": None}})
        assert diff_manifest.scan_endpoints(s) == set()


# ---------------------------------------------------------------------------
# scan_permissions
# ---------------------------------------------------------------------------

class TestScanPermissions:
    def test_empty_scan_returns_empty(self):
        assert diff_manifest.scan_permissions(_scan()) == set()

    def test_extracts_permissions(self):
        s = _scan({"svc": {"permissions": ["Orders.View", "Orders.Create"]}})
        result = diff_manifest.scan_permissions(s)
        assert result == {"Orders.View", "Orders.Create"}

    def test_merges_across_services(self):
        s = _scan({
            "svc1": {"permissions": ["A.View"]},
            "svc2": {"permissions": ["B.Edit"]},
        })
        result = diff_manifest.scan_permissions(s)
        assert "A.View" in result and "B.Edit" in result

    def test_service_with_none_permissions_skipped(self):
        # Regression: explicit-null list field (`permissions: ~` in YAML) on a scan
        # service must be treated as missing/empty — contributes nothing, returns
        # empty set (no crash).
        # Bug: out.update(s.get("permissions", [])) passes None to set.update() when
        # the key is present with a null value, raising TypeError.
        s = _scan({"svc": {"permissions": None}})
        assert diff_manifest.scan_permissions(s) == set()


# ---------------------------------------------------------------------------
# scan_grpc
# ---------------------------------------------------------------------------

class TestScanGrpc:
    def test_empty_scan_returns_empty(self):
        assert diff_manifest.scan_grpc(_scan()) == set()

    def test_formats_as_service_dot_method(self):
        s = _scan({"svc": {"rpc_methods": [
            {"service": "OrderSvc", "method": "GetOrder", "direction": "server",
             "file": "grpc.cs"},
        ]}})
        result = diff_manifest.scan_grpc(s)
        assert "OrderSvc.GetOrder" in result

    def test_multiple_rpc_methods(self):
        s = _scan({"svc": {"rpc_methods": [
            {"service": "Svc", "method": "MethodA", "direction": "server", "file": "f.cs"},
            {"service": "Svc", "method": "MethodB", "direction": "client", "file": "f.cs"},
        ]}})
        result = diff_manifest.scan_grpc(s)
        assert "Svc.MethodA" in result
        assert "Svc.MethodB" in result

    def test_service_with_none_rpc_methods_skipped(self):
        # Regression: explicit-null list field (`rpc_methods: ~` in YAML) on a scan
        # service must be treated as missing/empty — contributes nothing, returns
        # empty set (no crash).
        # Bug: s.get("rpc_methods", []) returns None when the key is present with a
        # null value, so `for r in None` raises TypeError.
        s = _scan({"svc": {"rpc_methods": None}})
        assert diff_manifest.scan_grpc(s) == set()


# ---------------------------------------------------------------------------
# diff  (three-bucket diff)
# ---------------------------------------------------------------------------

class TestDiff:
    def _build_scan(self, endpoints=None, permissions=None, rpc_methods=None):
        return _scan({"svc": {
            "endpoints": endpoints or [],
            "permissions": permissions or [],
            "rpc_methods": rpc_methods or [],
        }})

    def _build_manifest(self, ep_features=None, perm_features=None, svc_grpc=None):
        features = []
        if ep_features:
            features.append({"endpoints": ep_features})
        if perm_features:
            features.append({"permissions": perm_features})
        services = []
        if svc_grpc:
            services.append({"grpc_methods_exposed": svc_grpc})
        return _manifest(features=features, services=services)

    def test_all_match(self):
        scan = self._build_scan(endpoints=[{"method": "GET", "path": "/items"}])
        manifest = self._build_manifest(ep_features=["GET /items"])
        result = diff_manifest.diff(manifest, scan)
        assert result["endpoints"]["matches"] == ["GET /items"]
        assert result["endpoints"]["in_code_not_in_manifest"] == []
        assert result["endpoints"]["in_manifest_not_in_code"] == []

    def test_undocumented_in_code(self):
        scan = self._build_scan(endpoints=[{"method": "GET", "path": "/secret"}])
        manifest = self._build_manifest()
        result = diff_manifest.diff(manifest, scan)
        assert "GET /secret" in result["endpoints"]["in_code_not_in_manifest"]
        assert result["endpoints"]["in_manifest_not_in_code"] == []

    def test_stale_in_manifest(self):
        scan = self._build_scan()
        manifest = self._build_manifest(ep_features=["GET /deleted"])
        result = diff_manifest.diff(manifest, scan)
        assert "GET /deleted" in result["endpoints"]["in_manifest_not_in_code"]
        assert result["endpoints"]["in_code_not_in_manifest"] == []

    def test_permissions_diff(self):
        scan = self._build_scan(permissions=["Orders.View", "Orders.Create"])
        manifest = self._build_manifest(perm_features=["Orders.View", "Orders.Delete"])
        result = diff_manifest.diff(manifest, scan)
        assert "Orders.Create" in result["permissions"]["in_code_not_in_manifest"]
        assert "Orders.Delete" in result["permissions"]["in_manifest_not_in_code"]
        assert "Orders.View" in result["permissions"]["matches"]

    def test_grpc_diff(self):
        scan = self._build_scan(rpc_methods=[
            {"service": "OrderSvc", "method": "GetOrder", "direction": "server", "file": "f.cs"},
        ])
        manifest = self._build_manifest(svc_grpc=["OrderSvc.CreateOrder"])
        result = diff_manifest.diff(manifest, scan)
        assert "OrderSvc.GetOrder" in result["grpc"]["in_code_not_in_manifest"]
        assert "OrderSvc.CreateOrder" in result["grpc"]["in_manifest_not_in_code"]

    def test_all_empty_returns_empty_buckets(self):
        result = diff_manifest.diff(_manifest(), _scan())
        for bucket in ("endpoints", "permissions", "grpc"):
            assert result[bucket]["in_code_not_in_manifest"] == []
            assert result[bucket]["in_manifest_not_in_code"] == []
            assert result[bucket]["matches"] == []

    def test_output_lists_are_sorted(self):
        scan = self._build_scan(permissions=["Z.Perm", "A.Perm"])
        manifest = self._build_manifest()
        result = diff_manifest.diff(manifest, scan)
        perm_list = result["permissions"]["in_code_not_in_manifest"]
        assert perm_list == sorted(perm_list)
