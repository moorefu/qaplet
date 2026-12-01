# SPDX-License-Identifier: MIT
"""Native exit and finish C scoring contracts."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from m3_native_matrix import TARGETS, catalog
from m3_exit_finish_c import CASES, FINISH, RESOURCES, contract_outcomes, exit_stdout


class ExitFinishCContract(unittest.TestCase):
    def test_finish_cases_are_independent_and_resources_need_all_probes(self):
        inventory = catalog()["cases"]
        self.assertEqual(set(FINISH), {"20-c-held", "20-c-unsettled-throw"})
        self.assertEqual(inventory["20-c-held"]["c_route"], {"lane": "exit_finish_c", "modes": ["finish-held"]})
        facts = {"finish-held": {"status": "pass"}}
        result = contract_outcomes(facts)
        self.assertEqual(result["20-c-held"]["status"], "pass")
        self.assertEqual(result["20-c-unsettled-throw"]["status"], "not_run")
        self.assertEqual(result["19-exit-resources"]["status"], "not_run")
        self.assertNotIn("19-strong-exit", result)

        facts.update({name: {"status": "pass"} for name in RESOURCES if name != "exit-allocation"})
        self.assertEqual(contract_outcomes(facts)["19-exit-resources"]["status"], "not_run")
        facts["exit-allocation"] = {"status": "fail"}
        self.assertEqual(contract_outcomes(facts)["19-exit-resources"]["status"], "fail")
        facts["exit-allocation"] = {"status": "pass"}
        self.assertEqual(contract_outcomes(facts)["19-exit-resources"]["status"], "pass")
        self.assertNotEqual(CASES["exit-heap"].kind, CASES["exit-sync"].kind)
        self.assertNotEqual(CASES["finish-held"].kind, CASES["finish-unsettled-throw"].kind)

    def test_exit_stdout_rejects_wrong_types_modes_and_retained_storage(self):
        raw = (b'{"mode":"sync","engine_bytes_after_drive_minus_pre_exit":42,'
               b'"exit_hooks":1,"core_reason":0,"application_reason_before_close":5,'
               b'"application_exit_code":31,"root_before_terminal":0,"root_after_terminal":0,'
               b'"external_stop_joined":false,"actual_allocator_null":false,'
               b'"host_and_second_runtime_alive":true,"native_quiescent_after_actual_release":true}\n')
        self.assertEqual(exit_stdout("sync", raw)["application_exit_code"], 31)
        for forged in (raw.replace(b'"exit_hooks":1', b'"exit_hooks":true'),
                       raw.replace(b'"core_reason":0', b'"core_reason":0.0'),
                       raw.replace(b'"mode":"sync"', b'"mode":"close"'),
                       raw.replace(b'":42', b'":1048576'),
                       raw.replace(b'":42', b'":-9223372036854775809'),
                       raw.replace(b'"exit_hooks":1', b'"exit_hooks":0,"exit_hooks":1')):
            with self.subTest(raw=forged):
                with self.assertRaises(ValueError):
                    exit_stdout("sync", forged)


    def test_strong_exit_needs_both_the_full_fixed_oracle_and_c_observations(self):
        from m3_exit_finish_c import STRONG, score_strong_exit

        contract = catalog()["cases"]["19-strong-exit"]
        route = contract["route"]
        row = {"cases": {"pass": [], "nonpassing": {}, "not_run": ["19-strong-exit"]}}
        row["oracle"] = {"replayed_suites": {route["suite"]: {name: "pass" for name in route["cases"]}}}
        score_strong_exit(row, contract)
        self.assertEqual(row["cases"]["not_run"], ["19-strong-exit"])

        probes = {mode: {"status": "pass"} for mode in STRONG}
        probes["exit-sync"] = {"status": "not_run"}
        row["exit_finish_c"] = {"ordinary": probes}
        score_strong_exit(row, contract)
        self.assertEqual(row["cases"]["not_run"], ["19-strong-exit"])

        probes["exit-sync"]["status"] = "pass"
        row["oracle"]["replayed_suites"][route["suite"]][route["cases"][0]] = "fail"
        score_strong_exit(row, contract)
        self.assertIn("19-strong-exit", row["cases"]["nonpassing"])
        self.assertFalse(row["cases"]["pass"])

        row["cases"]["not_run"].append("19-strong-exit")
        row["cases"]["nonpassing"].clear()
        row["oracle"]["replayed_suites"][route["suite"]][route["cases"][0]] = "pass"
        score_strong_exit(row, contract)
        self.assertEqual(row["cases"]["pass"], ["19-strong-exit"])


    def test_ubuntu_build_supplies_all_native_targets(self):
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        supply = jobs["supply"]
        steps = supply["steps"]
        build, = (step for step in steps if " build-exit-finish-c " in step.get("run", ""))
        seal, = (step for step in steps if step.get("id") == "seal")
        upload, = (step for step in steps if step.get("id") == "upload-supply")
        self.assertEqual(supply["runs-on"], "ubuntu-24.04")
        self.assertLess(steps.index(seal), steps.index(build))
        self.assertLess(steps.index(build), steps.index(upload))
        self.assertEqual(build["if"], "${{ !cancelled() && steps.seal.outcome == 'success' }}")
        native = jobs["native"]
        run, = (step for step in native["steps"] if " --lane exit-finish-c " in step.get("run", ""))
        self.assertEqual({row["target"] for row in native["strategy"]["matrix"]["include"]}, set(TARGETS))
        self.assertEqual(run["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run["run"], "python scripts/m3_ci.py run --lane exit-finish-c "
                         "--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} "
                         "--runner ${{ matrix.runner }} --output out/m3-ci/results/exit-finish-c")
