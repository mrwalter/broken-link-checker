#!/usr/bin/env python3
"""Start and monitor this repository's Docker release from Jenkins."""
import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "https://api.github.com/repos/mrwalter/broken-link-checker/actions"
WORKFLOW = "/workflows/docker.yml"


class GitHubError(RuntimeError):
    def __init__(self, method, path, status):
        self.status = status
        super().__init__(f"GitHub {method} {path}: HTTP {status}")


def github(method, path, body=None):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("Bind the Jenkins secret-text credential to GITHUB_TOKEN.")
    request = Request(
        BASE + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "User-Agent": "broken-link-checker-jenkins",
            "X-GitHub-Api-Version": "2026-03-10",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            data = response.read()
            return json.loads(data) if data else None
    except HTTPError as error:
        # Never include request headers or the token in error output.
        raise GitHubError(method, path, error.code) from None
    except URLError:
        raise RuntimeError("Could not reach GitHub; check network connectivity.") from None


def run(api=github, sleep=time.sleep, clock=time.monotonic, timeout=2400):
    state = api("GET", WORKFLOW)["state"]
    if state == "disabled_inactivity":
        print("Re-enabling workflow disabled for inactivity.", flush=True)
        api("PUT", WORKFLOW + "/enable")
    elif state != "active":
        raise RuntimeError(f"Workflow state is {state}; refusing to override it.")

    # Do not retry dispatch: an ambiguous network failure could create two releases.
    result = api("POST", WORKFLOW + "/dispatches", {"ref": "main"})
    run_id = result.get("workflow_run_id") if isinstance(result, dict) else None
    if not isinstance(run_id, int) or isinstance(run_id, bool):
        raise RuntimeError("Dispatch did not return a run ID; inspect GitHub Actions before retrying.")
    print(f"Watching https://github.com/mrwalter/broken-link-checker/actions/runs/{run_id}", flush=True)
    deadline = clock() + timeout
    visibility_deadline = deadline - timeout + 120
    previous = None
    while clock() < deadline:
        try:
            result = api("GET", f"/runs/{run_id}")
        except GitHubError as error:
            # Dispatch may return before the run is visible to the status API.
            # Retry only this GET, never the dispatch or authentication errors.
            if error.status != 404 or previous is not None or clock() >= visibility_deadline:
                raise
            print("Waiting for the dispatched run to become visible in GitHub...", flush=True)
            sleep(15)
            continue
        status = result["status"]
        if status != previous:
            print(f"GitHub run: {status}", flush=True)
            previous = status
        if status == "completed":
            if result["conclusion"] != "success":
                raise RuntimeError(f"Docker release finished: {result['conclusion']}")
            print("Docker release succeeded; the tested image was published.", flush=True)
            return
        sleep(15)
    raise RuntimeError("Timed out waiting for GitHub. The remote run may still be running.")


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, KeyError, ValueError, TimeoutError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
