"""Batch read of handoff files — ``_prefetch_file_contents`` and how the collector uses it.

The batch (one ``git cat-file --batch`` per branch) may only save processes, never change a
result. Three properties make that claim checkable:

1. A content the batch delivers is what ``git show <ref>:<path>`` printed through ``_run`` —
   the same bytes AND the same decoding (CRLF, lone CR, invalid UTF-8, a text that itself
   looks like the batch framing).
2. A file the batch does not deliver is read by the per-file ``git show`` exactly as before,
   and the rows are the same with and without the batch.
3. Nothing the batch read outlives the branch it was read for — also when the scan of that
   branch raises.

RED on the pre-batch code: the tests that spy on ``_run_bytes`` / count the ``git show``
calls fail there because nothing is read in batch yet.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

# sys.path order is load-bearing (same hazard test_handoff_multibranch_path_fidelity.py
# documents): the state-scanner root goes to the FRONT so `lib` binds to the package that
# owns collision.py; scripts/ goes to the END.
_TESTS_DIR = Path(__file__).resolve().parent
_SS_ROOT = _TESTS_DIR.parent
if str(_SS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SS_ROOT))
_SCRIPTS_DIR = _SS_ROOT / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.append(str(_SCRIPTS_DIR))

from collectors import handoff_multibranch as hmb  # noqa: E402

# The FIXTURE's own git identity and config isolation. The code under test builds its own
# environment (``_noninteractive_git_env``), so whatever must hold for it is a property of
# the repository, not of this dict.
_GIT_ENV = {
    **os.environ,
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}


def _git(cwd: str, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=_GIT_ENV)


def _git_out(cwd: str, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=_GIT_ENV
    ).stdout.strip()


def _frontmatter(track_id: str) -> bytes:
    """A well-formed 5-field handoff frontmatter block, as the bytes stored in the repo."""
    return (
        "---\n"
        f"track-id: {track_id}\n"
        "owner-container: tester/c0ffee01\n"
        "phase: B.2\n"
        "status: active\n"
        "updated-at: 2026-05-09T10:00:00Z\n"
        "---\n\n# Aria — Session Handoff\n"
    ).encode("utf-8")


def _publish(tmp: str) -> str:
    """Commit the working tree, point ``refs/remotes/origin/<branch>`` at the tip, return the branch."""
    subprocess.run(["git", "add", "-A"], cwd=tmp, check=True, capture_output=True, env=_GIT_ENV)
    subprocess.run(["git", "commit", "-q", "-m", "handoffs"], cwd=tmp, check=True,
                   capture_output=True, env=_GIT_ENV)
    branch = _git_out(tmp, "rev-parse", "--abbrev-ref", "HEAD")
    _git(tmp, "update-ref", f"refs/remotes/origin/{branch}", _git_out(tmp, "rev-parse", "HEAD"))
    return branch


def _repo_with(tmp: str, files: dict[str, bytes]) -> tuple[Path, str, list[str]]:
    """A repo holding ``docs/handoff/<rel> = bytes`` for every entry, published to origin."""
    root = Path(tmp)
    _git(tmp, "init", "-q")
    for rel, data in files.items():
        target = root / "docs" / "handoff" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)   # bytes on purpose: text mode would rewrite LF into CRLF on Windows
    return root, _publish(tmp), sorted(files)


# Every awkward shape the batch framing has to survive. Values are the exact bytes of the blob.
_AWKWARD: dict[str, bytes] = {
    "top.md": _frontmatter("top"),
    "archive/nested.md": _frontmatter("nested"),
    "2026-测试-交接.md": _frontmatter("cjk"),
    "crlf.md": b"---\r\ntrack-id: crlf\r\nline\r\n",
    "lone-cr.md": b"---\rtrack-id: lone-cr\r",
    "invalid-utf8.md": b"---\ntrack-id: invalid \xff\xfe end\n",
    "empty.md": b"",
    "no-trailing-newline.md": b"---\ntrack-id: no-newline",
    "looks-framed.md": (
        b"---\n"
        b"track-id: framed\n"
        b"deadbeef blob 5\nhello\n"          # a text that reads like the batch framing itself
        b"0123456789 blob 3\nabc\n"
        b"tail"
    ),
}


class TestBatchDeliversWhatGitShowPrints(unittest.TestCase):
    """Property 1 — the batch's content IS the per-file ``git show`` content."""

    def test_every_file_equals_the_per_file_git_show(self):
        with TemporaryDirectory() as tmp:
            root, branch, rels = _repo_with(tmp, _AWKWARD)
            got = hmb._prefetch_file_contents(root, branch, rels)
            self.assertEqual(sorted(got), rels, "every file must be delivered")
            for rel in rels:
                ref = f"origin/{branch}:docs/handoff/{rel}"
                rc, expected, _ = hmb._run(["git", "show", ref], cwd=root, timeout=5)
                self.assertEqual(rc, 0, f"git show {ref} must succeed")
                self.assertEqual(got[rel], expected, f"content differs for {rel!r}")

    def test_invalid_utf8_survives_as_replacement_characters_like_run(self):
        with TemporaryDirectory() as tmp:
            root, branch, _ = _repo_with(tmp, {"x.md": b"a \xff\xfe b\n"})
            got = hmb._prefetch_file_contents(root, branch, ["x.md"])
            # _run decodes with errors="replace": one U+FFFD per invalid byte, "b" intact.
            self.assertEqual(got["x.md"], "a \ufffd\ufffd b\n")

    def test_crlf_and_lone_cr_become_lf_like_run(self):
        with TemporaryDirectory() as tmp:
            root, branch, _ = _repo_with(tmp, {"x.md": b"a\r\nb\rc\r\n"})
            got = hmb._prefetch_file_contents(root, branch, ["x.md"])
            self.assertEqual(got["x.md"], "a\nb\nc\n")


class TestBatchRequest(unittest.TestCase):
    def test_empty_request_starts_no_process(self):
        with mock.patch.object(hmb, "_run_bytes") as rb:
            self.assertEqual(hmb._prefetch_file_contents(Path("/x"), "b", []), {})
        self.assertEqual(rb.call_count, 0)

    def test_one_cat_file_batch_with_the_requests_on_stdin_in_order(self):
        seen = {}

        def fake(cmd, cwd=None, timeout=5, *, input_bytes=None):
            seen.update(cmd=list(cmd), cwd=cwd, timeout=timeout, input=input_bytes)
            return (0, b"")

        with mock.patch.object(hmb, "_run_bytes", side_effect=fake):
            hmb._prefetch_file_contents(Path("/repo"), "feature/x", ["b.md", "a/c.md"])
        self.assertEqual(seen["cmd"], ["git", "cat-file", "--batch"])
        self.assertEqual(seen["cwd"], Path("/repo"))
        self.assertEqual(seen["input"], b"origin/feature/x:docs/handoff/b.md\n"
                                         b"origin/feature/x:docs/handoff/a/c.md\n")


class TestBatchAnswerParsing(unittest.TestCase):
    """Property 2's first half — what the batch does NOT deliver. Whatever is off is simply
    absent, so the file is read on its own afterwards."""

    def _parse(self, out: bytes, rels: list[str], rc: int = 0) -> dict[str, str]:
        with mock.patch.object(hmb, "_run_bytes", return_value=(rc, out)):
            return hmb._prefetch_file_contents(Path("/x"), "b", rels)

    def test_missing_object_and_non_blob_entry_are_absent_and_parsing_goes_on(self):
        out = b"o1 missing\n" b"o2 tree 4\nabcd\n" b"o3 blob 5\nhello\n"
        self.assertEqual(self._parse(out, ["a", "b", "c"]), {"c": "hello"})

    def test_content_cut_short_stops_trusting_everything_after_it(self):
        out = b"o1 blob 5\nhello\n" b"o2 blob 9\nshort"   # second object ends early
        self.assertEqual(self._parse(out, ["a", "b", "c"]), {"a": "hello"})

    def test_wrong_terminator_is_rejected(self):
        out = b"o1 blob 5\nhelloXo2 blob 1\nz\n"
        self.assertEqual(self._parse(out, ["a", "b"]), {})

    def test_garbage_header_is_rejected(self):
        self.assertEqual(self._parse(b"nonsense\n", ["a"]), {})
        self.assertEqual(self._parse(b"o blob x\nabc\n", ["a"]), {})

    def test_failed_batch_delivers_nothing(self):
        for rc in (1, 124, 127, 128):
            self.assertEqual(self._parse(b"o blob 5\nhello\n", ["a"], rc=rc), {},
                             f"rc={rc}: a failed batch must not hand out partial content")

    def test_a_line_inside_a_file_cannot_pose_as_the_next_header(self):
        # The framing of file 1 is intact, so file 1 is trusted; file 2's own framing
        # decides file 2 — text that merely looks like a header inside file 1 is content.
        first = b"line\nfake blob 5\nhello\n"
        out = b"o1 blob %d\n" % len(first) + first + b"\n" + b"o2 blob 3\nabc\n"
        self.assertEqual(self._parse(out, ["one", "two"]),
                         {"one": "line\nfake blob 5\nhello\n", "two": "abc"})


class TestANameWithALineBreakStaysOutOfTheBatch(unittest.TestCase):
    """The request is ONE LINE per file. A name holding a line break would go in as two
    requests and git would answer twice; the answers are matched to the files in request
    order, so every file after it would be handed another file's content. Such a name is not
    asked for: absent from the batch result, it is read on its own, as before the batch
    existed. (`_run` decodes a CR in a name as a line break, hence both spellings here.)
    RED on the first batch implementation: `c.md` came back carrying `b.md`'s frontmatter
    while the error list stayed the same as without the batch."""

    def test_such_a_name_is_left_out_of_the_request_and_of_the_result(self):
        seen = {}

        def fake(cmd, cwd=None, timeout=5, *, input_bytes=None):
            seen["input"] = input_bytes
            return (0, b"o1 blob 5\nhello\n")

        with mock.patch.object(hmb, "_run_bytes", side_effect=fake):
            got = hmb._prefetch_file_contents(
                Path("/repo"), "b", ["a\nb.md", "c.md", "d\re.md", "f.md"]
            )
        # One line per ASKED file — the two line-broken names are not in it.
        self.assertEqual(seen["input"], b"origin/b:docs/handoff/c.md\n"
                                         b"origin/b:docs/handoff/f.md\n")
        # The one answer belongs to the first ASKED name, not to the first name given.
        self.assertEqual(got, {"c.md": "hello"})

    def test_nothing_is_asked_when_every_name_breaks_the_request(self):
        with mock.patch.object(hmb, "_run_bytes") as rb:
            got = hmb._prefetch_file_contents(Path("/x"), "b", ["a\nb.md", "c\rd.md"])
        self.assertEqual(got, {})
        self.assertEqual(rb.call_count, 0)

    @staticmethod
    def _repo_with_a_cr_in_a_name(tmp: str) -> Path:
        """`a<CR>b.md`, `b.md`, `c.md` on origin/<branch>, three different frontmatters.
        Built with git's plumbing (`mktree`): a tree can hold the first name, a working
        tree on Windows cannot."""

        def git_bytes(*args: str, data: bytes = b"") -> str:
            return subprocess.run(["git", *args], cwd=tmp, check=True, capture_output=True,
                                  input=data, env=_GIT_ENV).stdout.decode().strip()

        _git(tmp, "init", "-q")
        branch = _git_out(tmp, "symbolic-ref", "--short", "HEAD")   # the not-yet-born branch
        shas = [git_bytes("hash-object", "-w", "--stdin", data=_frontmatter(t))
                for t in ("track-a", "track-b", "track-c")]
        entries = b"".join(
            b"100644 blob %s\t%s\n" % (sha.encode(), name)
            for sha, name in zip(shas, (b"a\rb.md", b"b.md", b"c.md"))
        )
        hand = git_bytes("mktree", data=entries)
        docs = git_bytes("mktree", data=b"040000 tree %s\thandoff\n" % hand.encode())
        top = git_bytes("mktree", data=b"040000 tree %s\tdocs\n" % docs.encode())
        commit = git_bytes("commit-tree", top, "-m", "handoffs")
        _git(tmp, "update-ref", f"refs/remotes/origin/{branch}", commit)
        return Path(tmp)

    def test_a_cr_in_a_name_changes_no_row(self):
        with TemporaryDirectory() as tmp:
            root = self._repo_with_a_cr_in_a_name(tmp)
            batched = hmb.collect_handoff_multibranch(root)
            with mock.patch.object(hmb, "_run_bytes", return_value=(128, b"")):
                alone = hmb.collect_handoff_multibranch(root)
            rows = {t["filename"]: t["track_id"] for t in batched.data["tracks"]}
            self.assertEqual(rows, {"b.md": "track-b", "c.md": "track-c"},
                             "every file must carry its own frontmatter")
            self.assertEqual(batched.data, alone.data)
            self.assertEqual(batched.errors, alone.errors)
            self.assertEqual(len(batched.errors), 1,
                             "the CR-named file is still unreadable, as without the batch")


class TestCollectorReadsInBatch(unittest.TestCase):
    """Property 2's second half and property 3 — how the collector uses the batch."""

    _FILES: dict[str, bytes] = {
        "a.md": _frontmatter("track-a"),
        "b.md": _frontmatter("track-b"),
        "archive/c.md": _frontmatter("track-c"),
    }

    def _repo(self, tmp: str) -> tuple[Path, str]:
        root, branch, _ = _repo_with(tmp, self._FILES)
        return root, branch

    def test_no_file_is_read_on_its_own_when_the_batch_delivers_everything(self):
        with TemporaryDirectory() as tmp:
            root, branch = self._repo(tmp)
            cmds: list[list[str]] = []
            real_run = hmb._run

            def spy(cmd, cwd=None, timeout=5):
                cmds.append(list(cmd))
                return real_run(cmd, cwd, timeout=timeout)

            with mock.patch.object(hmb, "_run", spy), \
                    mock.patch.object(hmb, "_run_bytes", wraps=hmb._run_bytes) as rb:
                r = hmb.collect_handoff_multibranch(root)

            self.assertEqual([c for c in cmds if c[:2] == ["git", "show"]], [],
                             "no per-file git show while the batch delivers every file")
            self.assertEqual(rb.call_count, 1, "one batch for the one branch")
            self.assertEqual(len(r.data["tracks"]), 3)
            self.assertFalse(any(t["legacy"] for t in r.data["tracks"]))

    def test_rows_are_the_same_with_and_without_the_batch(self):
        with TemporaryDirectory() as tmp:
            root, _ = self._repo(tmp)
            batched = hmb.collect_handoff_multibranch(root)
            with mock.patch.object(hmb, "_run_bytes", return_value=(128, b"")):
                alone = hmb.collect_handoff_multibranch(root)
            self.assertEqual(len(alone.data["tracks"]), 3)
            self.assertEqual(batched.data, alone.data)
            self.assertEqual(batched.errors, alone.errors)

    def test_a_file_the_batch_did_not_deliver_is_read_on_its_own(self):
        with TemporaryDirectory() as tmp:
            root, branch = self._repo(tmp)
            whole = hmb.collect_handoff_multibranch(root)
            real_prefetch = hmb._prefetch_file_contents

            def dropping(project_root, b, rels):
                got = real_prefetch(project_root, b, rels)
                del got["b.md"]
                return got

            cmds: list[list[str]] = []
            real_run = hmb._run

            def spy(cmd, cwd=None, timeout=5):
                cmds.append(list(cmd))
                return real_run(cmd, cwd, timeout=timeout)

            with mock.patch.object(hmb, "_prefetch_file_contents", dropping), \
                    mock.patch.object(hmb, "_run", spy):
                r = hmb.collect_handoff_multibranch(root)

            self.assertEqual([c for c in cmds if c[:2] == ["git", "show"]],
                             [["git", "show", f"origin/{branch}:docs/handoff/b.md"]])
            self.assertEqual(r.data, whole.data, "the row read alone must be the same row")

    def test_an_unreadable_file_is_still_counted_never_faked(self):
        """SC-5 of the path-fidelity suite, through the batch: replacing the per-file entry
        point still decides one file's fate — the batch answers only for the others."""
        with TemporaryDirectory() as tmp:
            root, _ = self._repo(tmp)
            real_read = hmb._read_file_content

            def one_unreadable(project_root, b, filename):
                if filename == "b.md":
                    return None, "git show failed (injected)"
                return real_read(project_root, b, filename)

            with mock.patch.object(hmb, "_read_file_content", one_unreadable):
                r = hmb.collect_handoff_multibranch(root)
            names = sorted(t["filename"] for t in r.data["tracks"])
            self.assertEqual(names, ["a.md", "c.md"])
            self.assertEqual(r.data["unreadable_count"], 1)
            self.assertEqual(
                [e["error"] for e in r.errors].count("handoff_multibranch_git_show_failed"), 1)

    def test_the_cache_is_empty_outside_the_scan_and_after_an_exception(self):
        with TemporaryDirectory() as tmp:
            root, _ = self._repo(tmp)
            hmb.collect_handoff_multibranch(root)
            self.assertEqual((hmb._PREFETCHED, hmb._COMMIT_DATES), ({}, {}))

            with mock.patch.object(hmb, "parse_handoff_frontmatter",
                                   side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError):
                    hmb.collect_handoff_multibranch(root)
            self.assertEqual((hmb._PREFETCHED, hmb._COMMIT_DATES), ({}, {}),
                             "a failed scan must not leave this branch's contents or dates behind")

    def test_a_later_branch_is_never_answered_from_an_earlier_one(self):
        """Same file name on two branches, different content: each row must carry its own."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(tmp, "init", "-q")
            (root / "docs" / "handoff").mkdir(parents=True)
            (root / "docs" / "handoff" / "same.md").write_bytes(_frontmatter("on-master"))
            _publish(tmp)
            master_tip = _git_out(tmp, "rev-parse", "HEAD")
            _git(tmp, "checkout", "-q", "-b", "feature")
            (root / "docs" / "handoff" / "same.md").write_bytes(_frontmatter("on-feature"))
            _publish(tmp)   # HEAD is feature now: publishes refs/remotes/origin/feature
            _git(tmp, "update-ref", "refs/remotes/origin/master", master_tip)

            r = hmb.collect_handoff_multibranch(root)
            by_branch = {t["branch"]: t["track_id"] for t in r.data["tracks"]}
            self.assertEqual(by_branch, {"master": "on-master", "feature": "on-feature"})


def _git_dated(cwd: str, *args: str, date: "str | None" = None, check: bool = True) -> subprocess.CompletedProcess:
    """git with the fixture's identity and, when given, BOTH commit dates pinned."""
    env = dict(_GIT_ENV)
    env["GIT_MERGE_AUTOEDIT"] = "no"
    if date is not None:
        env["GIT_AUTHOR_DATE"] = date
        env["GIT_COMMITTER_DATE"] = date
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True,
                          text=True, env=env)


def _commit_dated(cwd: str, message: str, date: str) -> None:
    _git_dated(cwd, "add", "-A")
    _git_dated(cwd, "commit", "-q", "-m", message, date=date)


def _per_file_date(cwd: str, ref: str, rel: str) -> str:
    """The query itself, verbatim: the date git gives for ONE file on ONE ref."""
    return _git_dated(cwd, "log", "-1", "--format=%aI", ref, "--", f"docs/handoff/{rel}").stdout.strip()


class TestLegacyDatesAreThePerFileQuery(unittest.TestCase):
    """A legacy row's date comes from one `git log -1 -- <path>` per file — now run in
    parallel, never from a directory-wide query."""

    def test_a_date_is_what_the_one_by_one_query_returns(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {f"old-{i}.md": b"# no frontmatter\n" for i in range(12)}
            _repo_with(tmp, dict(files, **{"new.md": _frontmatter("track-new")}))
            r = hmb.collect_handoff_multibranch(root)
            rows = {t["filename"]: t for t in r.data["tracks"]}
            self.assertEqual(r.data["legacy_count"], 12)
            for name in files:
                self.assertTrue(rows[name]["legacy"])
                self.assertEqual(rows[name]["updated_at"], _per_file_date(tmp, "origin/master", name))

    def test_one_worker_and_eight_workers_give_the_same_dates(self):
        with TemporaryDirectory() as tmp:
            root, _, _ = _repo_with(tmp, {f"old-{i}.md": b"# no frontmatter\n" for i in range(12)})
            runs = []
            for workers in (1, 8):
                with mock.patch.object(hmb, "_COMMIT_DATE_WORKERS", workers):
                    runs.append(hmb.collect_handoff_multibranch(root).data)
            self.assertEqual(runs[0], runs[1])

    def test_a_date_outside_the_table_is_queried_on_its_own(self):
        with TemporaryDirectory() as tmp:
            root, _, _ = _repo_with(tmp, {"old.md": b"# no frontmatter\n"})
            self.assertEqual(hmb._COMMIT_DATES, {})
            got = hmb._get_file_commit_date(root, "master", "old.md")
            self.assertEqual(got, _per_file_date(tmp, "origin/master", "old.md"))

    def test_a_merge_that_kept_the_file_from_one_parent(self):
        """Why one query per file. feature changes `legacy.md` (v1), main changes it
        too (v2), and the merge keeps main's v2 while also rewriting a neighbour.
        For `legacy.md` the per-file walk finds the merge TREESAME to main's parent
        and follows only that side: the last commit that touched the file is main's.
        A directory-wide `git log --name-only` shows the merge (it changed the
        neighbour against main) and then walks BOTH sides — and feature's change
        carries the later date, so that walk lists `legacy.md` under feature's
        commit first. The collector must give the per-file answer."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            hand = root / "docs" / "handoff"
            hand.mkdir(parents=True)
            (hand / "legacy.md").write_bytes(b"# v0\n")
            (hand / "neighbour.md").write_bytes(b"a\n")
            _git(tmp, "init", "-q")
            main = _git_out(tmp, "symbolic-ref", "--short", "HEAD")   # the not-yet-born branch
            _commit_dated(tmp, "base", "2026-01-01T00:00:00Z")

            _git(tmp, "checkout", "-q", "-b", "feature")
            (hand / "legacy.md").write_bytes(b"# v1\n")
            _commit_dated(tmp, "feature changes legacy", "2026-03-01T00:00:00Z")

            _git(tmp, "checkout", "-q", main)
            (hand / "legacy.md").write_bytes(b"# v2\n")
            _commit_dated(tmp, "main changes legacy too", "2026-02-01T00:00:00Z")

            # Conflicts on legacy.md. The resolution keeps main's v2 and rewrites the
            # neighbour, so at directory level the merge differs from BOTH parents.
            _git_dated(tmp, "merge", "--no-edit", "feature", check=False)
            self.assertTrue((root / ".git" / "MERGE_HEAD").exists(), "the merge must conflict")
            (hand / "legacy.md").write_bytes(b"# v2\n")
            (hand / "neighbour.md").write_bytes(b"a2\n")
            _commit_dated(tmp, "merge feature: legacy stays v2, neighbour rewritten",
                          "2026-04-01T00:00:00Z")
            _git(tmp, "update-ref", f"refs/remotes/origin/{main}", "HEAD")

            per_file = _per_file_date(tmp, f"origin/{main}", "legacy.md")
            feature_side = _per_file_date(tmp, "feature", "legacy.md")
            self.assertNotEqual(per_file, feature_side,
                                "the fixture must let the two sides disagree, or it proves nothing")

            rows = {t["filename"]: t for t in hmb.collect_handoff_multibranch(root).data["tracks"]}
            self.assertTrue(rows["legacy.md"]["legacy"])
            self.assertEqual(rows["legacy.md"]["updated_at"], per_file)

            # The shortcut this design rejects, shown: the first commit a directory-wide
            # walk lists `legacy.md` under is NOT the commit the per-file query names.
            walk = _git_dated(tmp, "log", "--format=%H", "--name-only", f"origin/{main}",
                              "--", "docs/handoff").stdout.splitlines()
            first_named = None
            head = None
            for line in walk:
                if len(line) == 40 and all(c in "0123456789abcdef" for c in line):
                    head = line
                elif line == "docs/handoff/legacy.md" and head:
                    first_named = head
                    break
            self.assertIsNotNone(first_named)
            walk_date = _git_dated(tmp, "log", "-1", "--format=%aI", first_named).stdout.strip()
            self.assertNotEqual(walk_date, per_file,
                                "a directory-wide walk names a different commit for this file")

if __name__ == "__main__":
    unittest.main()
