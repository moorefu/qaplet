# SPDX-License-Identifier: MIT
"""Check EventEmitter watchdog and controlled Host evidence contracts."""
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

from build_ape import BuildError, identity
from m3_event_c import SDK_LISTENERS, WARNING_RETIREMENT
from sdk_node_events import GC_HOST, run_supplied
from m3_native_matrix import Originals, recorded_path


class EventReplayContract(unittest.TestCase):
    def test_producer_accepts_reviewed_event_inputs_and_rejects_stale_gc_digest(self):
        WARNING_RETIREMENT.reviewed_inputs()
        SDK_LISTENERS.reviewed_inputs()
        # The original fixture collected the batch before reusing quota.
        previous = '41b0b2cfbdebc9683bf9620d9e0f35ea14155a7d0ad87192201028ffc897a3b6'
        with patch.dict('m3_event_c.REVIEWED_FIXTURES', gc=previous):
            with self.assertRaisesRegex(ValueError, r'Reviewed EventEmitter fixture changed: node-events-gc\.mjs'):
                SDK_LISTENERS.reviewed_inputs()

    def test_observed_leader_running_past_the_deadline_fails_replay(self):
        event = WARNING_RETIREMENT
        name, = event.cases
        case = event.cases[name]
        time = '2026-12-02T00:00:01+00:00'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / 'cases' / name).mkdir(parents=True)
            ref = {'size_bytes': 0, 'sha256': '0' * 64}
            handoff = {'source': 'source', 'recipe': 'recipe', 'sdk': 'sdk'}
            command = {'started_at': time, 'finished_at': time, 'exit_code': 0,
                       'leader_observation': {'running_at_seconds': 29, 'exited_by_seconds': 60}}
            artifact = root / 'consumer'
            lane = dict(handoff, schema='qaplet-m3-ci-lane.v1', scope=event.scope,
                        target='linux-x64', formal_m3=False, lineage=ref, build=ref, ci=None,
                        cases={name: dict(kind=case.kind, artifact={'path': str(artifact)},
                                          fixture={'path': str(root / 'fixture.mjs')},
                                          companions=[], command=command)})
            supply = ({'ci': None}, {case.host: artifact}, {case.members[0]: artifact})
            streams = {'stdin': b'', 'stdout': case.stdout[0],
                       'stderr': b'MaxListenersExceededWarning: test\n'}
            with (patch('m3_event_c.EventLane.verify_build', return_value=supply),
                  patch('m3_event_c.native_launcher', return_value=(recorded_path(root), root, [])),
                  patch('m3_event_c.selected_file', return_value=artifact),
                  patch('m3_event_c.preflight_command', return_value={}),
                  patch('m3_event_c.verify_command', return_value=streams)):
                within = event.replay(Originals([]), lane, ref, handoff, 'linux-x64')
                command['leader_observation']['running_at_seconds'] = 31
                over = event.replay(Originals([]), lane, ref, handoff, 'linux-x64')
        self.assertEqual(within['contracts'][event.contract]['status'], 'pass')
        result = over['contracts'][event.contract]
        self.assertEqual(result['status'], 'fail')
        self.assertIn('watchdog bound', result['observations'][name]['reason'])

    def test_sdk_runner_rejects_a_missing_or_mismatched_gc_audit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image = root / (GC_HOST + '.com')
            image.write_bytes(b'controlled GC image')
            good_audit = dict(identity(image), name=GC_HOST, audit={'status': 'pass'})
            for artifacts in ([], [dict(good_audit, sha256='0' * 64)],
                              [dict(good_audit, audit={'status': 'fail'})]):
                with self.subTest(artifacts=artifacts), self.assertRaisesRegex(BuildError, 'matching audited'):
                    run_supplied(SimpleNamespace(), {'artifacts': artifacts}, root, root, [], root, root)
