"""Guard: every JSON schema the app sends to the model must be valid for OpenAI strict mode.

The stub model ignores the schema, so CI used to pass while the real model hung and retried
(Investor Readiness scorecard, 2026-12-15). Three layers, so a new schema cannot slip through:
1. the validator itself is tested on good and bad schemas;
2. every module constant and builder function in `app` is collected and checked, and a source
   scan fails if a schema-looking name exists that the collector did not reach;
3. `StubLLMClient.complete_json` runs the same check, so any AI test that sends a schema
   (including inline ones) fails loudly.
"""

import ast
import importlib
import pkgutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

import app as app_pkg
from app.platform.llm import (
    StubLLMClient,
    assert_strict_schema,
    nullable,
    strict_object,
    strict_schema_problems,
)

APP_DIR = Path(app_pkg.__file__).parent


# ---- The validator ---------------------------------------------------------------------------


def test_valid_schema_has_no_problems() -> None:
    schema = strict_object(
        {
            "a": {"type": "string"},
            "b": {"type": "integer"},
            "rows": {"type": "array", "items": strict_object({"x": {"type": "number"}})},
        },
        optional=("b",),
    )
    assert strict_schema_problems(schema) == []
    assert schema["properties"]["b"]["type"] == ["integer", "null"]
    assert schema["required"] == ["a", "b", "rows"]


def test_flags_open_objects_and_missing_required() -> None:
    schema = {
        "type": "object",
        "properties": {
            "answers": {
                "type": "array",
                "items": {"type": "object", "properties": {"i": {"type": "integer"}}},
            }
        },
    }
    problems = strict_schema_problems(schema)
    assert "$: additionalProperties must be false" in problems
    assert "$: required is missing ['answers']" in problems
    assert "$.answers[]: additionalProperties must be false" in problems
    assert "$.answers[]: required is missing ['i']" in problems


def test_flags_open_map_unknown_required_oneof_and_bad_root() -> None:
    assert any("no properties" in p for p in strict_schema_problems({"type": "object"}))
    assert strict_schema_problems({"type": "string"}) == ["$: root must be an object schema"]
    schema = strict_object({"v": {"oneOf": [{"type": "string"}]}})
    assert any("oneOf" in p for p in strict_schema_problems(schema))
    broken = strict_object({"a": {"type": "string"}})
    broken["required"] = ["a", "ghost"]
    assert any("unknown properties ['ghost']" in p for p in strict_schema_problems(broken))
    no_items = strict_object({"a": {"type": "array"}})
    assert any("array has no items" in p for p in strict_schema_problems(no_items))


def test_assert_names_the_schema_and_path() -> None:
    with pytest.raises(ValueError, match=r"MY_SCHEMA .*\$\.rows\[\]: additionalProperties"):
        assert_strict_schema(
            strict_object(
                {"rows": {"type": "array", "items": {"type": "object", "properties": {}}}}
            ),
            "MY_SCHEMA",
        )


def test_nullable_wraps_type_and_enum() -> None:
    assert nullable({"type": "string"})["type"] == ["string", "null"]
    assert nullable({"type": ["string", "null"]})["type"] == ["string", "null"]
    out = nullable({"type": "string", "enum": ["a"]})
    assert out["enum"] == ["a", None]


def test_stub_client_rejects_a_bad_schema() -> None:
    with pytest.raises(ValueError, match="strict json_schema"):
        StubLLMClient().complete_json(
            [], schema={"type": "object", "properties": {"a": {"type": "string"}}}, max_tokens=10
        )


# ---- Collecting every schema the app sends ---------------------------------------------------


def _modules() -> Iterator[Any]:
    for info in pkgutil.walk_packages(app_pkg.__path__, "app."):
        yield importlib.import_module(info.name)


def _is_schema_name(name: str) -> bool:
    return name.lstrip("_").upper().endswith("SCHEMA") or name.endswith("_schema")


def _representative_calls() -> dict[str, list[tuple[tuple[Any, ...], dict[str, Any]]]]:
    """Builders that need arguments, called with realistic inputs (every enum member, every
    canvas block). Keyed `module.function`."""
    from app.db.models.enums import CanvasType, RecordKind
    from app.services.business.canvas_defs import CANVAS_BLOCKS

    calls: dict[str, list[tuple[tuple[Any, ...], dict[str, Any]]]] = {
        "app.services.business.canvas_defs.canvas_json_schema": [((t,), {}) for t in CanvasType],
        "app.services.business.record_defs.record_json_schema": [((k,), {}) for k in RecordKind],
        "app.services.business.ai_assist.section_schema": [
            ((b,), {}) for blocks in CANVAS_BLOCKS.values() for b in blocks
        ],
        "app.services.mission.ai_reason.mission_reason_schema": [((n,), {}) for n in (0, 1, 5)],
        "app.services.health_score.ai_recommendations.health_recommendation_schema": [
            ((["a", "b"],), {}),
            (([],), {}),
        ],
        "app.worker.handlers.validation._synth_schema": [((["r1", "r2"],), {}), (([],), {})],
        "app.worker.handlers.validation._cluster_schema": [((["r1", "r2"],), {}), (([],), {})],
    }
    return calls


def collect_schemas() -> dict[str, dict]:
    """name -> schema, for every module-level schema constant and every `*_schema` builder."""
    explicit = _representative_calls()
    found: dict[str, dict] = {}
    for mod in _modules():
        for name, value in vars(mod).items():
            if getattr(value, "__module__", mod.__name__) != mod.__name__ and callable(value):
                continue  # an import, not defined here
            qual = f"{mod.__name__}.{name}"
            if isinstance(value, dict) and _is_schema_name(name) and value.get("type"):
                found[qual] = value
            elif (
                callable(value)
                and name.endswith("_schema")
                and name not in _VALIDATORS | _EMBEDDED_HELPERS
            ):
                fn: Callable[..., dict] = value
                if qual in explicit:
                    for i, (args, kwargs) in enumerate(explicit[qual]):
                        found[f"{qual}#{i}"] = fn(*args, **kwargs)
                else:
                    found[qual] = fn()
    return found


# `strict_schema_problems`/`assert_strict_schema` are validators, not schema builders.
_VALIDATORS = {"strict_schema_problems", "assert_strict_schema"}
# Sub-schema helpers only ever embedded in a collected builder (`record_json_schema`).
_EMBEDDED_HELPERS = {"_record_item_schema"}


def test_every_schema_the_app_sends_is_strict_valid() -> None:
    schemas = collect_schemas()
    assert len(schemas) > 30, "collector found suspiciously few schemas"
    bad = {name: strict_schema_problems(s) for name, s in schemas.items()}
    bad = {name: problems for name, problems in bad.items() if problems}
    assert not bad, "schemas OpenAI strict mode would reject:\n" + "\n".join(
        f"  {name}: {'; '.join(problems)}" for name, problems in sorted(bad.items())
    )


def test_every_complete_json_call_site_uses_a_collected_schema() -> None:
    """A source scan: each `schema=<expr>` passed to a JSON completion must be a name or a
    builder call the collector knows, or an inline literal (which the stub then checks)."""
    known = {q.split(".")[-1].split("#")[0] for q in collect_schemas()}
    unknown: list[str] = []
    for path in sorted(APP_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for kw in node.keywords:
                if kw.arg != "schema":
                    continue
                value = kw.value
                label = None
                if isinstance(value, ast.Name):
                    label = value.id
                elif isinstance(value, ast.Call):
                    func = value.func
                    label = (
                        func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                    )
                if label in ("schema", "strict_object"):
                    continue  # a pass-through parameter / inline builder: stub checks it
                if label not in known:
                    unknown.append(f"{path.relative_to(APP_DIR)}:{node.lineno} schema={label}")
    assert not unknown, "schemas not covered by the collector:\n" + "\n".join(unknown)


def test_openai_client_rejects_a_bad_schema_before_any_network_call(monkeypatch) -> None:
    from app.core.config import settings
    from app.platform.llm import OpenAILLMClient

    monkeypatch.setattr(settings, "LLM_API_KEY", "sk-test")
    with pytest.raises(ValueError, match="strict json_schema"):
        OpenAILLMClient().complete_json(
            [], schema={"type": "object", "properties": {"a": {"type": "string"}}}, max_tokens=10
        )
