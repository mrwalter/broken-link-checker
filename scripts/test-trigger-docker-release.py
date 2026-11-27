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

    def test_initial_404_retries_same_run_without_redispatch(self):
        api = Mock(side_effect=[
            {"state": "active"}, {"workflow_run_id": 123},
            release.GitHubError("GET", "/runs/123", 404),
            {"status": "completed", "conclusion": "success"},
        ])
        sleep = Mock()
        release.run(api=api, sleep=sleep, clock=lambda: 0)
        sleep.assert_called_once_with(15)
        self.assertEqual(sum(c.args[0] == "POST" for c in api.call_args_list), 1)
        self.assertEqual([c.args for c in api.call_args_list[2:]],
                         [("GET", "/runs/123"), ("GET", "/runs/123")])

    def test_persistent_404_fails_after_visibility_deadline(self):
        api = Mock(side_effect=[
            {"state": "active"}, {"workflow_run_id": 123},
            release.GitHubError("GET", "/runs/123", 404),
        ])
        with self.assertRaisesRegex(release.GitHubError, "404"):
            release.run(api=api, clock=Mock(side_effect=[0, 120, 120]))

    def test_authorization_errors_are_not_retried(self):
        for status in [401, 403]:
            with self.subTest(status=status):
                api = Mock(side_effect=[
                    {"state": "active"}, {"workflow_run_id": 123},
                    release.GitHubError("GET", "/runs/123", status),
                ])
                sleep = Mock()
                with self.assertRaises(release.GitHubError):
                    release.run(api=api, sleep=sleep)
                sleep.assert_not_called()

    def test_404_after_run_was_visible_is_not_retried(self):
        api = Mock(side_effect=[
            {"state": "active"}, {"workflow_run_id": 123},
            {"status": "in_progress"},
            release.GitHubError("GET", "/runs/123", 404),
        ])
        sleep = Mock()
        with self.assertRaises(release.GitHubError):
            release.run(api=api, sleep=sleep)
        sleep.assert_called_once_with(15)


if __name__ == "__main__":
    unittest.main()
