"""gen_api_inventory: the API contract inventory is generated from the served
OpenAPI document and must fail loudly when it drifts (enterprise remediation
B8: README claimed 116/134 while the served schema had 121/140).
"""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "gen_api_inventory.py"

_spec = importlib.util.spec_from_file_location("gen_api_inventory", SCRIPT)
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)


def _doc() -> dict:
    return {
        "paths": {
            "/health": {
                "get": {
                    "operationId": "health_check_health_get",
                    "summary": "Health check",
                    "tags": ["system"],
                }
            },
            "/tutor/ask": {
                "post": {
                    "operationId": "ask_tutor_ask_post",
                    "summary": "Ask the tutor",
                    "tags": ["tutor"],
                }
            },
        }
    }


def test_count_operations_counts_paths_and_method_entries():
    assert gen.count_operations(_doc()) == (2, 2)


def test_count_operations_ignores_non_method_keys():
    doc = _doc()
    doc["paths"]["/health"]["parameters"] = []
    assert gen.count_operations(doc) == (2, 2)


def test_build_inventory_lists_every_operation_sorted():
    text = gen.build_inventory(_doc())
    assert "121 paths" not in text  # counts come from the doc passed in
    assert "2 paths / 2 operations" in text
    assert "`GET` | `/health`" in text
    assert "`POST` | `/tutor/ask`" in text
    assert "health_check_health_get" in text
    # Deterministic: same input, same bytes.
    assert gen.build_inventory(_doc()) == text


def test_check_mode_detects_drift(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "_served_doc", _doc)
    target = tmp_path / "inventory.md"
    target.write_text(gen.build_inventory(_doc()), encoding="utf-8")
    assert gen.main(["--check", str(target)]) == 0

    target.write_text("# tampered\n", encoding="utf-8")
    assert gen.main(["--check", str(target)]) == 1


def test_check_mode_missing_file_is_drift(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "_served_doc", _doc)
    assert gen.main(["--check", str(tmp_path / "absent.md")]) == 1


def test_generated_inventory_matches_served_app():
    """The committed inventory must equal a fresh generation from the app."""
    from bangla_gpt_api.config import Settings
    from bangla_gpt_api.main import create_app

    doc = create_app(Settings(env="test", jwt_secret="x" * 48, database_url="sqlite://")).openapi()
    committed = gen.DEFAULT_OUTPUT.read_text(encoding="utf-8")
    assert committed == gen.build_inventory(doc)
    paths, operations = gen.count_operations(doc)
    assert paths > 0 and operations >= paths


@pytest.mark.parametrize("argv", [["--bogus"]])
def test_unknown_flag_is_usage_error(argv):
    assert gen.main(argv) == 2


def test_build_inventory_sorts_paths_and_methods():
    doc = {
        "paths": {
            "/zeta": {
                "post": {"operationId": "z_post", "summary": "Z post", "tags": []},
                "get": {"operationId": "z_get", "summary": "Z get", "tags": []},
            },
            "/alpha": {
                "delete": {"operationId": "a_del", "summary": "A", "tags": []},
            },
        }
    }
    text = gen.build_inventory(doc)
    assert text.index("/alpha") < text.index("/zeta")
    assert text.index("z_get") < text.index("z_post")  # fixed method order


def test_head_operations_are_rendered_not_dropped():
    doc = {
        "paths": {"/ping": {"head": {"operationId": "ping_head", "summary": "Ping", "tags": []}}}
    }
    assert "`HEAD` | `/ping`" in gen.build_inventory(doc)
    assert gen.count_operations(doc) == (1, 1)


def test_unknown_path_item_key_raises():
    doc = {"paths": {"/x": {"frobnicate": {"operationId": "x", "tags": []}}}}
    with pytest.raises(ValueError):
        gen.build_inventory(doc)


def test_write_mode_writes_exact_rendered_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "_served_doc", _doc)
    target = tmp_path / "inv.md"
    assert gen.main([str(target)]) == 0
    raw = target.read_bytes()
    assert raw.decode("utf-8") == gen.build_inventory(_doc())
    assert b"\r" not in raw  # LF determinism mechanism exercised end to end


def test_build_failure_is_exit_2_not_drift(tmp_path, monkeypatch):
    def _boom():
        raise RuntimeError("app failed to build")

    monkeypatch.setattr(gen, "_served_doc", _boom)
    assert gen.main(["--check", str(tmp_path / "inv.md")]) == 2
