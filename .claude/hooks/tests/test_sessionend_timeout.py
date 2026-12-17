"""The SessionEnd timeouts of the template stay inside the budget Claude Code grants.

Claude Code docs (hooks, SessionEnd): default budget 1.5 s; a per-hook `timeout` raises it,
up to 60 s. A larger value promises time the hook never gets.
"""

import json
from pathlib import Path

TPL = Path(__file__).resolve().parents[2] / "settings.json.tpl"


def test_every_sessionend_hook_timeout_is_at_most_60_s():
    """brain-session-end.sh had `timeout: 120`, capped at 60 s by Claude Code."""
    groups = json.loads(TPL.read_text(encoding="utf-8"))["hooks"]["SessionEnd"]
    timeouts = [h.get("timeout") for g in groups for h in g["hooks"]]
    assert all(t is not None and t <= 60 for t in timeouts), timeouts
