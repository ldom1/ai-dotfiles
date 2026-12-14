"""The template enables third-party plugins from their own marketplaces (vanilla harness)."""

import json
from pathlib import Path

TPL = Path(__file__).resolve().parents[2] / "settings.json.tpl"


def test_template_enables_diagram_design_plugin():
    """Template enables diagram design plugin."""
    settings = json.loads(TPL.read_text())
    market = settings["extraKnownMarketplaces"]["diagram-design"]
    assert market["source"] == {"source": "github", "repo": "cathrynlavery/diagram-design"}
    assert settings["enabledPlugins"]["diagram-design@diagram-design"] is True
