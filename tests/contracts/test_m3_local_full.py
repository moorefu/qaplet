"""Strict selection and replay of local M3 Linux and Windows Full originals."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from evidence_m3_local_full import verify_local_full
from input_lock import InputLock
from sdk_node_endurance import DATA, FIXTURE, SOURCE
from workflow_support import EvidencePaths, identity, write_json


class LocalFullSelection(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.resolve = EvidencePaths({}, self.root).resolve
        self.lineage = self.file("lineage.json", {"status": "pass"})
        self.producer = self.file("producer.json", {"status": "pass"})
        self.driver = self.file("driver.py", {})
        self.cli = self.file("qaplet.com", {})
        self.handoff = {
            "source": "1" * 40, "recipe": "2" * 64, "sdk": "3" * 64,
            "primary_artifacts": [self.cli],
        }
        self.runs = [
            self.run_report(system, mode)
            for system in ("Windows", "Linux") for mode in ("mixed", "soak")
        ]

    def file(self, name, report):
        path = self.root / name
        write_json(path, report)
        return identity(path)

    def run_report(self, system, mode, **changes):
        run = {
            "scope": "local", "mode": mode, "requested": 10000 if mode == "mixed" else 3600,
            "host": {"os": system, "cpu": "x86_64", "execution_arch": "x86_64",
                     "execution_mode": "native", "kernel": "test", "page_size": 4096},
            "source": self.handoff["source"], "recipe": self.handoff["recipe"], "sdk": self.handoff["sdk"],
            "handoff": self.lineage, "producer": self.producer, "driver": self.driver, "cli": self.cli,
        }
        run.update(changes)
        return self.file(f"{system}-{mode}.json", run)

    def verify(self):
        return verify_local_full(self.runs, self.resolve, handoff=self.handoff, lineage=self.lineage,
                                 endurance_producer=self.producer, endurance_driver=self.driver)

    def test_rejects_another_producer_even_if_all_workloads_select_it(self):
        other = self.file("other-ubuntu-producer.json", {"status": "pass", "consumer": "other build"})
        self.runs = [
            self.run_report(system, mode, producer=other)
            for system in ("Windows", "Linux") for mode in ("mixed", "soak")
        ]
        with self.assertRaisesRegex(ValueError, "authenticated Ubuntu endurance producer"):
            self.verify()

    def test_rejects_a_report_from_another_product_source(self):
        self.runs[0] = self.run_report("Windows", "mixed", source="9" * 40)
        with self.assertRaisesRegex(ValueError, "selected product source"):
            self.verify()

    def test_rejects_a_report_with_the_wrong_lineage_length(self):
        wrong = dict(self.lineage, size_bytes=self.lineage["size_bytes"] + 1)
        self.runs[0] = self.run_report("Windows", "mixed", handoff=wrong)
        with self.assertRaisesRegex(ValueError, "hosted Ubuntu lineage"):
            self.verify()

    def test_rejects_an_unreviewed_endurance_driver(self):
        wrong = self.file("other-driver.py", {"driver": "other bytes"})
        self.runs[0] = self.run_report("Windows", "mixed", driver=wrong)
        with self.assertRaisesRegex(ValueError, "frozen product endurance driver"):
            self.verify()

    def test_rejects_two_originals_for_the_same_workload(self):
        self.runs[-1] = self.runs[0]
        with self.assertRaisesRegex(ValueError, "exactly one local Full original"):
            self.verify()

    def test_rejects_a_changed_original_report(self):
        Path(self.runs[0]["path"]).write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Unexpected bytes"):
            self.verify()

    def test_rejects_a_missing_original_report(self):
        Path(self.runs[0]["path"]).unlink()
        with self.assertRaisesRegex(FileNotFoundError, "Local Full original is missing"):
            self.verify()

    def test_rejects_an_authenticated_producer_with_other_lineage(self):
        wrong = dict(self.lineage, sha256="9" * 64)
        self.producer = self.file("producer.json", {
            **self.handoff, "handoff": wrong,
        })
        self.runs = [
            self.run_report(system, mode)
            for system in ("Windows", "Linux") for mode in ("mixed", "soak")
        ]
        with self.assertRaisesRegex(ValueError, "Hosted endurance producer differs from the selected Ubuntu lineage"):
            self.verify()

    def test_rejects_missing_or_changed_raw_stdout(self):
        source = self.handoff["source"]
        recipe = self.handoff["recipe"]
        supplier = self.file("supplier.json", {
            "sdk_recipe": {"git_commit": source, "sha256": recipe}, "input_lock": InputLock().identity(),
        })
        archive = self.file("sdk.zip", {})
        self.handoff.update(status="pass", supplier=supplier, archive=archive)
        self.lineage = self.file("lineage.json", self.handoff)
        host = {**self.file("host.com", {}), "audit": {"status": "pass"}}
        self.producer = self.file("producer.json", {
            **self.handoff, "input_lock": InputLock().identity(),
            "schema": "qaplet-node-endurance-build.v1", "host": {"os": "Linux"},
            "handoff": self.lineage, "cli": self.cli, "host_artifact": host,
            "host_source": identity(SOURCE), "fixture": identity(FIXTURE),
        })
        self.runs = [
            self.run_report(system, mode)
            for system in ("Windows", "Linux") for mode in ("mixed", "soak")
        ]
        seed = self.root / "input.bin"
        seed.write_bytes(DATA)
        stdout = self.file("stdout.ndjson", {})
        argv = [host["path"], f"path={FIXTURE}", f"path={host['path']}", "-", "mixed", "10000", "0"]
        command = {
            "argv": argv, "cwd": str(self.root), "exit_code": 0, "timed_out": False,
            "supervisor_terminated": False, "sampler_exit_code": 0,
        }
        self.runs[0] = self.run_report(
            "Windows", "mixed", schema="qaplet-node-endurance-run.v1", status="observed",
            input_lock=InputLock().identity(),
            phase_ms=0, argv=argv, cwd=str(self.root), command=command, driver_snapshot=self.driver,
            supplier=supplier, archive=archive, host_artifact=host, host_source=identity(SOURCE),
            fixture=identity(FIXTURE), loader=None, input=identity(seed), raw={"stdout": stdout},
        )
        raw = Path(stdout["path"])
        raw.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, r"Unexpected bytes: .*stdout\.ndjson"):
            self.verify()
        raw.unlink()
        with self.assertRaisesRegex(FileNotFoundError, r"Local Full original is missing.*stdout\.ndjson"):
            self.verify()
