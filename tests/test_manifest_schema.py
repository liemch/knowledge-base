"""
test_manifest_schema.py — guard the manifest JSON Schema contract.

Locks the declarative feature fields added for cross-service impact + API
versioning (`api_version`, `cross_service_dependencies`): the seed manifest must
keep validating, valid values must pass, and malformed values must be rejected
so the `feature` def's `additionalProperties: false` + patterns stay honest.
"""
from __future__ import annotations

import json

import jsonschema
import pytest
import yaml

from conftest import REPO_ROOT

SCHEMA_PATH = REPO_ROOT / "_meta" / "manifest.schema.json"
MANIFEST_PATH = REPO_ROOT / "_meta" / "manifest.yml"


def _schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _seed_manifest() -> dict:
    return yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))


def test_seed_manifest_validates_against_schema():
    """The shipped seed manifest is a valid document (regression guard)."""
    jsonschema.validate(instance=_seed_manifest(), schema=_schema())


def test_feature_def_declares_new_fields():
    """The two declarative edges live on the feature def, not a stray place."""
    props = _schema()["$defs"]["feature"]["properties"]
    assert "api_version" in props
    assert "cross_service_dependencies" in props


@pytest.mark.parametrize("api_version", ["v1", "v2", "v10"])
def test_valid_api_version_accepted(api_version):
    m = _seed_manifest()
    m["features"][0]["api_version"] = api_version
    jsonschema.validate(instance=m, schema=_schema())


@pytest.mark.parametrize("bad_api_version", ["1", "1.0", "version1", "V1", "v"])
def test_malformed_api_version_rejected(bad_api_version):
    m = _seed_manifest()
    m["features"][0]["api_version"] = bad_api_version
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=m, schema=_schema())


def test_cross_service_dependencies_accepts_service_ids():
    m = _seed_manifest()
    m["features"][0]["cross_service_dependencies"] = ["notification", "audit-log"]
    jsonschema.validate(instance=m, schema=_schema())


def test_cross_service_dependencies_rejects_bad_ids():
    m = _seed_manifest()
    m["features"][0]["cross_service_dependencies"] = ["Notification"]  # uppercase
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=m, schema=_schema())


def test_unknown_feature_field_still_rejected():
    """additionalProperties:false must stay closed after the addition."""
    m = _seed_manifest()
    m["features"][0]["not_a_real_field"] = True
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=m, schema=_schema())
