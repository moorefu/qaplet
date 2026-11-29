# SPDX-License-Identifier: MIT
"""Validate the outside-package native handle quota observation."""

RESOURCE_LIMIT = 24
ROLLBACK_COMPLETE = 1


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
