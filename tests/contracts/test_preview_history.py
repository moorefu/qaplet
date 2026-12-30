# SPDX-License-Identifier: MIT
"""Historical observation never grants present qualification."""
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import preview_history as history


class PreviewHistory(unittest.TestCase):
    def test_plan_time_is_unique_and_bound_to_original_tag(self):
        tag = "v0.3.0-alpha.3"
        run = history.ORIGINALS[tag][0]
        source = dict(ref="refs/tags/" + tag, commit="a"*40, run_id=run, attempt="1")
        provider = dict(id=int(run), head_sha=source["commit"], head_branch=tag)
        item = dict(name="verification-plan-" + source["commit"] + "-1", workflow_run=provider,
                    expired=False, created_at="2020-01-01T12:00:00Z", expires_at="2020-01-02T12:00:00Z")
        instant = history.frozen_plan_time(dict(artifacts=[item]), source)
        self.assertEqual(instant, datetime(2020, 1, 1, 12, tzinfo=timezone.utc))
        for rows in ([], [item, item], [dict(item, expired=True)], [dict(item, expires_at=item["created_at"])],
                     [dict(item, created_at="2020-01-01T12:00:00")], [dict(item, name="verification-plan-other-1")],
                     [dict(item, workflow_run=dict(provider, head_sha="b"*40))],
                     [dict(item, workflow_run=dict(provider, id=1))],
                     [dict(item, workflow_run=dict(provider, head_branch="main"))]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                history.frozen_plan_time(dict(artifacts=rows), source)

        plan = dict(source=source, plan_id="p")
        args = (tag, "linux-x64", Path("ci"), Path("root"), Path("sdk"), Path("network"))
        with patch.object(history, "os") as host:
            host.environ = {"GITHUB_ACTIONS": "true"}
            with self.assertRaisesRegex(ValueError, "local"):
                history.observe(*args)
            host.environ = {}
            result = dict(evidence={}, version_stdout_sha256="d", cli_smoke={})
            with patch.object(history, "failed_tag", return_value=(plan, [], instant)), \
                    patch.object(history, "desktop", return_value=result) as verify:
                report = history.observe(*args)
        self.assertEqual(verify.call_args.args[-1], instant)
        self.assertEqual(report["historical_as_of"], instant.isoformat())
        self.assertEqual((report["status"], report["historical_gate"]), ("observed", "fail"))
        for key in ("grants_qualification", "release_ready", "publish"):
            self.assertIs(report[key], False)


if __name__ == "__main__":
    unittest.main()
