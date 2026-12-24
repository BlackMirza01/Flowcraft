from __future__ import annotations

import re
from typing import Any

from jinja2 import Environment
from jinja2.exceptions import SecurityError, TemplateError
from jinja2.sandbox import SandboxedEnvironment

# People love poking at __class__ — shut that down hard.
_DUNDER_RE = re.compile(r"__\w+__")


class ExpressionError(ValueError):
    pass


def _make_env() -> Environment:
    env = SandboxedEnvironment(
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    # No imports, no crazy attrs.
    env.globals.clear()
    return env


_ENV = _make_env()


def assert_safe_expression(expr: str) -> None:
    if _DUNDER_RE.search(expr):
        raise ExpressionError("Expressions cannot reference dunder attributes")


def render_expression(template: str, context: dict[str, Any]) -> Any:
    """Render a Jinja2 expression in the sandbox. Returns the rendered string,
    or tries to keep non-string-ish results when the template is a bare {{ expr }}.
    """
    assert_safe_expression(template)
    try:
        tmpl = _ENV.from_string(template)
        return tmpl.render(**context)
    except SecurityError as exc:
        raise ExpressionError(f"Blocked by sandbox: {exc}") from exc
    except TemplateError as exc:
        raise ExpressionError(str(exc)) from exc


def render_value(value: Any, context: dict[str, Any]) -> Any:
    """Walk dict/list/str and render any string that looks like a template."""
    if isinstance(value, str):
        if "{{" in value or "{%" in value:
            return render_expression(value, context)
        return value
    if isinstance(value, dict):
        return {k: render_value(v, context) for k, v in value.items()}
    if isinstance(value, list):
        return [render_value(v, context) for v in value]
    return value


def eval_condition(expr: str, context: dict[str, Any]) -> bool:
    """Evaluate a condition expression to a truthy/falsey value.
    We only allow Jinja output, then coerce — never Python eval.
    """
    assert_safe_expression(expr)
    # Force expression mode so `items|length > 0` works without {{ }}.
    wrapped = expr.strip()
    if not wrapped.startswith("{{"):
        wrapped = "{{ " + wrapped + " }}"
    out = str(render_expression(wrapped, context)).strip().lower()
    if out in {"", "false", "0", "none", "null", "undefined"}:
        return False
    return True