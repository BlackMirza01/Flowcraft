from __future__ import annotations

import re
from typing import Any

from jinja2 import Environment
from jinja2.exceptions import SecurityError, TemplateError
from jinja2.sandbox import SandboxedEnvironment

# Reject dunder attribute access up front; the sandbox is the second line of defence.
_DUNDER_RE = re.compile(r"__\w+__")

# Caps that keep a hostile template from exhausting memory or CPU.
MAX_SEQUENCE_LEN = 100_000
MAX_POWER_BITS = 10_000
MAX_OUTPUT_CHARS = 1_000_000


class ExpressionError(ValueError):
    pass


class _LimitedEnvironment(SandboxedEnvironment):
    """Sandbox that also refuses oversized `*` and `**` results."""

    intercepted_binops = frozenset({"*", "**"})

    def call_binop(self, context, operator, left, right):
        if operator == "*":
            for seq, count in ((left, right), (right, left)):
                if (
                    isinstance(seq, (str, bytes, list, tuple))
                    and isinstance(count, int)
                    and len(seq) * max(count, 0) > MAX_SEQUENCE_LEN
                ):
                    raise SecurityError("repeated sequence is too large")
        elif operator == "**":
            if (
                isinstance(left, int)
                and isinstance(right, int)
                and right > 0
                and abs(left).bit_length() * right > MAX_POWER_BITS
            ):
                raise SecurityError("exponent result is too large")
        return super().call_binop(context, operator, left, right)


def _make_env() -> Environment:
    env = _LimitedEnvironment(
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
        out = tmpl.render(**context)
        if len(out) > MAX_OUTPUT_CHARS:
            raise ExpressionError("Expression output is too large")
        return out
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