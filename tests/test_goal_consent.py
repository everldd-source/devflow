"""Exercise only synthetic decisions in disposable personal configuration domains."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/dev/skills/dev/scripts/goal_consent.py"


class ConsentTest(unittest.TestCase):
    def setUp(self):
        output = ROOT / "build/tests"
        output.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=output)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "profile"
        self.home.mkdir()
        self.record = self.home / "devflow/goal-consent.json"
        self.other = self.root / "another-project"
        self.other.mkdir()

    def call(self, *args, cwd=None, home=None):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *args],
            env=dict(os.environ, CODEX_HOME=str(home or self.home)),
            cwd=cwd or self.root, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.stderr, "")
        reply = json.loads(result.stdout)
        self.assertEqual(result.returncode, int(reply["status"] in ("unavailable", "invalid")))
        return reply

    def test_persist_across_projects_and_revoke(self):
        self.assertEqual(self.call("status")["status"], "absent")
        self.assertFalse(self.record.parent.exists())
        receipt = str(uuid4())
        saved = self.call("grant", "absent", receipt)
        self.assertEqual((saved["status"], saved["generation"], saved["receipt"]),
                         ("active", 1, receipt))
        self.assertEqual(self.call("status", cwd=self.other), saved)
        revoked = self.call("revoke", saved["revision"], str(uuid4()))
        self.assertEqual((revoked["status"], revoked["generation"]), ("revoked", 2))
        for revision, decision in [("absent", str(uuid4())), (saved["revision"], str(uuid4())),
                                   (revoked["revision"], receipt)]:
            self.assertEqual(self.call("grant", revision, decision)["status"], "unavailable")
        self.assertEqual(self.call("status", cwd=self.other), revoked)
        renewed = self.call("grant", revoked["revision"], str(uuid4()))
        self.assertEqual((renewed["status"], renewed["generation"]), ("active", 3))

    def test_copy_to_other_domain_is_invalid(self):
        self.call("grant", "absent", str(uuid4()))
        home = self.root / "different-profile"
        copied = home / "devflow/goal-consent.json"
        copied.parent.mkdir(parents=True)
        copied.write_bytes(self.record.read_bytes())
        self.assertEqual(self.call("status", home=home)["status"], "invalid")

    def test_missing_home_is_not_created(self):
        missing = self.root / "missing/profile"
        for args in [("status",), ("grant", "absent", str(uuid4()))]:
            self.assertEqual(self.call(*args, home=missing)["reason"], "home_unavailable")
        self.assertFalse(missing.parent.exists())

    def test_damage_and_explicit_revoke(self):
        saved = self.call("grant", "absent", str(uuid4()))
        raw = self.record.read_bytes()
        for bad in [raw.replace(b"active", b"revoked"), raw[:20], b"{}", b"\xff"]:
            self.record.write_bytes(bad)
            state = self.call("status")
            self.assertEqual(state["status"], "invalid")
            self.assertEqual(self.call("grant", state["revision"], str(uuid4()))["status"],
                             "unavailable")
            self.assertEqual(self.record.read_bytes(), bad)
        self.assertEqual(self.call("revoke", saved["revision"], str(uuid4()))["reason"],
                         "revision_conflict")
        revoked = self.call("revoke", state["revision"], str(uuid4()))
        self.assertEqual(revoked["status"], "revoked")
        self.assertEqual(revoked["recoveredFrom"], state["revision"])
        self.assertEqual(self.call("status"), revoked)

    def test_damaged_history_only_blocks_replays(self):
        first, second = str(uuid4()), str(uuid4())
        saved = self.call("grant", "absent", first.upper())
        self.assertEqual(saved["receipt"], first)
        self.call("grant", saved["revision"], second)
        raw = self.record.read_bytes().replace(first.encode(), first.upper().encode())
        self.record.write_bytes(raw.replace(b'"riskVersion":"1"', b'"riskVersion":"2"'))
        invalid = self.call("status")
        self.assertEqual(invalid["status"], "invalid")
        self.assertEqual(self.call("revoke", invalid["revision"], first)["reason"],
                         "reused_receipt")
        revoked = self.call("revoke", invalid["revision"], str(uuid4()))
        self.assertEqual((revoked["status"], revoked["generation"]), ("revoked", 3))
        for receipt in [first, second.upper()]:
            self.assertEqual(self.call("grant", revoked["revision"], receipt)["reason"],
                             "reused_receipt")
        renewed = self.call("grant", revoked["revision"], str(uuid4()))
        self.assertEqual(renewed["recoveredFrom"], invalid["revision"])
        self.assertEqual(renewed["generation"], 4)

    def test_concurrent_compare_and_replace(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda action: self.call(action, "absent", str(uuid4())),
                                    ("grant", "revoke")))
        current = self.call("status")
        self.assertEqual(current["generation"], 1)
        self.assertIn(current, replies)
        self.assertEqual(sum(r["status"] == "unavailable" for r in replies), 1)

    def test_invalid_receipt_and_interrupted_writer(self):
        self.assertEqual(self.call("grant", "absent", "example")["reason"], "invalid_receipt")
        self.assertFalse(self.record.parent.exists())
        saved = self.call("grant", "absent", str(uuid4()))
        lock = self.record.with_suffix(".lock")
        lock.mkdir()
        self.assertEqual(self.call("status")["reason"], "locked")
        self.assertEqual(self.call("revoke", saved["revision"], str(uuid4()))["reason"], "locked")
        self.assertTrue(lock.exists())

    def check_redirect_rejected(self):
        self.assertEqual(self.call("status")["status"], "unavailable")
        self.assertEqual(self.call("revoke", "absent", str(uuid4()))["status"], "unavailable")

    def test_hardlinked_record_is_rejected(self):
        self.record.parent.mkdir(parents=True)
        target = self.other / "sentinel"
        target.write_bytes(b"untouched")
        os.link(target, self.record)
        self.check_redirect_rejected()
        self.assertEqual(target.read_bytes(), b"untouched")
        self.assertTrue(os.path.samefile(target, self.record))

    def test_redirected_directory_and_record_are_rejected(self):
        try:
            self.record.parent.symlink_to(self.other, target_is_directory=True)
        except OSError as error:
            if getattr(error, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise
        self.check_redirect_rejected()
        self.assertFalse((self.other / self.record.name).exists())
        self.record.parent.unlink()
        self.record.parent.mkdir()
        self.record.symlink_to(self.other / "missing")
        self.check_redirect_rejected()
        self.assertTrue(self.record.is_symlink())


if __name__ == "__main__":
    unittest.main()
