# SPDX-License-Identifier: MIT
"""Exercise an actual standalone Data Explorer with private short-lived input files."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def check(test, message):
    if not test:
        raise ValueError(message)


def exercise(exe):
    command = ([] if os.name == 'nt' else ['bash']) + [str(exe.resolve(strict=True)), '--mode=cli']
    with TemporaryDirectory() as folder:
        def run(name, raw, *flags, error=None):
            path = Path(folder) / name
            path.write_bytes(raw)
            result = subprocess.run(command + ['--file=' + name, *flags], cwd=folder, timeout=10,
                                    capture_output=True)
            data = json.loads(result.stdout)
            check(not result.stderr and result.returncode == int(error is not None), (name, result.stderr))
            check(data['state'] == ('error' if error else 'ready'), data['state'])
            check(data['usage']['loaded'] is None and data['storage'] == name, 'Wrong file identity')
            print(json.dumps(dict(name=name, flags=flags, rows=len(data['rows']), position=data['position'],
                                  status=data['state'], error=data.get('error'), memory=data['memory'],
                                  usage=data['usage'])), flush=True)
            if error:
                check(error in data.get('error', '') and not data['rows'], 'Expected ' + error)
            return data

        normal = b'\xef\xbb\xbfname,notes,__proto__\r\n"North, Pier","one\r\ntwo",ok\r\n"West","""hi""",\r\n'
        normal += ''.join(f'Site{i},visited,{i}\r\n' for i in range(11)).encode()
        first = run('sites today.CSV', normal)
        second = run('sites today.CSV', normal, '--start=' + str(first['position']))
        rows = [json.loads(line) for line in first['rows'] + second['rows']]
        check(len(rows) == 13 and rows[0] == {'name': 'North, Pier', 'notes': 'one\r\ntwo', '__proto__': 'ok'},
              'Multiline or prototype key')
        check(rows[1]['notes'] == '"hi"' and rows[10]['name'] == 'Site8', 'Quotes or pagination')
        check(len(run('sites.txt', normal, '--format=csv', '--filter=Hi')['rows']) == 1, 'Literal filter')

        # One escaped quote pair straddles a 64 KiB read. The next field holds UTF-8.
        prefix = b'key,note\n' + b'1,x\n' * 16380
        across = b'2,"abc""' + '验证\nEND"'.encode()
        check(len(prefix) + across.index(b'""') == 65535, 'Unexpected fixture offset')
        match = run('cross.csv', prefix + across, '--filter=end')
        check(json.loads(match['rows'][0])['note'] == 'abc"验证\nEND', 'Split record')
        one = run('objects.jsonl', b'\xef\xbb\xbf{"name":"first"}\r\n{"name":"last"}')
        check(json.loads(one['rows'][1])['name'] == 'last', 'Unterminated final line')
        check(not run('none.ndjson', b'{"line":1}\n', '--filter=absent')['rows'], 'Empty result')
        # First page is ASCII. Strict decoding of the next record is deferred
        # until that page is requested, even in a single physical read.
        invalid = b'{"id":1}\n' * 10 + b'{"last":"\xff"}\n'
        cursor = run('deferred.jsonl', invalid)['position']
        check(cursor == 90, 'ASCII byte cursor')
        run('deferred.jsonl', invalid, '--start=90', error='UTF-8')
        blank = run('space.csv', b'text\r\n   \r\n\r\n')
        check([json.loads(line)['text'] for line in blank['rows']] == ['   ', ''], 'Whitespace data')
        for ending in (b'\n', b'\r\n'):
            heading = b'k' * 1024
            full = run('limit.csv', heading + ending + b'ok' + ending)
            check(json.loads(full['rows'][0])['k' * 1024] == 'ok', 'Full CSV heading')
            run('over.csv', heading + b'!' + ending + b'bad', error='1 KiB')
        run('two.csv', b'k,v\n   \n', error='field count')
        run('duplicate.csv', b'a,a\n1,2\n', error='unique')
        run('wrong.csv', b'a,b\n1\n', error='field count')
        run('quote.csv', b'a,b\n1,"bad\n', error='quotes')
        run('bad.jsonl', b'{}\n[]\n', error='objects')
        run('broken.jsonl', b'{"a":"\xff"}\n', error='UTF-8')
        run('big.csv', b'a\n' + b'x' * 8193, error='8 KiB')
        run('bad-offset.jsonl', b'{"a":1}\n', '--start=2', error='boundary')


if __name__ == '__main__':
    exercise(Path(sys.argv[1]))
