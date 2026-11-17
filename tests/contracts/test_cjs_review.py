# SPDX-License-Identifier: MIT
"""Supplied public CLI regressions; no compilation or implicit SDK selection."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get('QAPLET_CJS_CLI'), 'explicit supplied CLI required')
class CjsReviewContracts(unittest.TestCase):
    def execute(self, root, entry, label):
        argv = [*json.loads(os.environ.get('QAPLET_CJS_LOADER', '[]')),
            os.environ['QAPLET_CJS_CLI'], 'run', '--compat=node', str(entry)]
        capture=root/('capture-'+label);capture.mkdir()
        (capture/'stdin.bin').write_bytes(b'')
        try:
            with (capture/'stdin.bin').open('rb') as inp,(capture/'stdout.log').open('wb') as out,(capture/'stderr.log').open('wb') as err:
                result = subprocess.run(argv, cwd=root, stdin=inp,stdout=out,stderr=err,timeout=2)
            record = {'argv':argv, 'exit_code':result.returncode, 'timed_out':False,
                'stdio':'actual regular files','stdout':(capture/'stdout.log').read_text(encoding='utf-8',errors='replace'),
                'stderr':(capture/'stderr.log').read_text(encoding='utf-8',errors='replace')}
        except subprocess.TimeoutExpired:
            record = {'argv':argv,'timed_out':True,'exit_code':None}
        evidence = os.environ.get('QAPLET_CJS_REVIEW_EVIDENCE')
        if evidence:
            directory = Path(evidence); directory.mkdir(parents=True,exist_ok=True)
            for stream in ('stdout','stderr'):
                (directory/(label+'.'+stream+'.log')).write_bytes((capture/(stream+'.log')).read_bytes())
            (directory/(label+'.json')).write_text(json.dumps(record,indent=2),encoding='utf-8')
        return record

    @unittest.skipIf(os.name == 'nt', 'actual POSIX FIFO required')
    def test_fifo_entry_and_require_reject_without_waiting_for_writer(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); fifo = root/'input.cjs'; os.mkfifo(fifo)
            record = self.execute(root,fifo,'fifo-entry')
            with self.subTest(kind='entry'):
                self.assertFalse(record['timed_out'],record)
                self.assertNotEqual(record['exit_code'],0,record)
            entry = root/'entry.cjs'
            entry.write_text("let e;try{require('./input.cjs')}catch(x){e=x}if(!e||e.code!=='EISDIR')throw Error('nonregular rejection');\n",encoding='utf-8')
            record = self.execute(root,entry,'fifo-require')
            self.assertFalse(record['timed_out'],record)
            self.assertEqual(record['exit_code'],0,record)

    def test_dot_prefixed_bare_names_do_not_load_sibling_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ('.hidden.cjs','...cjs'):
                (root/name).write_text('globalThis.localSideEffect=true;module.exports=42;\n',encoding='utf-8')
            entry = root/'entry.cjs'
            source="for(const name of ['.hidden.cjs','...cjs']){let e;try{require(name)}catch(x){e=x}if(!e||e.code!=='ERR_QAPLET_UNSUPPORTED'||globalThis.localSideEffect)throw Error('bare fallback');}if(require('./.hidden.cjs')!==42)throw Error('relative file');\n"
            if os.name=='nt':
                source += "if(require('.\\\\.hidden.cjs')!==42)throw Error('Windows relative file');\n"
            entry.write_text(source,encoding='utf-8')
            record = self.execute(root,entry,'dot-bare')
            self.assertFalse(record['timed_out'],record)
            self.assertEqual(record['exit_code'],0,record)


if __name__ == '__main__':
    unittest.main()
