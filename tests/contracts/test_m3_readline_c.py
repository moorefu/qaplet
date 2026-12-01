# SPDX-License-Identifier: MIT
"""Guard the redirected stdin evidence used by the sealed Readline consumers."""
import os
from pathlib import Path
import platform
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import Originals, check_command, check_invocation
import m3_readline_c as readline
from node_oracle import supervised
from workflow_support import identity


@unittest.skipUnless(platform.system() in ('Linux', 'Windows') and
                     platform.machine().lower() in ('amd64', 'x86_64'), 'native x64 test runner required')
class ReadlinePipeContract(unittest.TestCase):
    def test_closed_prefilled_pipe_and_open_empty_pipe_have_distinct_eof_behavior(self):
        target = 'win-x64' if os.name == 'nt' else 'linux-x64'
        for profile, payload, expected in (('sdk-fed-pipe', b'abc', b'abc eof\n'),
                                           ('sdk-held-pipe', b'', b'would block\n')):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temporary:
                work = Path(temporary).resolve() / 'case'
                work.mkdir()
                program = (
                    'import os\n'
                    'data = bytearray()\n'
                    'if os.name == "nt":\n'
                    ' import _winapi, msvcrt\n'
                    ' while True:\n'
                    '  try: operation, _ = _winapi.ReadFile(msvcrt.get_osfhandle(0), 16, True)\n'
                    '  except OSError as error:\n'
                    '   if error.winerror != 109: raise\n'
                    '   print(data.decode(), "eof")\n'
                    '   break\n'
                    '  size, status = operation.GetOverlappedResult(False)\n'
                    '  if status == 996:\n'
                    '   operation.cancel()\n'
                    '   operation.GetOverlappedResult(True)\n'
                    '   print("would block")\n'
                    '   break\n'
                    '  if status == 109 or size == 0:\n'
                    '   print(data.decode(), "eof")\n'
                    '   break\n'
                    '  assert status == 0\n'
                    '  data.extend(operation.getbuffer())\n'
                    'else:\n'
                    ' try:\n'
                    '  while block := os.read(0, 16): data.extend(block)\n'
                    ' except BlockingIOError: print("would block")\n'
                    ' else: print(data.decode(), "eof")\n'
                )
                command = supervised([sys.executable, '-c', program], work, 5, os.environ, 4096,
                                     stdio=profile, stdin_bytes=payload)
                originals = Originals([])
                check_command(originals, command, passed=True)
                self.assertEqual(command['exit_code'], 0, originals.file(command['logs']['stderr']).read_text())
                options = {'stdio': profile, 'stdin_bytes': payload}
                check_invocation(originals, command, options, target, str(work))
                self.assertEqual(originals.file(command['logs']['stdout']).read_bytes().replace(b'\r\n', b'\n'),
                                 expected)
                observation = command.pop('parent_input_pipe')
                with self.assertRaises((KeyError, ValueError)):
                    check_invocation(originals, command, options, target, str(work))
                command['parent_input_pipe'] = dict(observation, writer_open_at_leader_exit=bool(payload))
                with self.assertRaises(ValueError):
                    check_invocation(originals, command, options, target, str(work))

    def test_default_limits_rejects_a_rehashed_wrong_result_and_an_alias(self):
        target = 'win-x64' if os.name == 'nt' else 'linux-x64'
        case_id = '33-readline-default-limits'
        case = readline.CASES[case_id]
        with tempfile.TemporaryDirectory() as temporary:
            outer = Path(temporary).resolve()
            case_dir = outer / 'cases' / case_id
            case_dir.mkdir(parents=True)
            result = case_dir / 'result.json'
            result.write_bytes(readline.DEFAULT_LIMITS_RESULT)
            launcher = [sys.executable, '-c', 'pass']
            artifact, fixture = str(outer / 'host'), str(outer / 'fixture')
            command = supervised(case.arguments(launcher, artifact, fixture), case_dir, readline.TIMEOUT, os.environ,
                                 readline.OUTPUT_LIMIT, stdio=case.stdio)
            row = {'artifact': {'path': artifact}, 'fixture': {'path': fixture}, 'command': command,
                   'result': identity(result)}
            originals = Originals([])
            directory = readline.record_path(outer)
            used = set()
            read = readline.verify_case(originals, row, case, directory, case_id, launcher, target, used, [case_id])
            self.assertEqual(read['result'], identity(result))
            with self.assertRaisesRegex(ValueError, 'alias'):
                readline.verify_case(originals, row, case, directory, case_id, launcher, target, used, [case_id])
            result.write_bytes(readline.DEFAULT_LIMITS_RESULT.replace(b'65534', b'65535'))
            row['result'] = identity(result)
            with self.assertRaisesRegex(ValueError, 'capture bytes differ: result'):
                readline.verify_case(Originals([]), row, case, directory, case_id, launcher, target, set(), [case_id])


if __name__ == '__main__':
    unittest.main()
