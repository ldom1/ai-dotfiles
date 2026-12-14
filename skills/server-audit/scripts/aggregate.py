#!/usr/bin/env python3
"""Merge the per-check JSON files of a server audit into one sorted report."""

import json
import sys
from pathlib import Path

SEV_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
SEV_NAMES = ["critical", "high", "medium", "low", "info"]


def norm_sev(value: str | None) -> str:
    """Return the lower-case severity, or `info` when it is missing or unknown."""
    value = (value or "info").lower()
    return value if value in SEV_ORDER else "info"


def _load_checks(checks_dir: Path) -> list[dict]:
    """Read every `*.json` check file; an unreadable file becomes a high-severity error check."""
    checks = []
    for p in sorted(checks_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            data["severity"] = norm_sev(data.get("severity"))
            checks.append(data)
        except (OSError, ValueError, AttributeError) as exc:
            checks.append(
                {
                    "check": p.stem,
                    "status": "error",
                    "severity": "high",
                    "findings": [f"Invalid JSON in {p.name}: {exc}"],
                    "evidence": [],
                    "suggested_fixes": ["Fix check output format and rerun."],
                    "meta": {},
                }
            )
    return checks


def _collect(checks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Return the flat list of issues and the de-duplicated fixes, worst severity first."""
    issues = []
    fixes = []
    for c in checks:
        sev = norm_sev(c.get("severity"))
        for f in c.get("findings", []):
            issues.append({"check": c.get("check"), "severity": sev, "message": f})
        for fx in c.get("suggested_fixes", []):
            fixes.append({"check": c.get("check"), "severity": sev, "fix": fx})

    fixes.sort(key=lambda x: SEV_ORDER[x["severity"]], reverse=True)
    unique_fixes = []
    seen = set()
    for f in fixes:
        key = (f["check"], f["fix"])
        if key not in seen:
            seen.add(key)
            unique_fixes.append(f)
    return issues, unique_fixes


def _print_summary(severity_counts: dict[str, int], issues: list[dict], fixes: list[dict]) -> None:
    """Print the severity line, the ten worst issues and the ten first fixes."""
    print("Infrastructure audit summary")
    print("Severity: " + " ".join(f"{k.upper()}={severity_counts[k]}" for k in SEV_NAMES))
    rank = 1
    for item in issues[:10]:
        print(f"{rank}. [{item['severity'].upper()}] {item['check']}: {item['message']}")
        rank += 1
    if not issues:
        print("1. [INFO] No issues detected.")
    print("Suggested fixes:")
    for fix in fixes[:10]:
        print(f"- [{fix['severity'].upper()}] {fix['check']}: {fix['fix']}")


def main() -> int:
    """Aggregate the checks in argv[1] into the JSON report at argv[2] and print a summary."""
    if len(sys.argv) != 3:
        print("usage: aggregate.py <checks_dir> <report_path>", file=sys.stderr)
        return 2

    checks_dir = Path(sys.argv[1])
    report_path = Path(sys.argv[2])
    checks = _load_checks(checks_dir)
    checks.sort(key=lambda c: SEV_ORDER[norm_sev(c.get("severity"))], reverse=True)

    severity_counts = dict.fromkeys(SEV_NAMES, 0)
    for c in checks:
        severity_counts[norm_sev(c.get("severity"))] += 1

    issues, unique_fixes = _collect(checks)

    report = {
        "summary": {
            "total_checks": len(checks),
            "severity_counts": severity_counts,
            "top_severity": next((k for k, v in severity_counts.items() if v > 0), "info"),
        },
        "checks": checks,
        "issues": issues,
        "suggested_fixes": unique_fixes,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    _print_summary(severity_counts, issues, unique_fixes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
