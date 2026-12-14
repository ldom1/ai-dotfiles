#!/usr/bin/env python3
"""git-promotion: move code between a repo's stage branches with a version tag.

Stages come from .git-promotion.json at the repo root (see SKILL.md):

- two or more stages (develop -> preprod -> main, or develop -> main): each stage
  is fast-forwarded from the previous one; intermediate stages get alpha tags,
  the last stage gets the release tag and a GitHub Release.
- one stage (main only, no preprod): PRs are the source -- `--pr N` squash-merges
  the PR, then tags the merge commit and creates the GitHub Release.

Defaults to a dry run (no push, no merge, no gate) -- pass --execute to act.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import git_ops  # pylint: disable=wrong-import-position  # sys.path is set on the line above
import reconciliation  # pylint: disable=wrong-import-position  # sys.path set above
import versioning  # pylint: disable=wrong-import-position  # sys.path set above
from versioning import ZERO, Version  # pylint: disable=wrong-import-position  # sys.path set above

CONFIG_FILE = ".git-promotion.json"
EXAMPLE_CONFIG = """{
  "stages": ["main"],
  "tag_prefix": "v",
  "gate": [["uv", "run", "pytest", "-q"]],
  "changelog": "CHANGELOG.md"
}"""


class ConfigError(ValueError):
    """The .git-promotion.json file is missing or invalid."""


@dataclass(frozen=True)
class _Run:
    """Where to act (repo directory) and whether to act (execute) or only report."""

    repo_dir: str
    execute: bool


def load_config(repo_dir: str) -> dict:
    """Read and validate .git-promotion.json from the repo root."""
    path = Path(repo_dir) / CONFIG_FILE
    if not path.exists():
        raise ConfigError(f"no {CONFIG_FILE} at the repo root. Example:\n{EXAMPLE_CONFIG}")
    config = json.loads(path.read_text())
    stages = config.get("stages")
    if not stages or not all(isinstance(s, str) for s in stages):
        raise ConfigError(f"{CONFIG_FILE}: 'stages' must be a non-empty list of branch names")
    return {
        "stages": stages,
        "tag_prefix": config.get("tag_prefix", ""),
        "gate": config.get("gate", []),
        "changelog": config.get("changelog"),
    }


def _request_problem(target: str, stages: list[str], pr: int | None) -> str | None:
    """Return why the target/--pr combination is refused, or None when it is valid."""
    if target not in stages:
        return f"unknown target {target!r}, must be one of {stages}"
    if len(stages) == 1:
        if pr is None:
            return f"REFUSED: {target} is the only stage -- releases come from a PR: --pr N"
        return None
    if pr is not None:
        return f"REFUSED: --pr is for single-stage repos; PRs here merge into {stages[0]}"
    if stages.index(target) == 0:
        return f"REFUSED: {target} is the first stage; nothing promotes into it"
    return None


def promote(target: str, repo_dir: str, execute: bool, pr: int | None = None) -> int:
    """Promote target (or release PR number pr) and return the process exit code."""
    try:
        config = load_config(repo_dir)
    except ConfigError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    stages = config["stages"]
    problem = _request_problem(target, stages, pr)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    run = _Run(repo_dir, execute)
    if pr is not None:  # _request_problem allows --pr only on single-stage repos
        return _release_pr(target, pr, config, run)
    return _promote_stage(target, stages[stages.index(target) - 1], config, run)


# ── Multi-stage: fast-forward the target to the previous stage ──────────────────


def _promote_stage(target: str, source: str, config: dict, run: _Run) -> int:
    """Fast-forward target to source, then tag it (and release it on the last stage)."""
    stages = config["stages"]
    repo_dir = run.repo_dir
    is_release = target == stages[-1]

    git_ops.fetch_origin(repo_dir)
    source_sha = git_ops.rev_parse(f"origin/{source}", repo_dir)

    if not git_ops.is_ancestor(f"origin/{target}", source_sha, repo_dir):
        return _handle_diverged_target(target, source, source_sha, stages, repo_dir)

    if git_ops.rev_parse(f"origin/{target}", repo_dir) == source_sha:
        print(f"nothing to promote: origin/{target} already == origin/{source} ({source_sha})")
        return 0

    plan = _plan_stage(source, source_sha, config, run, is_release)
    if plan is None:
        return 1
    version, summary, notes = plan

    if not run.execute:
        print(
            f"DRY RUN -- would promote origin/{source} ({source_sha}) to {target}. "
            f"Version: {_describe(version, config)}"
        )
        return 0

    if version is None:
        git_ops.push_branch_only(source_sha, target, repo_dir)
        print(f"Promoted {source} -> {target}: {source_sha} (no versionable change, no new tag)")
        return 0
    tag_name = config["tag_prefix"] + str(version)
    git_ops.create_tag(tag_name, source_sha, _tag_message(summary), repo_dir)
    git_ops.push_atomic(tag_name, source_sha, target, repo_dir)
    print(f"Promoted {source} -> {target}: {source_sha} tagged {tag_name}")
    return _create_github_release(tag_name, notes, repo_dir) if is_release else 0


def _plan_stage(
    source: str, source_sha: str, config: dict, run: _Run, is_release: bool
) -> tuple[Version | None, versioning.CommitTypeSummary, str | None] | None:
    """Run the gate and compute version and notes; None when the promotion is refused."""
    if not _check_and_run_gate(config["gate"], source, source_sha, run):
        return None
    version, summary, subjects = _compute_version(source_sha, config, run.repo_dir, is_release)
    notes = None
    if version is not None and is_release:
        notes = _release_notes(source_sha, version, subjects, config, run)
        if notes is None:
            return None
    return version, summary, notes


def _handle_diverged_target(
    target: str, source: str, source_sha: str, stages: list[str], repo_dir: str
) -> int:
    """Report a target that is not an ancestor of source: authorized hotfix (3) or refused (1)."""
    is_release = target == stages[-1]
    diverged = git_ops.commits_ahead(f"origin/{target}", source_sha, repo_dir)
    if is_release and diverged:
        candidates = git_ops.commits_ahead(f"origin/{stages[0]}", f"origin/{target}", repo_dir)
        if reconciliation.is_authorized_divergence(diverged, candidates, repo_dir):
            print(
                f"AUTHORIZED emergency-hotfix divergence on {target}: every diverged commit "
                f"carries Emergency-Reconciliation: and has a patch-id twin on {stages[0]}. "
                "A scoped reset is required, not a fast-forward -- see SKILL.md "
                "'Emergency hotfix'. Do it by hand, then re-run this command."
            )
            return 3
    print(f"REFUSED: origin/{target} is not an ancestor of {source_sha} (origin/{source}'s tip).")
    print(f"Diverged commit(s) on {target}:")
    for sha in diverged:
        print(f"  {sha}")
    print("A human must reconcile this -- it is never auto-resolved.")
    return 1


def _compute_version(
    source_sha: str, config: dict, repo_dir: str, is_release: bool
) -> tuple[Version | None, versioning.CommitTypeSummary, list[str]]:
    """Return the next version (or None), the commit summary and the commit subjects."""
    prefix = config["tag_prefix"]
    source_tags = git_ops.tags_merged(source_sha, repo_dir)
    current_final = versioning.highest_final_tag(source_tags, prefix)
    base_sha = (
        git_ops.rev_parse(f"{prefix}{current_final}^{{commit}}", repo_dir)
        if current_final
        else None
    )
    messages = git_ops.commit_messages_between(base_sha, source_sha, repo_dir)
    summary = versioning.summarize_commits(messages)
    current_final = current_final or ZERO
    if is_release:
        version = versioning.next_release_version(current_final, summary, source_tags, prefix)
    else:
        version = versioning.next_prerelease_version(current_final, summary, source_tags, prefix)
    return version, summary, [m.splitlines()[0] for m in messages]


# ── Single stage: squash-merge a PR into the release branch ─────────────────────


def _pr_refusal(info: dict, pr: int, target: str) -> str | None:
    """Return why the PR cannot be released on target, or None when it can."""
    if info["baseRefName"] != target:
        return f"REFUSED: PR #{pr} targets {info['baseRefName']!r}, not {target!r}"
    if info["state"] == "CLOSED":
        return f"REFUSED: PR #{pr} is closed without merge"
    return None


def _merged_pr_released(pr: int, merge_sha: str, prefix: str, repo_dir: str) -> bool:
    """Print the state of an already merged PR; return True when it already has a release tag."""
    released = [
        t for t in git_ops.tags_pointing_at(merge_sha, repo_dir) if versioning.parse_tag(t, prefix)
    ]
    if released:
        print(f"nothing to do: PR #{pr} is merged and released as {released[0]}")
        return True
    print(f"PR #{pr} is already merged ({merge_sha}) but untagged -- resuming at the tag step")
    return False


def _pr_plan(
    info: dict, base: str, config: dict, run: _Run
) -> tuple[Version | None, versioning.CommitTypeSummary, str | None] | None:
    """Compute version and notes for a PR; None when the release notes are refused."""
    prefix = config["tag_prefix"]
    current_final = (
        versioning.highest_final_tag(git_ops.tags_merged(base, run.repo_dir), prefix) or ZERO
    )
    messages = [f"{c['messageHeadline']}\n\n{c['messageBody']}".strip() for c in info["commits"]]
    summary = versioning.summarize_commits(messages)
    version = versioning.next_release_version(current_final, summary, [], prefix)
    notes = None
    if version is not None:
        subjects = [c["messageHeadline"] for c in info["commits"]]
        notes = _release_notes(info["headRefOid"], version, subjects, config, run)
        if notes is None:
            return None
    return version, summary, notes


def _merge_pr(pr: int, head_sha: str, repo_dir: str) -> str:
    """Squash-merge the PR, deleting its branch, and return the merge commit SHA."""
    repo = git_ops.gh_json(["repo", "view", "--json", "nameWithOwner"], repo_dir)
    # --repo keeps gh from switching or deleting the local checkout's branch.
    git_ops.gh(
        [
            "pr",
            "merge",
            str(pr),
            "--repo",
            repo["nameWithOwner"],
            "--squash",
            "--delete-branch",
            "--match-head-commit",
            head_sha,
        ],
        repo_dir,
    )
    merge_info = git_ops.gh_json(["pr", "view", str(pr), "--json", "mergeCommit"], repo_dir)
    git_ops.fetch_origin(repo_dir)
    return merge_info["mergeCommit"]["oid"]


def _open_pr(target: str, pr: int, repo_dir: str) -> dict | None:
    """Fetch the PR and its refs; None (after printing why) when it cannot be released on target."""
    info = git_ops.gh_json(
        [
            "pr",
            "view",
            str(pr),
            "--json",
            "state,baseRefName,headRefName,headRefOid,mergeCommit,commits,url",
        ],
        repo_dir,
    )
    refusal = _pr_refusal(info, pr, target)
    if refusal:
        print(refusal, file=sys.stderr)
        return None
    git_ops.fetch_origin(repo_dir)
    git_ops.fetch_ref(f"pull/{pr}/head", repo_dir)
    return info


def _release_pr(target: str, pr: int, config: dict, run: _Run) -> int:
    """Squash-merge the PR into target, tag the merge commit and create the GitHub Release."""
    info = _open_pr(target, pr, run.repo_dir)
    if info is None:
        return 1
    merged = info["state"] == "MERGED"

    if merged:
        merge_sha = info["mergeCommit"]["oid"]
        if _merged_pr_released(pr, merge_sha, config["tag_prefix"], run.repo_dir):
            return 0
        base = f"{merge_sha}^"
    else:
        if not _check_and_run_gate(config["gate"], info["headRefName"], info["headRefOid"], run):
            return 1
        base = f"origin/{target}"

    plan = _pr_plan(info, base, config, run)
    if plan is None:
        return 1

    if not run.execute:
        action = "tag" if merged else "squash-merge"
        print(
            f"DRY RUN -- would {action} PR #{pr} ({info['url']}) on {target}. "
            f"Version: {_describe(plan[0], config)}"
        )
        return 0
    return _complete_pr(pr, info, plan, config, run)


def _complete_pr(
    pr: int,
    info: dict,
    plan: tuple[Version | None, versioning.CommitTypeSummary, str | None],
    config: dict,
    run: _Run,
) -> int:
    """Merge the PR when it is still open, then tag the merge commit and release it."""
    version, summary, notes = plan
    repo_dir = run.repo_dir
    if info["state"] == "MERGED":
        merge_sha = info["mergeCommit"]["oid"]
    else:
        merge_sha = _merge_pr(pr, info["headRefOid"], repo_dir)
        print(f"Merged PR #{pr} into {info['baseRefName']}: {merge_sha}")

    if version is None:
        print("No versionable change -- merged, no new tag")
        return 0
    tag_name = config["tag_prefix"] + str(version)
    git_ops.create_tag(tag_name, merge_sha, _tag_message(summary), repo_dir)
    git_ops.push_tag(tag_name, repo_dir)
    print(f"Tagged {merge_sha} as {tag_name}")
    return _create_github_release(tag_name, notes, repo_dir)


# ── Shared steps ────────────────────────────────────────────────────────────────


def _gate_refusal(branch: str, sha: str, repo_dir: str) -> str | None:
    """Return why the local checkout cannot run the gate for sha on branch, or None."""
    if git_ops.current_branch(repo_dir) != branch:
        return f"REFUSED: checked-out branch must be {branch!r} to run the gate"
    if not git_ops.is_clean_tree(repo_dir):
        return "REFUSED: working tree is not clean"
    if git_ops.rev_parse("HEAD", repo_dir) != sha:
        return f"REFUSED: local HEAD is not {sha} -- pull first"
    return None


def _check_and_run_gate(gate: list[list[str]], branch: str, sha: str, run: _Run) -> bool:
    """The local-checkout checks exist so the gate tests exactly the commit being
    promoted -- with no gate there is nothing to test, and they are skipped."""
    if not gate:
        print("Gate: none configured")
        return True
    refusal = _gate_refusal(branch, sha, run.repo_dir)
    if refusal:
        print(refusal, file=sys.stderr)
        return False
    print("Gate: " + " && ".join(" ".join(cmd) for cmd in gate))
    if not run.execute:
        print("(dry run: gate not executed)")
        return True
    for cmd in gate:
        if subprocess.run(cmd, cwd=run.repo_dir, check=False).returncode != 0:
            print(f"REFUSED: gate failed: {' '.join(cmd)}", file=sys.stderr)
            return False
    return True


def _release_notes(
    sha: str, version: Version, subjects: list[str], config: dict, run: _Run
) -> str | None:
    """The CHANGELOG section for the version when a changelog is configured (it
    must exist at the promoted commit), else the list of commit subjects."""
    path = config["changelog"]
    if not path:
        return "\n".join(f"- {s}" for s in subjects)
    changelog = git_ops.show_file(sha, path, run.repo_dir) or ""
    section = versioning.changelog_section(changelog, version)
    if section:
        return section
    message = (
        f"{path} at {sha[:7]} has no '## [{version}]' section -- cut [Unreleased] into "
        f"'## [{version}] - YYYY-MM-DD' on the source branch, push, then re-run"
    )
    if run.execute:
        print(f"REFUSED: {message}", file=sys.stderr)
        return None
    print(f"NOTE: {message}")
    return ""


def _describe(version: Version | None, config: dict) -> str:
    """Return the tag the promotion would create, or a note when there is none."""
    if version is None:
        return "(no versionable change -- no new tag)"
    return config["tag_prefix"] + str(version)


def _tag_message(summary: versioning.CommitTypeSummary) -> str:
    """Return the annotated tag message listing the commit types in the release."""
    parts = []
    if summary.has_feat:
        parts.append("feat")
    if summary.has_fix_or_enh:
        parts.append("fix/enh")
    if summary.has_breaking:
        parts.append("BREAKING CHANGE")
    return f"includes: {', '.join(parts)}" if parts else "no versionable change"


def _create_github_release(tag_name: str, notes: str | None, repo_dir: str) -> int:
    """Runs after the tag is pushed, so a failure here must not read as a failed
    promotion -- it exits 4 with the command to finish by hand."""
    try:
        git_ops.gh(
            [
                "release",
                "create",
                tag_name,
                "--title",
                tag_name,
                "--notes",
                notes or "",
                "--verify-tag",
            ],
            repo_dir,
        )
    except (git_ops.GitCommandError, OSError) as exc:
        print(f"WARNING: tag {tag_name} pushed but release not created: {exc}", file=sys.stderr)
        print(f"Finish by hand: gh release create {tag_name} --title {tag_name}", file=sys.stderr)
        return 4
    print(f"Released {tag_name}")
    return 0


def main() -> int:
    """Parse the command line and run promote."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("target", help="stage branch to promote into (e.g. preprod, main)")
    parser.add_argument("--pr", type=int, help="single-stage repos: the PR to merge and release")
    parser.add_argument("--execute", action="store_true", help="actually act -- default is dry run")
    parser.add_argument("--repo-dir", default=".")
    args = parser.parse_args()
    return promote(args.target, args.repo_dir, args.execute, args.pr)


if __name__ == "__main__":
    sys.exit(main())
