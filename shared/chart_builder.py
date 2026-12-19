"""Minimal standalone HTML chart builder using shared/chart_template.html.

Usage:
    from shared.chart_builder import render_chart_html

    render_chart_html(
        spec={
            "title": "차트 제목",
            "subtitle": "부제목",
            "kpis": [{"label": "지표", "value": "123", "color": "peach"}],
            "charts": [
                {
                    "type": "line",  # "line" | "bar" | "scatter"
                    "title": "카드 제목",
                    "x": ["00:00", "00:01"],
                    "series": [{"name": "온도", "y": [860.1, 860.4], "color": "peach"}],
                }
            ],
        },
        out_path="03-example/report/01_chart.html",
    )
"""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

TEMPLATE_PATH = Path(__file__).resolve().parent / "chart_template.html"


def render_chart_html(spec: dict[str, Any], out_path: str | Path) -> Path:
    """Inject a chart spec dict into the shared Catppuccin Frappé HTML template."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    title = html.escape(str(spec.get("title", "Quality SPC Lab")))
    # Prevent accidental </script> termination inside inline JSON
    payload = json.dumps(spec, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    rendered = template.replace("__TITLE__", title, 1).replace("/*__SPEC__*/{}", payload, 1)
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(rendered, encoding="utf-8")
    return dest
