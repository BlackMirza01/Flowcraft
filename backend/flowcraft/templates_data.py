from __future__ import annotations

"""Three demo workflow graphs. Positions are rough — the canvas will place them."""

ORDERS_TO_SLACK = {
    "name": "Orders → Slack",
    "description": "Webhook picks up a new order, transforms the payload, pings Slack.",
    "nodes": [
        {
            "id": "wh1",
            "type": "webhook",
            "position": {"x": 80, "y": 180},
            "data": {"type": "webhook", "label": "Order webhook", "config": {}},
        },
        {
            "id": "tr1",
            "type": "transform",
            "position": {"x": 320, "y": 180},
            "data": {
                "type": "transform",
                "label": "Pick order fields",
                "config": {"expression": "trigger"},
            },
        },
        {
            "id": "sl1",
            "type": "slack",
            "position": {"x": 560, "y": 180},
            "data": {
                "type": "slack",
                "label": "Notify #orders",
                "config": {
                    "channel": "#orders",
                    "text": "New order {{ trigger.order_id }} total={{ trigger.total }}",
                },
            },
        },
    ],
    "edges": [
        {"id": "e1", "source": "wh1", "target": "tr1"},
        {"id": "e2", "source": "tr1", "target": "sl1"},
    ],
}

FORM_LLM_BRANCH = {
    "name": "Form → LLM branch",
    "description": "Manual/form submit classified by the mock LLM, then branched.",
    "nodes": [
        {
            "id": "man1",
            "type": "manual",
            "position": {"x": 60, "y": 200},
            "data": {"type": "manual", "label": "Form submit", "config": {}},
        },
        {
            "id": "llm1",
            "type": "llm",
            "position": {"x": 280, "y": 200},
            "data": {
                "type": "llm",
                "label": "Classify message",
                "config": {"text": "{{ trigger.message }}"},
            },
        },
        {
            "id": "if1",
            "type": "if",
            "position": {"x": 500, "y": 200},
            "data": {
                "type": "if",
                "label": "Urgent?",
                "config": {"condition": "nodes.llm1.label == 'urgent'"},
            },
        },
        {
            "id": "em_urgent",
            "type": "email",
            "position": {"x": 740, "y": 80},
            "data": {
                "type": "email",
                "label": "Page on-call",
                "config": {
                    "to": "oncall@flowcraft.local",
                    "subject": "URGENT ticket",
                    "body": "{{ trigger.message }}",
                },
            },
        },
        {
            "id": "sl_normal",
            "type": "slack",
            "position": {"x": 740, "y": 320},
            "data": {
                "type": "slack",
                "label": "Queue in Slack",
                "config": {
                    "channel": "#inbox",
                    "text": "[{{ nodes.llm1.label }}] {{ trigger.message }}",
                },
            },
        },
    ],
    "edges": [
        {"id": "e1", "source": "man1", "target": "llm1"},
        {"id": "e2", "source": "llm1", "target": "if1"},
        {"id": "e3", "source": "if1", "target": "em_urgent", "sourceHandle": "true"},
        {"id": "e4", "source": "if1", "target": "sl_normal", "sourceHandle": "false"},
    ],
}

API_COMPARE = {
    "name": "API compare",
    "description": "Hit two public endpoints on a schedule and compare status codes.",
    "nodes": [
        {
            "id": "sch1",
            "type": "schedule",
            "position": {"x": 40, "y": 200},
            "data": {"type": "schedule", "label": "Every hour", "config": {"cron": "0 * * * *"}},
        },
        {
            "id": "http_a",
            "type": "http",
            "position": {"x": 280, "y": 100},
            "data": {
                "type": "http",
                "label": "Fetch A",
                "config": {
                    "url": "https://httpbin.org/status/200",
                    "method": "GET",
                    "fail_on_error": False,
                },
            },
        },
        {
            "id": "http_b",
            "type": "http",
            "position": {"x": 280, "y": 300},
            "data": {
                "type": "http",
                "label": "Fetch B",
                "config": {
                    "url": "https://httpbin.org/status/200",
                    "method": "GET",
                    "fail_on_error": False,
                },
            },
        },
        {
            "id": "tr_cmp",
            "type": "transform",
            "position": {"x": 540, "y": 200},
            "data": {
                "type": "transform",
                "label": "Compare codes",
                "config": {"expression": "{a: nodes.http_a.status_code, b: nodes.http_b.status_code}"},
            },
        },
        {
            "id": "if_diff",
            "type": "if",
            "position": {"x": 780, "y": 200},
            "data": {
                "type": "if",
                "label": "Codes differ?",
                "config": {"condition": "nodes.http_a.status_code != nodes.http_b.status_code"},
            },
        },
        {
            "id": "sl_alert",
            "type": "slack",
            "position": {"x": 1020, "y": 120},
            "data": {
                "type": "slack",
                "label": "Alert drift",
                "config": {
                    "channel": "#ops",
                    "text": "API drift A={{ nodes.http_a.status_code }} B={{ nodes.http_b.status_code }}",
                },
            },
        },
        {
            "id": "delay_ok",
            "type": "delay",
            "position": {"x": 1020, "y": 300},
            "data": {
                "type": "delay",
                "label": "Settle",
                "config": {"seconds": 0},
            },
        },
    ],
    "edges": [
        {"id": "e1", "source": "sch1", "target": "http_a"},
        {"id": "e2", "source": "sch1", "target": "http_b"},
        {"id": "e3", "source": "http_a", "target": "tr_cmp"},
        {"id": "e4", "source": "http_b", "target": "tr_cmp"},
        {"id": "e5", "source": "tr_cmp", "target": "if_diff"},
        {"id": "e6", "source": "if_diff", "target": "sl_alert", "sourceHandle": "true"},
        {"id": "e7", "source": "if_diff", "target": "delay_ok", "sourceHandle": "false"},
    ],
}

ALL_TEMPLATES = [ORDERS_TO_SLACK, FORM_LLM_BRANCH, API_COMPARE]