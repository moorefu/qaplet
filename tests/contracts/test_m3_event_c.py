# SPDX-License-Identifier: MIT
"""Check the observed watchdog bound in native EventEmitter replay."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

from m3_event_c import WARNING_RETIREMENT
from m3_native_matrix import Originals, recorded_path


class EventReplayContract(unittest.TestCase):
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
            supply = ({'ci': None}, {event.host: artifact}, {case.members[0]: artifact})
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
