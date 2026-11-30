"""Native aggregation must bind explicit policy, not self-consistent fields."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import sdk
import sdk_matrix

CJS = 'qaplet-host.m3-cjs'
INTEL_MAC = {'os': 'Darwin', 'cpu': 'x86_64', 'execution_arch': 'x86_64', 'execution_mode': 'native'}


class NativeDeadlineContract(unittest.TestCase):
    def test_measured_native_intel_mac_cjs_uses_exactly_360_seconds(self):
        host = dict(INTEL_MAC, runner_label='local')
        self.assertEqual(sdk.explicit_native_timeout(CJS, host), 360)
        budget = {'timeout_seconds': 360}
        sdk_matrix.validate_timeout(CJS, budget, budget, host)
        for value in (180, 359, 361, 360.0, True):
            changed = {'timeout_seconds': value}
            with self.subTest(value=value), self.assertRaises(ValueError):
                sdk_matrix.validate_timeout(CJS, changed, changed, host)
        with self.assertRaises(ValueError):
            sdk_matrix.validate_timeout(CJS, {'timeout_seconds': 360.0}, budget, host)

    def test_other_hosts_keep_the_180_second_cjs_watchdog_even_with_intel_label(self):
        other_hosts = [dict(INTEL_MAC, os='Linux'), dict(INTEL_MAC, os='Windows'),
                       dict(INTEL_MAC, os='Linux', cpu='aarch64', execution_arch='aarch64'),
                       dict(INTEL_MAC, cpu='aarch64', execution_arch='aarch64'),
                       dict(INTEL_MAC, cpu='aarch64', execution_mode='translated'),
                       dict(INTEL_MAC, execution_mode='emulated-system'), {}]
        for host in other_hosts:
            with self.subTest(host=host):
                host = dict(host, runner_label='macos-15-intel')
                self.assertEqual(sdk.explicit_native_timeout(CJS, host), 180)
                budget = {'timeout_seconds': 180}
                sdk_matrix.validate_timeout(CJS, budget, budget, host)
                for value in (30, 360):
                    changed = {'timeout_seconds': value}
                    with self.assertRaises(ValueError):
                        sdk_matrix.validate_timeout(CJS, changed, changed, host)

    def test_mutating_both_explicit_budget_fields_does_not_change_policy(self):
        case_id = 'qaplet-host.m2-process-js-cycles'
        self.assertEqual(sdk.explicit_native_timeout(case_id, INTEL_MAC), 300)
        budget = {'timeout_seconds': 300}
        sdk_matrix.validate_timeout(case_id, budget, budget, INTEL_MAC)
        for value in (299, 301, 300.0, True):
            changed = {'timeout_seconds': value}
            with self.subTest(value=value), self.assertRaises(ValueError):
                sdk_matrix.validate_timeout(case_id, changed, changed, INTEL_MAC)

    def test_ordinary_configured_budget_and_mismatched_fields(self):
        case_id = 'qaplet-host.facts'
        self.assertIsNone(sdk.explicit_native_timeout(case_id, INTEL_MAC))
        budget = {'timeout_seconds': 29}
        sdk_matrix.validate_timeout(case_id, budget, budget, INTEL_MAC)
        with self.assertRaises(ValueError):
            sdk_matrix.validate_timeout(case_id, budget, {'timeout_seconds': 30}, INTEL_MAC)
        extended = {'timeout_seconds': 360}
        with self.assertRaises(ValueError):
            sdk_matrix.validate_timeout(case_id, extended, extended, INTEL_MAC)
