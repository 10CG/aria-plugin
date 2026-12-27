"""scan.py end-to-end integration tests.

Verifies the top-level contract consumers depend on:
- snapshot_schema_version == "1.0"
- All required top-level keys present
- build_snapshot() returns (dict, exit_code)
- JSON output is valid and round-trippable
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from _helpers import tmp_repo, write_file

SCAN_PY = Path(__file__).resolve().parent.parent / "scripts" / "scan.py"


class TestScanPyDirectInvocation(unittest.TestCase):
    def test_help_exits_zero(self):
        p = subprocess.run(
            [sys.executable, str(SCAN_PY), "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode, 0)

    def test_scan_minimal_repo(self):
        with tmp_repo() as repo:
            out = repo / "snap.json"
            p = subprocess.run(
                [
                    sys.executable,
                    str(SCAN_PY),
                    "--project-root",
                    str(repo),
                    "--output",
                    str(out),
                ],
                capture_output=True,
                text=True,
            )
            # Exit 0 (all good) or 10 (soft errors acceptable)
            self.assertIn(p.returncode, (0, 10))
            self.assertTrue(out.exists())

            snap = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(snap["snapshot_schema_version"], "1.0")
            self.assertEqual(snap["generated_by"], "scan.py")
            # Spec C: top-level generated_at present, ISO 8601 UTC 'Z' form, and
            # its addition does NOT bump the schema version (additive field).
            self.assertRegex(
                snap["generated_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
            )

    def test_non_git_repo_exit_20(self):
        """Hard precondition: not a git repo → exit 20 (SKILL.md §Exit code contract)."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "snap.json"
            p = subprocess.run(
                [
                    sys.executable,
                    str(SCAN_PY),
                    "--project-root",
                    str(tmp),
                    "--output",
                    str(out),
                ],
                capture_output=True,
                text=True,
            )
            # Should exit 20 (hard precondition fail) or 10 (soft handling)
            self.assertIn(p.returncode, (10, 20))


class TestBuildSnapshotShape(unittest.TestCase):
    """build_snapshot() must produce a stable shape — key drift breaks consumers."""

    def test_required_top_level_keys(self):
        from scan import build_snapshot

        with tmp_repo() as repo:
            snap, _ = build_snapshot(repo)
            required = {
                "snapshot_schema_version",
                "generated_by",
                "project_root",
                "interrupt",
                "git",
                "upm",
                "changes",
                "requirements",
                "openspec",
                "architecture",
                "readme",
                "standards",
                "audit",
                "custom_checks",
                "sync_status",
                "forgejo_config",
                "errors",
            }
            missing = required - set(snap.keys())
            self.assertEqual(missing, set(), msg=f"missing top-level keys: {missing}")

    def test_schema_version_constant(self):
        from scan import SNAPSHOT_SCHEMA_VERSION, build_snapshot

        self.assertEqual(SNAPSHOT_SCHEMA_VERSION, "1.0")
        with tmp_repo() as repo:
            snap, _ = build_snapshot(repo)
            self.assertEqual(snap["snapshot_schema_version"], "1.0")

    def test_errors_is_list(self):
        from scan import build_snapshot

        with tmp_repo() as repo:
            snap, _ = build_snapshot(repo)
            self.assertIsInstance(snap["errors"], list)


class TestIssueStatusOptIn(unittest.TestCase):
    """issue_status appears ONLY when issue_scan.enabled=true (Spec invariant)."""

    def test_issue_status_absent_when_disabled(self):
        from scan import build_snapshot

        with tmp_repo() as repo:
            # No .aria/config.json → issue_scan disabled → no issue_status key
            snap, _ = build_snapshot(repo)
            self.assertNotIn("issue_status", snap)

    def test_issue_status_present_when_enabled(self):
        from scan import build_snapshot

        with tmp_repo() as repo:
            write_file(
                repo / ".aria" / "config.json",
                json.dumps(
                    {"state_scanner": {"issue_scan": {"enabled": True}}}
                ),
            )
            snap, _ = build_snapshot(repo)
            self.assertIn("issue_status", snap)


class TestSnapshotSelfConsistencyAC5(unittest.TestCase):
    """AC-5 (task 2.12, main spec stale-refs-false-parity) — the cross-collector
    invariant the spec's originating accident violated: `tracks_multibranch` listing
    handoff files on `origin/master` that HEAD cannot reach, while `sync_status`
    simultaneously reports `overall_parity: true` with no reason.

    `_run` is mocked at the `scan` module boundary so each case pins ONE predicate;
    building real diverged repos would make the fixtures the thing under test.
    """

    HEALTHY_GIT = {"current_branch": "master", "detached_head": False}
    HEALTHY_TRACKS = {
        "tracks": [{
            "track_id": "t-1",
            "filename": "2026-07-19-x.md",
            # Top-level file, so rel_path equals filename. The key is required:
            # _same_branch_head_unreachable_tracks composes the git path from
            # rel_path and early-exits without it (10CG/Aria#195).
            "rel_path": "2026-07-19-x.md",
            "branch": "master",
        }]
    }
    CLAIMS_PARITY = {
        "multi_remote": {"overall_parity": True, "enforced_remotes_resolved": ["origin"]},
        "current_branch": {"reason": None},
    }

    def _mock_run(self, *, ancestor_rc: int, log_rc: int = 0, sha: str = "deadbee0"):
        def fake(cmd, cwd, timeout=5):
            if cmd[:3] == ["git", "log", "-1"]:
                return (log_rc, f"{sha}\n" if (log_rc == 0 and sha) else "", "")
            if cmd[:2] == ["git", "merge-base"]:
                return (ancestor_rc, "", "")
            return (1, "", "unmocked")
        return fake

    def _check(self, git_data, tracks_data, sync_data, *, ancestor_rc, log_rc=0,
               sha="deadbee0"):
        from unittest import mock

        import scan

        with mock.patch.object(scan, "_run", side_effect=self._mock_run(
            ancestor_rc=ancestor_rc, log_rc=log_rc, sha=sha
        )):
            return scan._check_snapshot_self_consistency(
                Path("/x"), git_data, tracks_data, sync_data
            )

    def test_contradiction_is_reported(self):
        """Unreachable same-branch track + snapshot claiming health = the fingerprint."""
        errs = self._check(
            self.HEALTHY_GIT, self.HEALTHY_TRACKS, self.CLAIMS_PARITY, ancestor_rc=1
        )
        self.assertEqual(len(errs), 1)
        self.assertEqual(errs[0]["kind"], "snapshot_self_contradiction")
        self.assertEqual(errs[0]["tracks"][0]["track_id"], "t-1")

    def test_reachable_track_is_silent(self):
        errs = self._check(
            self.HEALTHY_GIT, self.HEALTHY_TRACKS, self.CLAIMS_PARITY, ancestor_rc=0
        )
        self.assertEqual(errs, [])

    def test_honest_parity_false_is_not_a_contradiction(self):
        """The snapshot already admits it is not in sync — the unreachable tracks are
        the EVIDENCE for that, not a contradiction of it."""
        sync = {
            "multi_remote": {"overall_parity": False, "enforced_remotes_resolved": ["origin"]},
            "current_branch": {"reason": None},
        }
        errs = self._check(self.HEALTHY_GIT, self.HEALTHY_TRACKS, sync, ancestor_rc=1)
        self.assertEqual(errs, [])

    def test_non_empty_reason_is_not_a_contradiction(self):
        """AC-5 is a disjunction: a non-empty `reason` also discharges it."""
        sync = {
            "multi_remote": {"overall_parity": True, "enforced_remotes_resolved": ["origin"]},
            "current_branch": {"reason": "network_timeout"},
        }
        errs = self._check(self.HEALTHY_GIT, self.HEALTHY_TRACKS, sync, ancestor_rc=1)
        self.assertEqual(errs, [])

    def test_other_branch_tracks_are_out_of_scope(self):
        """Scope discipline AC-5 states explicitly: "any commit HEAD cannot reach" would
        flag every repo that merely has other active branches (false-red on healthy
        repos). Only the HEAD branch's own tracks qualify."""
        tracks = {
            "tracks": [
                {"track_id": "t-2", "filename": "2026-07-19-y.md", "branch": "feature/other"}
            ]
        }
        errs = self._check(self.HEALTHY_GIT, tracks, self.CLAIMS_PARITY, ancestor_rc=1)
        self.assertEqual(errs, [])

    def test_detached_head_makes_no_claim(self):
        """Asserts the guard SHORT-CIRCUITS (zero subprocesses), not merely that the
        result is empty — an empty list alone would also pass with `_run` broken
        (review M5)."""
        from unittest import mock

        import scan

        git_data = {"current_branch": "master", "detached_head": True}
        with mock.patch.object(scan, "_run") as m:
            errs = scan._check_snapshot_self_consistency(
                Path("/x"), git_data, self.HEALTHY_TRACKS, self.CLAIMS_PARITY
            )
        self.assertEqual(errs, [])
        self.assertEqual(m.call_count, 0)

    def test_unevaluable_track_is_recorded_not_swallowed(self):
        """`git log` FAILED (rc != 0) ⇒ the detector could not evaluate. That is not
        "all clear" and must not ship as silence while the snapshot claims health.

        This replaces an earlier version of this test that asserted `errs == []` for
        the same input — i.e. it ratified a fail-OPEN hole (review C1/C2). The choice
        was never binary between silence and a false accusation: `inconclusive` is a
        third verdict, and it is the honest one. The rc != 0 population correlates
        positively with the stale-ref world this detector guards, so silence there is
        precisely the wrong default."""
        errs = self._check(
            self.HEALTHY_GIT, self.HEALTHY_TRACKS, self.CLAIMS_PARITY,
            ancestor_rc=1, log_rc=1,
        )
        self.assertEqual(len(errs), 1)
        self.assertEqual(errs[0]["kind"], "snapshot_consistency_inconclusive")
        self.assertEqual(errs[0]["tracks"][0]["filename"], "2026-07-19-x.md")
        # Rule #7: only a bounded label survives, never raw stderr.
        self.assertIn("error", errs[0]["tracks"][0])

    def test_empty_log_output_is_a_real_answer_not_an_error(self):
        """rc == 0 with empty stdout means git answered: this file has no commit on
        that ref. Genuinely nothing to claim — must NOT be reported as inconclusive.
        This is the twin that keeps the C1 fix from over-correcting into noise."""
        errs = self._check(
            self.HEALTHY_GIT, self.HEALTHY_TRACKS, self.CLAIMS_PARITY,
            ancestor_rc=1, log_rc=0, sha="",
        )
        self.assertEqual(errs, [])

    def test_detection_uses_enforced_set_not_hardcoded_origin(self):
        """Review I4: the detector must query the SAME remotes the verdict used.

        Fixture pins a repo whose enforced remote is `upstream`, not `origin` — with
        the old hardcoded `origin/<branch>` the git call would return empty on every
        track and the detector would silently never fire."""
        from unittest import mock

        import scan

        seen_refs = []

        def fake(cmd, cwd, timeout=5):
            if cmd[:3] == ["git", "log", "-1"]:
                seen_refs.append(cmd[4])
                return (0, "deadbee0\n", "")
            if cmd[:2] == ["git", "merge-base"]:
                return (1, "", "")
            return (1, "", "unmocked")

        sync = {
            "multi_remote": {
                "overall_parity": True,
                "enforced_remotes_resolved": ["upstream"],
            },
            "current_branch": {"reason": None},
        }
        with mock.patch.object(scan, "_run", side_effect=fake):
            errs = scan._check_snapshot_self_consistency(
                Path("/x"), self.HEALTHY_GIT, self.HEALTHY_TRACKS, sync
            )
        self.assertEqual(seen_refs, ["upstream/master"])
        self.assertEqual(len(errs), 1)
        self.assertEqual(errs[0]["tracks"][0]["remote"], "upstream")

    def test_empty_enforced_set_makes_no_claim(self):
        """If the policy left no participating remotes, there is nothing to compare
        against — the empty-set red is already reported by multi_remote's
        `enforced_set_empty` soft error, this detector must not pile on."""
        from unittest import mock

        import scan

        sync = {
            "multi_remote": {"overall_parity": True, "enforced_remotes_resolved": []},
            "current_branch": {"reason": None},
        }
        with mock.patch.object(scan, "_run") as m:
            errs = scan._check_snapshot_self_consistency(
                Path("/x"), self.HEALTHY_GIT, self.HEALTHY_TRACKS, sync
            )
        self.assertEqual(errs, [])
        self.assertEqual(m.call_count, 0)

    def test_missing_tracks_block_is_tolerated(self):
        errs = self._check(self.HEALTHY_GIT, {}, self.CLAIMS_PARITY, ancestor_rc=1)
        self.assertEqual(errs, [])

    # ── head-reachable short-circuit ────────────────────────────────────────
    # One `git merge-base --is-ancestor <remote>/<branch> HEAD` per remote; a remote
    # proven reachable never reaches the two probes per track. `_run` is faked with a
    # recorder that tells the head probe apart from the per-track ancestry probe: for
    # the first cmd[3] is the ref, for the second it is the commit.

    TWO_TRACKS = {
        "tracks": [
            {"track_id": "t-1", "filename": "2026-07-19-x.md",
             "rel_path": "2026-07-19-x.md", "branch": "master"},
            {"track_id": "t-2", "filename": "2026-07-19-y.md",
             "rel_path": "archive/2026-07-19-y.md", "branch": "master"},
        ]
    }

    def _recording_run(self, *, head_rc, track_ancestor_rc=1, log_rc=0, sha="deadbee0"):
        calls: list = []

        def fake(cmd, cwd, timeout=5):
            calls.append(list(cmd))
            if cmd[:3] == ["git", "log", "-1"]:
                return (log_rc, f"{sha}\n" if (log_rc == 0 and sha) else "", "")
            if cmd[:2] == ["git", "merge-base"]:
                is_head_probe = cmd[3].endswith("/master")
                return (head_rc if is_head_probe else track_ancestor_rc, "", "")
            return (1, "", "unmocked")

        return fake, calls

    def test_reachable_head_costs_one_probe_per_remote(self):
        """RED before the short-circuit: two tracks were probed twice each (four calls)."""
        from unittest import mock

        import scan

        fake, calls = self._recording_run(head_rc=0)
        with mock.patch.object(scan, "_run", side_effect=fake):
            errs = scan._check_snapshot_self_consistency(
                Path("/x"), self.HEALTHY_GIT, self.TWO_TRACKS, self.CLAIMS_PARITY
            )
        self.assertEqual(errs, [])
        self.assertEqual(
            calls,
            [["git", "merge-base", "--is-ancestor", "origin/master", "HEAD"]],
            "one head probe for the whole remote, no probe per track",
        )

    def test_head_probe_targets_the_enforced_remote_not_a_hardcoded_origin(self):
        """The twin of test_detection_uses_enforced_set_not_hardcoded_origin: the
        shortcut must consult the SAME remote the verdict was computed over, or a repo
        whose remote is `upstream` is cleared on a probe of a ref nobody uses."""
        from unittest import mock

        import scan

        sync = {
            "multi_remote": {
                "overall_parity": True,
                "enforced_remotes_resolved": ["upstream"],
            },
            "current_branch": {"reason": None},
        }
        fake, calls = self._recording_run(head_rc=0)
        with mock.patch.object(scan, "_run", side_effect=fake):
            errs = scan._check_snapshot_self_consistency(
                Path("/x"), self.HEALTHY_GIT, self.TWO_TRACKS, sync
            )
        self.assertEqual(errs, [])
        self.assertEqual(calls, [["git", "merge-base", "--is-ancestor", "upstream/master", "HEAD"]])

    def test_failed_head_probe_keeps_the_per_track_path(self):
        """git itself failing on the head probe (a <remote>/<branch> that is missing or
        cannot be read) proves nothing: the two probes per track must still run."""
        from unittest import mock

        import scan

        fake, calls = self._recording_run(head_rc=128)
        with mock.patch.object(scan, "_run", side_effect=fake):
            errs = scan._check_snapshot_self_consistency(
                Path("/x"), self.HEALTHY_GIT, self.TWO_TRACKS, self.CLAIMS_PARITY
            )
        self.assertEqual([e["kind"] for e in errs], ["snapshot_self_contradiction"])
        self.assertEqual(sorted(t["track_id"] for t in errs[0]["tracks"]), ["t-1", "t-2"])
        self.assertEqual(calls[0][:4], ["git", "merge-base", "--is-ancestor", "origin/master"])
        self.assertEqual(len([c for c in calls if c[:3] == ["git", "log", "-1"]]), 2)

    def test_unreachable_head_keeps_the_inconclusive_reporting(self):
        from unittest import mock

        import scan

        fake, calls = self._recording_run(head_rc=1, log_rc=1)
        with mock.patch.object(scan, "_run", side_effect=fake):
            errs = scan._check_snapshot_self_consistency(
                Path("/x"), self.HEALTHY_GIT, self.TWO_TRACKS, self.CLAIMS_PARITY
            )
        self.assertEqual([e["kind"] for e in errs], ["snapshot_consistency_inconclusive"])
        self.assertEqual(len(errs[0]["tracks"]), 2)

    def test_remotes_are_judged_one_by_one(self):
        """origin's head is reachable, upstream's is not: only upstream's tracks take
        the per-track path."""
        from unittest import mock

        import scan

        calls: list = []

        def fake(cmd, cwd, timeout=5):
            calls.append(list(cmd))
            if cmd[:3] == ["git", "log", "-1"]:
                return (0, "deadbee0\n", "")
            if cmd[:2] == ["git", "merge-base"]:
                return (0 if cmd[3] == "origin/master" else 1, "", "")
            return (1, "", "unmocked")

        sync = {
            "multi_remote": {
                "overall_parity": True,
                "enforced_remotes_resolved": ["origin", "upstream"],
            },
            "current_branch": {"reason": None},
        }
        with mock.patch.object(scan, "_run", side_effect=fake):
            errs = scan._check_snapshot_self_consistency(
                Path("/x"), self.HEALTHY_GIT, self.TWO_TRACKS, sync
            )
        self.assertEqual([e["kind"] for e in errs], ["snapshot_self_contradiction"])
        self.assertEqual(sorted(t["remote"] for t in errs[0]["tracks"]),
                         ["upstream", "upstream"])
        probed = [c[4] for c in calls if c[:3] == ["git", "log", "-1"]]
        self.assertEqual(sorted(probed), ["upstream/master", "upstream/master"],
                         "origin's tracks must not be probed file by file")


class TestHeadReachableEndToEnd(unittest.TestCase):
    """The short-circuit against real git: a remote branch HEAD contains is cleared with
    one subprocess; a remote one commit ahead of HEAD is reported per track as before."""

    CLAIMS_PARITY = {
        "multi_remote": {"overall_parity": True, "enforced_remotes_resolved": ["origin"]},
        "current_branch": {"reason": None},
    }
    GIT = {"current_branch": "master", "detached_head": False}
    TRACKS = {
        "tracks": [
            {"track_id": "t-1", "filename": "2026-07-19-x.md",
             "rel_path": "2026-07-19-x.md", "branch": "master"},
            {"track_id": "t-2", "filename": "2026-07-19-y.md",
             "rel_path": "2026-07-19-y.md", "branch": "master"},
        ]
    }

    def _repo(self, repo: Path) -> None:
        from _helpers import run_git

        (repo / "docs" / "handoff").mkdir(parents=True)
        for name in ("2026-07-19-x.md", "2026-07-19-y.md"):
            (repo / "docs" / "handoff" / name).write_text("# handoff\n", encoding="utf-8")
        run_git(repo, "add", "-A")
        run_git(repo, "commit", "-q", "-m", "handoffs")
        run_git(repo, "update-ref", "refs/remotes/origin/master", "HEAD")

    def test_remote_head_contained_in_head_is_cleared_with_one_call(self):
        from unittest import mock

        import scan

        with tmp_repo() as repo:
            self._repo(repo)
            real_run = scan._run
            cmds: list = []

            def spy(cmd, cwd, timeout=5):
                cmds.append(list(cmd))
                return real_run(cmd, cwd, timeout=timeout)

            with mock.patch.object(scan, "_run", spy):
                errs = scan._check_snapshot_self_consistency(
                    repo, self.GIT, self.TRACKS, self.CLAIMS_PARITY
                )
            self.assertEqual(errs, [])
            self.assertEqual(len(cmds), 1, f"one head probe for the whole remote, got {cmds!r}")

    def test_remote_one_commit_ahead_is_reported_per_track(self):
        from _helpers import run_git

        import scan

        with tmp_repo() as repo:
            self._repo(repo)
            # The remote changes ONE handoff and moves ahead of HEAD.
            (repo / "docs" / "handoff" / "2026-07-19-x.md").write_text(
                "# changed on the remote\n", encoding="utf-8"
            )
            run_git(repo, "add", "-A")
            run_git(repo, "commit", "-q", "-m", "remote moves on")
            run_git(repo, "update-ref", "refs/remotes/origin/master", "HEAD")
            run_git(repo, "reset", "-q", "--hard", "HEAD~1")

            errs = scan._check_snapshot_self_consistency(
                repo, self.GIT, self.TRACKS, self.CLAIMS_PARITY
            )
            self.assertEqual([e["kind"] for e in errs], ["snapshot_self_contradiction"])
            self.assertEqual([t["track_id"] for t in errs[0]["tracks"]], ["t-1"],
                             "only the file whose commit HEAD lacks is an offender")


if __name__ == "__main__":
    unittest.main()
