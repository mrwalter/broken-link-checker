"""Offline tests: no tokens or GitHub writes are used."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location(
    "release", Path(__file__).with_name("trigger-docker-release.py")
)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseTests(unittest.TestCase):
    def test_active_dispatches_and_tracks_exact_run(self):
        api = Mock(side_effect=[
            {"state": "active"}, {"workflow_run_id": 123},
            {"status": "in_progress"},
            {"status": "completed", "conclusion": "success"},
        ])
        release.run(api=api, sleep=Mock())
        self.assertEqual(api.call_args_list[1].args,
                         ("POST", release.WORKFLOW + "/dispatches", {"ref": "main"}))
        self.assertEqual(api.call_args_list[-1].args, ("GET", "/runs/123"))
        self.assertFalse(any(call.args[0] == "PUT" for call in api.call_args_list))

    def test_inactivity_is_reenabled(self):
        api = Mock(side_effect=[
            {"state": "disabled_inactivity"}, None, {"workflow_run_id": 123},
            {"status": "completed", "conclusion": "success"},
        ])
        release.run(api=api)
        self.assertEqual(api.call_args_list[1].args,
                         ("PUT", release.WORKFLOW + "/enable"))

    def test_manual_disable_is_preserved(self):
        api = Mock(return_value={"state": "disabled_manually"})
        with self.assertRaisesRegex(RuntimeError, "refusing"):
            release.run(api=api)
        self.assertEqual(api.call_count, 1)

    def test_release_failure_fails_jenkins(self):
        api = Mock(side_effect=[
            {"state": "active"}, {"workflow_run_id": 123},
            {"status": "completed", "conclusion": "failure"},
        ])
        with self.assertRaisesRegex(RuntimeError, "failure"):
            release.run(api=api)

    def test_missing_run_id_does_not_guess_or_redispatch(self):
        api = Mock(side_effect=[{"state": "active"}, None])
        with self.assertRaisesRegex(RuntimeError, "run ID"):
            release.run(api=api)
        self.assertEqual(api.call_count, 2)

    def test_timeout(self):
        api = Mock(side_effect=[{"state": "active"}, {"workflow_run_id": 123}])
        with self.assertRaisesRegex(RuntimeError, "Timed out"):
            release.run(api=api, clock=Mock(side_effect=[0, 2401]))


if __name__ == "__main__":
    unittest.main()
