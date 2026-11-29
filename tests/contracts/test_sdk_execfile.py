"""Check the public execFile fixture on actual supplied stock SDK Host bytes."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "limits": b"M3 execFile limits: atomic timer and listener admission, separate capture ceilings, retained output accounting and final retirement: pass\n",
    "held": b"M3 execFile held: Abort callback kept partial output and a live owned child; quota refused until native reap: pass\n",
    "retirement": b"M3 execFile retirement: natural, exit, stop, FAILED and close suppress callbacks and reap owned children: pass\n",
}


class SDKExecFileContract(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("QAPLET_SDK_EXECFILE_STOCK_HOST"), "Supplied stock SDK Host required")
    def test_stock_host_executes_each_applicable_execfile_fixture(self):
        artifact = Path(os.environ["QAPLET_SDK_EXECFILE_STOCK_HOST"]).resolve()
        loader = [] if os.name == "nt" else [os.environ["QAPLET_SDK_EXECFILE_LOADER"]]
        for suffix, output in EXPECTED.items():
            if suffix == "held" and os.name == "nt":
                continue
            with self.subTest(suffix=suffix):
                outcome = subprocess.run([*loader, artifact, "--m3-execfile-" + suffix, artifact,
                    loader[0] if loader else "-"], cwd=ROOT, capture_output=True, timeout=120)
                self.assertEqual((outcome.returncode, outcome.stdout, outcome.stderr), (0, output, b""))

    def test_native_catalog_skips_only_the_held_execfile_case_on_windows(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from sdk_matrix import catalog

        for system in ("Linux", "Windows", "Darwin"):
            with self.subTest(system=system):
                cases = catalog({"os": system, "execution_arch": "x86_64", "page_size": 4096})
                actual = {row[0] for row in cases if row[0].startswith("qaplet-host.m3-execfile-")}
                expected = {"qaplet-host.m3-execfile-limits", "qaplet-host.m3-execfile-retirement"}
                if system != "Windows":
                    expected.add("qaplet-host.m3-execfile-held")
                self.assertEqual(actual, expected)
