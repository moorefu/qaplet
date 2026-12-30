# SPDX-License-Identifier: MIT
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import embed_node_process as embed


class ChildFactory(unittest.TestCase):
    def test_private_service_signature(self):
        item = json.loads((ROOT / 'src/builtins.json').read_bytes())['childProcess']
        source = (ROOT / 'src/node_child_process.js').read_text(encoding='utf-8')
        self.assertEqual(embed.child_arity(item, source), 10)
        for changed in (source.replace(', setWindowIdentity)', ')'),
                        source.replace('buffer, setWindowIdentity', 'setWindowIdentity, buffer')):
            self.assertNotEqual(changed, source)
            with self.assertRaises(ValueError):
                embed.child_arity(item, changed)
        for key in ('parameters', 'optional'):
            changed = copy.deepcopy(item)
            changed[key].pop()
            with self.assertRaises(ValueError):
                embed.child_arity(changed, source)
        embed.generate(check=True)


if __name__ == '__main__':
    unittest.main()
