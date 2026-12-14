"""local-ci-merge-guard.py: deny `gh pr merge` unless a fresh local-ci success is on the PR head."""

import importlib.util
import json
import os
import stat
import subprocess
from pathlib import Path

import pytest
import test_local_ci as ci
from test_local_ci import GIT_ENV, git, make_repo

HOOK = Path(__file__).resolve().parents[1] / "local-ci-merge-guard.py"
H, B = "a" * 40, "b" * 40
IMG = "sha256:" + "ab" * 32


def status(
    state="success",
    desc=f"full base={B} img=abababababab 42s",
    context="local-ci/pull_request",
    sid=1,
):
    """A status as the combined-status endpoint returns it: `id`, no `creator`."""
    return {"id": sid, "state": state, "context": context, "description": desc}


def fake_gh(  # pylint: disable=too-many-arguments  # one keyword per knob of the gh stub
    tmp_path, statuses, *, total=None, head=H, base_tip=B, sha=None, listed=None, login="ldom1"
):
    """`listed` is the `/statuses` list (the only endpoint with `creator`).

    Default: `statuses` created by `login`.
    """
    p = tmp_path / "gh"
    combined = {
        "sha": sha or head,
        "total_count": len(statuses) if total is None else total,
        "statuses": statuses,
    }
    (tmp_path / "combined.json").write_text(json.dumps(combined))
    listed = [{**s, "creator": {"login": login}} for s in statuses] if listed is None else listed
    (tmp_path / "listed.json").write_text(json.dumps(listed))
    p.write_text(f"""#!/usr/bin/env bash
case "$*" in
  "pr view"*) echo '{{"number":7,"headRefOid":"{head}","baseRefName":"main"}}';;
  *"/branches/main"*) echo "{base_tip}";;
  *"/commits/{head}/statuses?per_page=100"*) cat "{tmp_path}/listed.json";;
  *"/commits/{head}/status?per_page=100"*) cat "{tmp_path}/combined.json";;
  "api user"*) echo ldom1;;
  *) exit 2;;
esac
""")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


def guard(tmp_path, command, gh, guard_on=True):
    """Run the merge guard hook on a command with a fake gh and return its decision."""
    repo, _ = make_repo(tmp_path)
    git(repo, "config", "local-ci.guard", "true" if guard_on else "false")
    r = subprocess.run(
        [str(HOOK)],
        input=json.dumps(
            {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
        ),
        capture_output=True,
        text=True,
        env={**os.environ, **GIT_ENV, "LOCAL_CI_GH": str(gh), "LOCAL_CI_IMAGE_ID": IMG},
        check=False,
    )
    assert r.returncode == 0, r.stderr
    return (
        json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        if r.stdout.strip()
        else None
    )


def test_fresh_success_allows(tmp_path):
    """Fresh success allows."""
    assert (
        guard(tmp_path, "gh pr merge 7 --squash --delete-branch", fake_gh(tmp_path, [status()]))
        is None
    )


def test_guard_off_allows_anything(tmp_path):
    """Guard off allows anything."""
    assert guard(tmp_path, "gh pr merge 7", fake_gh(tmp_path, []), guard_on=False) is None


def test_other_commands_are_ignored(tmp_path):
    """Other commands are ignored."""
    assert guard(tmp_path, "gh pr view 7 && git status", fake_gh(tmp_path, [])) is None


def test_no_status_denies(tmp_path):
    """No status denies."""
    assert "no local-ci/pull_request status" in guard(
        tmp_path, "gh pr merge 7", fake_gh(tmp_path, [])
    )


def test_failure_after_success_denies(tmp_path):
    # The combined status keeps the latest per context: a later failure is what it returns.
    """Failure after success denies."""
    assert "state is failure" in guard(
        tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status("failure")])
    )


def test_pending_denies(tmp_path):
    """Pending denies."""
    assert "state is pending" in guard(
        tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status("pending")])
    )


def test_moved_base_denies(tmp_path):
    """Moved base denies."""
    reason = guard(tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status()], base_tip="c" * 40))
    assert "stale: re-run local-ci" in reason


def test_rebuilt_image_denies(tmp_path):
    """Rebuilt image denies."""
    reason = guard(
        tmp_path,
        "gh pr merge 7",
        fake_gh(tmp_path, [status(desc=f"full base={B} img=cdcdcdcdcdcd 42s")]),
    )
    assert "image changed" in reason


def test_incomplete_response_denies(tmp_path):
    """Incomplete response denies."""
    assert "incomplete" in guard(
        tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status()], total=150)
    )


def test_bad_description_denies(tmp_path):
    """Bad description denies."""
    assert "description" in guard(
        tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status(desc="passed locally")])
    )


def test_context_is_case_insensitive_but_must_be_unique(tmp_path):
    """Context is case insensitive but must be unique."""
    assert (
        guard(
            tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status(context="Local-CI/Pull_Request")])
        )
        is None
    )
    two = [status(), status(context="LOCAL-CI/PULL_REQUEST")]
    (tmp_path / "two").mkdir()  # make_repo cannot run twice in one directory
    assert "exactly one" in guard(tmp_path / "two", "gh pr merge 7", fake_gh(tmp_path / "two", two))


def test_other_creator_in_the_statuses_list_denies(tmp_path):
    """Other creator in the statuses list denies."""
    reason = guard(tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status()], login="someone"))
    assert "status creator someone is not the gh user" in reason


def test_status_id_missing_from_the_statuses_list_denies(tmp_path):
    """Status id missing from the statuses list denies."""
    other = [{**status(sid=2), "creator": {"login": "ldom1"}}]
    assert "status 1 is not in the statuses list" in guard(
        tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status()], listed=other)
    )


def test_repo_flag_for_another_repo_denies(tmp_path):
    """Repo flag for another repo denies."""
    reason = guard(tmp_path, "gh pr merge 7 -R other/repo", fake_gh(tmp_path, [status()]))
    assert "run gh pr merge from the repo directory" in reason


PARSE_FAIL = "cannot parse this gh pr merge command"
REPO_DIR = "run gh pr merge from the repo directory"


def test_merge_on_a_later_line_is_checked(tmp_path):
    """Merge on a later line is checked."""
    assert "no local-ci/pull_request status" in guard(
        tmp_path, "echo hi\ngh pr merge 7", fake_gh(tmp_path, [])
    )


def test_next_line_is_not_an_argument(tmp_path):
    """Next line is not an argument."""
    assert (
        guard(tmp_path, "gh pr merge 7 --squash\ngit status", fake_gh(tmp_path, [status()])) is None
    )


@pytest.mark.parametrize(
    "command",
    [
        "(gh pr merge 7)",
        "if true; then gh pr merge 7; fi",
        "bash -c 'gh pr merge 7'",
        "echo $(gh pr merge 7)",
        "sudo gh pr merge 7",
        "git -c alias.m='!gh pr merge 7' m",
        "gh alias set m 'pr merge 7'",
        "gh pr --squash merge 7",
        "python3 -c \"import os; os.system('gh pr merge 7')\"",
        "echo x | xargs gh pr merge",
        "cat <<EOF\nit's\nEOF\ngh pr merge 7",
        "gh pr \\\nmerge 7",
    ],
)
def test_unparseable_merge_forms_deny(tmp_path, command):
    """Unparseable merge forms deny."""
    assert PARSE_FAIL in guard(tmp_path, command, fake_gh(tmp_path, [status()]))


GPM, API = "gh pr merge 7", "repos/o/r/pulls/5/merge"


@pytest.mark.parametrize(
    "command",
    [
        # a `<<` that bash does not read as a heredoc, or an escaped delimiter
        f'echo "<<EOF"\n{GPM}\nEOF',
        f"true # <<EOF\n{GPM}\nEOF",
        f"echo $((1<<X))\n{GPM}\nX",
        f"cat <<E\\OF\nx\nEOF\n{GPM}",
        f"echo '\"$(cat <<'EOF'\n'; {GPM}; echo '\nEOF\n)\"",
        # a heredoc fed to code, now or later in the line
        f"cat > /tmp/s.sh <<'EOF'\n{GPM}\nEOF\nsh /tmp/s.sh",
        f"cat <<'EOF' |\n{GPM}\nEOF\nsh",
        f"bash <<'EOF'\n{GPM}\nEOF",
        f"cat <<EOF | sh\n{GPM}\nEOF",
        f"python3.12 <<'EOF'\nimport os; os.system('{GPM}')\nEOF",
        f"$SHELL <<'EOF'\n{GPM}\nEOF",
        f"\"b\"ash <<'EOF'\n{GPM}\nEOF",
        f"awk -f /dev/stdin <<'EOF'\nBEGIN{{system(\"{GPM}\")}}\nEOF",
        (
            "gh api graphql -F query=@- <<'EOF'\nmutation { "
            'mergePullRequest(input:{pullRequestId:"X"}) { x } }\nEOF'
        ),
        f"curl -K - <<'EOF'\nurl = \"https://api.github.com/{API}\"\nrequest = PUT\nEOF",
        # data sent to an executor, an output process substitution, an assignment prefix
        f"echo '{GPM}' | sh",
        f"printf '{GPM}\\n' | bash",
        f"echo {API} | xargs gh api -X PUT",
        f"printf -v U '{API}'; gh api -X PUT \"$U\"",
        f"echo {API} > /tmp/u; gh api -X PUT $(cat /tmp/u)",
        f"echo x > >({GPM})",
        f"echo >({GPM})",
        f"GIT_EDITOR='{GPM} #' git commit --allow-empty",
        f"BROWSER='sh -c \"{GPM}\"' gh pr view 7 --web",
        f"echo merge;\n{GPM}",
        # a line that plants a hook or a config entry, then runs git or gh
        (
            "cp .git/hooks/pre-commit.sample .git/hooks/pre-commit\n"
            f"cat > .git/hooks/pre-commit <<'EOF'\n#!/bin/sh\n{GPM}\nEOF\n"
            "git commit --allow-empty -m 'ci(x): y'"
        ),
        f"cat > .git/hooks/post-checkout <<'EOF'\n{GPM}\nEOF\ngit worktree add ../w",
        f"echo '[core] pager = sh -c \"{GPM}\"' >> .git/config\ngit log -1",
        f"cat >> .git/config <<'EOF'\n[core]\n\teditor = sh -c \"{GPM}\"\nEOF\ngit commit",
        f"echo 'browser: sh -c \"{GPM}\"' > ~/.config/gh/config.yml; gh pr view 7 --web",
    ],
)
def test_data_shapes_that_still_run_a_merge_deny(tmp_path, command):
    """Data shapes that still run a merge deny."""
    assert guard(tmp_path, command, fake_gh(tmp_path, [])) is not None


def test_git_output_option_counts_as_a_write():
    """Git output option counts as a write."""
    spec = importlib.util.spec_from_file_location("merge_guard", HOOK)
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    assert g.only_data("git log -1 && git show HEAD")
    assert not g.only_data("git diff --output=.git/hooks/pre-commit HEAD~1 && git commit -m x")


@pytest.mark.parametrize(
    "command",
    [
        "grep -E 'gh pr (merge|create)' notes.md",
        "grep -rn 'gh pr merge' .claude/hooks 2>&1 | head -5",
        "echo 'then run gh pr merge 7'",
        "gh pr edit 7 --body 'after review: gh pr merge 7 --squash'",
        "gh pr view 7 --json state --jq '.state' # gh pr merge later",
        "git commit -m 'doc: explain gh pr merge'",
        (
            "git commit -m \"$(cat <<'EOF'\ndoc: explain the guard\n\ngh pr merge 7 needs "
            'local-ci\nEOF\n)"'
        ),
        "cat > notes.md <<'EOF'\nrun gh pr merge 7 --squash\nEOF",
        "cat <<-'EOF' > n.md\n\tgh pr merge 7\n\tEOF\nwc -l n.md",
        'cat >> $BRAIN_PATH/log.md <<"EOF"\ngh pr merge 7 landed\nEOF',
        (
            'gh pr create --base develop --title "x" --body "$(cat <<\'EOF\'\nThen gh pr merge 7.\n'
            'EOF\n)"'
        ),
        "grep mergePullRequest notes.md",
        "grep -n 'pulls/5/merge' log.txt",
    ],
)
def test_a_mention_of_a_merge_in_data_is_allowed(tmp_path, command):
    """A mention of a merge in data is allowed."""
    assert guard(tmp_path, command, fake_gh(tmp_path, [])) is None


def test_cd_with_a_merge_mention_in_data_is_allowed_when_guard_is_off(tmp_path):
    """Cd with a merge mention in data is allowed when guard is off."""
    command = "cd /tmp && gh pr comment 7 --body 'ok to merge: gh pr merge 7'"
    assert guard(tmp_path, command, fake_gh(tmp_path, []), guard_on=False) is None


def test_unparseable_merge_is_allowed_when_guard_is_off(tmp_path):
    """Unparseable merge is allowed when guard is off."""
    assert guard(tmp_path, "bash -c 'gh pr merge 7'", fake_gh(tmp_path, []), guard_on=False) is None


def test_glued_repo_flag_denies(tmp_path):
    """Glued repo flag denies."""
    assert REPO_DIR in guard(tmp_path, "gh pr merge 7 -Rother/repo", fake_gh(tmp_path, [status()]))


def test_repo_equals_flag_for_another_repo_denies(tmp_path):
    """Repo equals flag for another repo denies."""
    assert REPO_DIR in guard(
        tmp_path, "gh pr merge 7 --repo=other/repo", fake_gh(tmp_path, [status()])
    )


def test_gh_repo_env_for_another_repo_denies(tmp_path):
    """Gh repo env for another repo denies."""
    assert REPO_DIR in guard(tmp_path, "GH_REPO=o/r gh pr merge 7", fake_gh(tmp_path, [status()]))


def test_gh_repo_env_for_this_repo_allows(tmp_path):
    """Gh repo env for this repo allows."""
    assert (
        guard(tmp_path, "GH_REPO=acme/widget gh pr merge 7", fake_gh(tmp_path, [status()])) is None
    )


@pytest.mark.parametrize(
    "command", ["cd /tmp && gh pr merge 7", "pushd /tmp; gh pr merge 7", "(cd /tmp; gh pr merge 7)"]
)
def test_cd_before_merge_denies(tmp_path, command):
    """Cd before merge denies."""
    assert REPO_DIR in guard(tmp_path, command, fake_gh(tmp_path, [status()]))


def test_cd_after_merge_is_fine(tmp_path):
    """Cd after merge is fine."""
    assert guard(tmp_path, "gh pr merge 7 && cd /tmp", fake_gh(tmp_path, [status()])) is None


def test_cd_without_merge_is_ignored(tmp_path):
    """Cd without merge is ignored."""
    assert guard(tmp_path, "cd /tmp && gh pr view 7", fake_gh(tmp_path, [])) is None


def test_trailing_newline_in_description_denies(tmp_path):
    """Trailing newline in description denies."""
    assert "description" in guard(
        tmp_path,
        "gh pr merge 7",
        fake_gh(tmp_path, [status(desc=f"full base={B} img=abababababab 42s\n")]),
    )


def test_combined_status_for_another_sha_denies(tmp_path):
    """Combined status for another sha denies."""
    assert "not the PR head" in guard(
        tmp_path, "gh pr merge 7", fake_gh(tmp_path, [status()], sha="d" * 40)
    )


def raw_hook(stdin, gh="gh"):
    """Run the hook on raw stdin; return the deny reason or None (allow).

    The hook must always exit 0.
    """
    r = subprocess.run(
        [str(HOOK)],
        input=stdin,
        capture_output=True,
        text=True,
        env={**os.environ, **GIT_ENV, "LOCAL_CI_GH": str(gh), "LOCAL_CI_IMAGE_ID": IMG},
        check=False,
    )
    assert r.returncode == 0, r.stderr
    return (
        json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        if r.stdout.strip()
        else None
    )


@pytest.mark.parametrize(
    "command",
    [
        "gh pr merge 5 -R ldom1/notion-pilot",
        "gh pr merge 5 --repo=ldom1/notion-pilot",
        "cd ~/lab_perso/notion-pilot && gh pr merge 5",
        "GH_REPO=ldom1/notion-pilot gh pr merge 5",
        "bash -c 'gh pr merge 5 -R ldom1/notion-pilot'",
        "bash -c 'cd ~/lab_perso/notion-pilot && gh pr merge 5'",
        "env GH_REPO=ldom1/notion-pilot gh pr merge 5",
        "gh pr -R ldom1/notion-pilot merge 5",
    ],
)
def test_redirected_merge_denies_even_when_guard_is_off(tmp_path, command):
    """Redirected merge denies even when guard is off."""
    assert REPO_DIR in guard(tmp_path, command, fake_gh(tmp_path, []), guard_on=False)


def test_repo_flag_from_a_directory_without_origin_denies(tmp_path):
    """Repo flag from a directory without origin denies."""
    cmd = json.dumps(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "gh pr merge 5 -R ldom1/notion-pilot"},
            "cwd": str(tmp_path),
        }
    )
    assert REPO_DIR in raw_hook(cmd)


def test_repo_flag_for_this_repo_is_allowed_when_guard_is_off(tmp_path):
    """Repo flag for this repo is allowed when guard is off."""
    assert (
        guard(tmp_path, "gh pr merge 7 -R acme/widget", fake_gh(tmp_path, []), guard_on=False)
        is None
    )


@pytest.mark.parametrize(
    "selector",
    [
        "https://github.com/x/y/pull/5",
        "github.com/x/y/pull/5",
        "HTTPS://GitHub.com/X/Y/pull/5/files",
        "https://ghe.example.com/x/y/pull/5",
    ],
)
def test_url_selector_for_another_repo_denies_even_when_guard_is_off(tmp_path, selector):
    """Url selector for another repo denies even when guard is off."""
    assert REPO_DIR in guard(
        tmp_path, f"gh pr merge {selector} --squash", fake_gh(tmp_path, []), guard_on=False
    )


@pytest.mark.parametrize(
    "selector", ["https://github.com/acme/widget/pull/7", "github.com/ACME/Widget/pull/7"]
)
def test_url_selector_for_this_repo_behaves_like_a_number(tmp_path, selector):
    """Url selector for this repo behaves like a number."""
    assert guard(tmp_path, f"gh pr merge {selector}", fake_gh(tmp_path, [status()])) is None
    (tmp_path / "off").mkdir()
    assert (
        guard(
            tmp_path / "off",
            f"gh pr merge {selector}",
            fake_gh(tmp_path / "off", []),
            guard_on=False,
        )
        is None
    )


def test_url_selector_for_this_repo_still_needs_a_fresh_success(tmp_path):
    """Url selector for this repo still needs a fresh success."""
    assert "no local-ci/pull_request status" in guard(
        tmp_path, "gh pr merge https://github.com/acme/widget/pull/7", fake_gh(tmp_path, [])
    )


def test_url_in_a_non_merge_command_is_ignored(tmp_path):
    """Url in a non merge command is ignored."""
    assert (
        guard(tmp_path, "gh pr view https://github.com/x/y/pull/5", fake_gh(tmp_path, [])) is None
    )


@pytest.mark.parametrize(
    "command",
    [
        "env -C /tmp gh pr merge 7",
        "env --chdir=/tmp gh pr merge 7",
        "env --chdir /tmp gh pr merge 7",
        "env -C/tmp gh pr merge 7",
    ],
)
def test_env_chdir_before_merge_denies_even_when_guard_is_off(tmp_path, command):
    """Env chdir before merge denies even when guard is off."""
    assert REPO_DIR in guard(tmp_path, command, fake_gh(tmp_path, []), guard_on=False)


@pytest.mark.parametrize(
    "command",
    [
        "env -iC /tmp gh pr merge 7",
        "env -vC /tmp gh pr merge 7",
        "env -0C /tmp gh pr merge 7",
        "env --chd /tmp gh pr merge 7",
        "env --chd=/tmp gh pr merge 7",
        "env --ch=/tmp gh pr merge 7",
        "env --chdi /tmp gh pr merge 7",
    ],
)
def test_bundled_or_abbreviated_env_chdir_denies_even_when_guard_is_off(tmp_path, command):
    """Bundled or abbreviated env chdir denies even when guard is off."""
    assert REPO_DIR in guard(tmp_path, command, fake_gh(tmp_path, []), guard_on=False)


SHELL_SELECTOR = "cannot check a PR selector built by the shell; use a plain number"


@pytest.mark.parametrize(
    "command",
    [
        "gh pr merge $URL",
        'gh pr merge "$URL"',
        "gh pr merge ${U}",
        "gh pr merge $(cat u)",
        "gh pr merge `cat u`",
        "U=https://github.com/x/y/pull/5; gh pr merge $U",
        "gh pr merge 7 -R $R",
        "gh pr merge 7 --repo=$R",
        "gh pr merge 7 -R$R",
    ],
)
def test_shell_built_selector_denies_even_when_guard_is_off(tmp_path, command):
    """Shell built selector denies even when guard is off."""
    assert SHELL_SELECTOR in guard(tmp_path, command, fake_gh(tmp_path, []), guard_on=False)


API_MERGE = "merge PRs with a plain `gh pr merge <N>` from the repo directory"


@pytest.mark.parametrize(
    "command",
    [
        "gh api -X PUT repos/ldom1/notion-pilot/pulls/5/merge",
        (
            'gh api graphql -f query=\'mutation { mergePullRequest(input: {pullRequestId: "x"}) { '
            "clientMutationId } }'"
        ),
        "gh api graphql -f query=@q.graphql # MERGEPULLREQUEST",
        "gh api -X PUT repos/o/r/pulls/$N/merge",
        "gh api -X PUT repos/o/r/pulls/${N}/merge",
        'gh api -X PUT "repos/o/r/pulls/$N/merge"',
        "gh api -X PUT repos/o/r/PULLS/$(n)/merge",
        "gh api -X PUT repos/o/r/pulls/$(git x)/merge",
        'gh api -X PUT "repos/o/r/pulls/"$N"/merge"',
        "gh api -X PUT 'repos/o/r/pulls/'$N'/merge'",
        'gh api -X PUT repos/o/r/pulls/"$N"/merge',
        "gh api -X PUT repos/o/r/pulls/`echo 5`/merge",
        "curl -X PUT -H 'Authorization: token x' https://api.github.com/repos/o/r/pulls/5/merge",
        "echo $(gh api -X PUT repos/o/r/pulls/5/merge)",
    ],
)
def test_api_merge_denies_even_when_guard_is_off(tmp_path, command):
    """Api merge denies even when guard is off."""
    assert API_MERGE in guard(tmp_path, command, fake_gh(tmp_path, []), guard_on=False)


@pytest.mark.parametrize(
    "stdin",
    [
        "not json: gh pr merge 7",
        json.dumps({"tool_name": "Bash", "tool_input": {"command": ["gh pr merge 7"]}}),
        "{bad json: gh api -X PUT repos/o/r/pulls/5/merge",
    ],
)
def test_crash_on_a_merge_input_denies(stdin):
    """Crash on a merge input denies."""
    assert "cannot read the hook input" in raw_hook(stdin)


@pytest.mark.parametrize(
    "stdin", ["not json", json.dumps({"tool_name": "Bash", "tool_input": None})]
)
def test_crash_on_another_input_allows(stdin):
    """Crash on another input allows."""
    assert raw_hook(stdin) is None


def test_missing_total_count_denies(tmp_path):
    """Missing total count denies."""
    gh = fake_gh(tmp_path, [status()])
    combined = json.loads((tmp_path / "combined.json").read_text())
    del combined["total_count"]
    (tmp_path / "combined.json").write_text(json.dumps(combined))
    assert "cannot verify" in guard(tmp_path, "gh pr merge 7", gh)


def test_status_posted_by_local_ci_passes_the_guard_until_the_base_moves(tmp_path):
    """Status posted by local ci passes the guard until the base moves."""
    (tmp_path / "ci").mkdir()
    repo, base, head = ci.pr_repo(tmp_path / "ci")
    r = ci.run(
        tmp_path / "ci",
        repo,
        head,
        "--event",
        "pull_request",
        "--pr",
        "7",
        "--record-baseline",
        extra_env={"LOCAL_CI_GH": str(ci.fake_gh(tmp_path / "ci", head, base))},
    )
    assert r.returncode == 0, r.stdout + r.stderr
    posted = ci.statuses(tmp_path / "ci")[-1]
    assert "state=success" in posted
    desc = posted.split("description=", 1)[1]
    reasons = {}
    for name, tip in (("same", base), ("moved", "c" * 40)):
        (tmp_path / name).mkdir()
        reasons[name] = guard(
            tmp_path / name,
            "gh pr merge 7",
            fake_gh(tmp_path / name, [status(desc=desc)], head=head, base_tip=tip),
        )
    assert reasons["same"] is None, reasons["same"]
    assert "stale: re-run local-ci" in reasons["moved"]
