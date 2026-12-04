# SPDX-License-Identifier: MIT
"""Validate the outside-package native handle quota observation."""

RESOURCE_LIMIT = 24
ROLLBACK_COMPLETE = 1
READLINE_CHUNKS = ('中', 'e\u0301', '🙂', '\x1b[D', 'Z', '\x1b[200~',
                   '中', 'e\u0301', '🙂', '\x1b[201~', '\x1b[C', '\r', '\x03')
READLINE_PAYLOAD = ''.join(READLINE_CHUNKS).encode()
READLINE_OUTPUT = 'readline:line=中e\u0301Z中e\u0301🙂🙂'.encode()
READLINE_ROUTES = {'natural', 'raw-rollback', 'exception', 'exit', 'stop', 'failed', 'close'}
READLINE_RECORDS = 'readline:console-records=中e\u0301🙂'.encode()

READLINE_DARWIN_INPUT = 'whole-escape-tokens'


def readline_pty_writes(*, whole_escape_tokens):
    for chunk in READLINE_CHUNKS:
        encoded = chunk.encode()
        if whole_escape_tokens and encoded.startswith(b'\x1b'):
            yield encoded
        else:
            yield from (bytes((byte,)) for byte in encoded)


def pty_write_action(attempted, accepted):
    # A partial escape write keeps the multi-byte record shape even if only one byte was accepted.
    payload = {'byte': accepted[0]} if len(attempted) == 1 else {'bytes': accepted.hex()}
    return {'operation': 'write PTY master', **payload, 'written': len(accepted)}


def posix_status_flags_restored(before, after, *, darwin):
    # XNU exposes FWASWRITTEN in F_GETFL after the first successful write.
    # F_SETFL cannot clear it. Only its addition is compatible with restoration.
    return (type(before) is int and before >= 0 and type(after) is int and after >= 0
            and (after == before or (darwin and after == (before | 0x10000))))


def restoration_proven(modes, routes):
    return (len(modes) == len(routes) and {mode['route'] for mode in modes} == routes
            and all(mode['before'] == mode['after'] != mode['raw'] for mode in modes))


def _words(value, length=None):
    return (isinstance(value, list) and (length is None or len(value) == length)
            and all(type(word) is int and word >= 0 for word in value))


def _mode(value, windows):
    if not isinstance(value, dict):
        return False
    if windows:
        return (_words(value.get('console'), 3) and _words(value.get('codepages'), 2)
                and value['codepages'] == [437, 1252])
    termios = value.get('termios')
    return _words(value.get('flags'), 3) and _words(termios) and len(termios) > 6


def native_handle_limit_proven(value, *, windows):
    if not isinstance(value, dict):
        return False
    keys = ('native_handle_limit', 'retry_handles', 'registration_limit', 'retry_registrations', 'refusal', 'rollback')
    if any(type(value.get(key)) is not int or value[key] <= 0 for key in keys):
        return False
    before, refused, retried = (value.get(stage) for stage in ('before', 'after_refusal', 'after_retry'))
    return (value['refusal'] == RESOURCE_LIMIT and value['rollback'] == ROLLBACK_COMPLETE
            and value['retry_handles'] == value['native_handle_limit'] + 1
            and value['retry_registrations'] < value['registration_limit']
            and all(_mode(mode, windows) for mode in (before, refused, retried))
            and before == refused == retried)
