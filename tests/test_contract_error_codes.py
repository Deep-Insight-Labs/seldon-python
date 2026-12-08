"""Named SDK error codes with no earlier test (review gap closure E9)."""

import warnings

import pytest
from pydantic import BaseModel

import seldon_sdk as seldon
from seldon_sdk.contract import build
from seldon_sdk.errors import SeldonContractError, SeldonInputError, SeldonOutputValidationError
from seldon_sdk.testing import stub


class Out(BaseModel):
    label: str


def ok(value: str) -> Out: ...


def positional(value: str, /) -> Out: ...


def starred(*values: str) -> Out: ...


def deep(value: dict) -> Out: ...


@pytest.mark.parametrize(
    "kwargs,code",
    [
        ({"model": None, "prompt": "{value}"}, "missing_model"),
        ({"model": "", "prompt": "{value}"}, "missing_model"),
        ({"model": "m", "prompt": "{value}", "temperature": 2.5}, "invalid_temperature"),
        ({"model": "m", "prompt": "{value}", "temperature": True}, "invalid_temperature"),
        ({"model": "m", "prompt": "{value}", "max_tokens": 0}, "invalid_max_tokens"),
        ({"model": "m", "prompt": "{value}", "max_tokens": 1.5}, "invalid_max_tokens"),
        ({"model": "m", "messages": []}, "message_limit"),
        ({"model": "m", "messages": [("user", "{value}")] * 33}, "message_limit"),
        ({"model": "m", "messages": [("tool", "{value}")]}, "unsupported_message_role"),
        ({"model": "m", "messages": [("user",)]}, "unsupported_message_role"),
        # Each message fits its own 256 KiB limit; the whole contract does not.
        (
            {"model": "m", "system": "s" * 200000, "prompt": "{value}" + "x" * 100000},
            "request_too_large",
        ),
    ],
)
def test_contract_option_errors(kwargs, code):
    with pytest.raises(SeldonContractError) as caught:
        build(ok, **kwargs)
    assert caught.value.code == code


@pytest.mark.parametrize("fn", [positional, starred])
def test_unsupported_signature(fn):
    with pytest.raises(SeldonContractError) as caught:
        build(fn, model="m", prompt="{value}" if fn is positional else "{values}")
    assert caught.value.code == "unsupported_signature"


def test_schema_complexity_limit_names_the_pointer():
    from seldon_sdk.contract import bounded_schema

    nested: dict = {"type": "object"}
    for _ in range(30):
        nested = {"type": "object", "properties": {"x": nested}}
    with pytest.raises(SeldonContractError) as caught:
        bounded_schema(nested)
    assert caught.value.code == "schema_complexity_limit"
    assert caught.value.param and caught.value.param.startswith("/properties/x")


def test_timeout_below_function_deadline_warns_once(monkeypatch):
    from seldon_sdk import runtime

    monkeypatch.setattr(runtime, "_warned", set())
    fn = seldon.function(model="m", prompt="{value}", api_key="k", timeout=30)(ok)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        runtime.options_for(fn)
        runtime.options_for(fn)
    codes = [str(w.message) for w in caught if w.category is RuntimeWarning]
    assert codes == ["timeout_below_function_deadline"]


def test_export_requires_an_example():
    fn = seldon.function(model="m", prompt="{value}")(ok)
    with pytest.raises(SeldonInputError) as caught:
        fn.export()
    assert caught.value.code == "example_required"


def test_stub_side_effect_callable_exception_and_output_validation():
    fn = seldon.function(model="m", prompt="{value}", api_key="k")(ok)
    with stub(fn, side_effect=lambda value: {"label": value.upper()}) as calls:
        assert fn("hi").label == "HI"
    assert calls == [{"value": "hi"}]
    with stub(fn, side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError, match="boom"):
            fn("hi")
    with stub(fn, side_effect=lambda value: {"wrong": 1}):
        with pytest.raises(SeldonOutputValidationError) as caught:
            fn("hi")
    assert caught.value.code == "invalid_stub_output"
