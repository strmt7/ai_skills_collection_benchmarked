"""Observe temporary instruction names in a selected trial profile."""

from __future__ import annotations

import ctypes as c
import struct
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from ctypes import wintypes as w
from functools import partial
from operator import eq
from pathlib import Path

from _trial_signin import TrialProfileChanged
from _windows_appcontainer import Native, checked_path, last_error, require, win_error

_HEADER = struct.Struct("<III")
_DIRECTORY_NAMES = 0x02
_NAME_CHANGES = 0x01 | _DIRECTORY_NAMES
_DIRECTORY_ASYNC = 0x02000000 | 0x40000000  # BACKUP_SEMANTICS | OVERLAPPED
_CANCELLED = 995
_ALREADY_COMPLETE = 1168


class _Overlapped(c.Structure):
    _fields_ = [
        ("internal", c.c_size_t),
        ("high", c.c_size_t),
        ("offset", w.DWORD),
        ("offset_high", w.DWORD),
        ("event", w.HANDLE),
    ]


def _profile_input(name: str) -> bool:
    return name in {"agents.md", "agents.override.md"} or name.partition("\\")[0] in {"skills", "rules"}


def check_notifications(data: bytes, matches: Callable[[str], bool] = _profile_input) -> None:
    """Reject relevant FILE_NOTIFY_INFORMATION entries and incomplete observations."""
    offset = 0
    while len(data) - offset >= _HEADER.size:
        step, action, size = _HEADER.unpack_from(data, offset)
        start = offset + _HEADER.size
        end = start + size
        if not 1 <= action <= 5 or not size or size % 2 or end > len(data):
            break
        name = data[start:end].decode("utf-16-le", errors="surrogatepass").casefold()
        if matches(name):
            raise TrialProfileChanged
        if not step:
            return
        if step % 4 or offset + step < end:
            break
        offset += step
    # A zero-byte completion signals loss of the change history.
    raise TrialProfileChanged


@contextmanager
def watch_profile(home: Path) -> Iterator[None]:
    """Observe the selected profile, including its rules and skill subtrees."""
    with _watch_names(home, _profile_input, recursive=True):
        yield


@contextmanager
def watch_shared_skills() -> Iterator[None]:
    """Watch each existing boundary before checking for its next child."""
    from _trial_signin import shared_user_skills

    skills = shared_user_skills()
    if skills is None:
        raise TrialProfileChanged
    with ExitStack() as watches:
        # Never recurse through the user profile. Observe directory names only
        # on ancestors. Any direct entry in the admitted empty skills tree matters.
        for parent, child in ((skills.parent.parent, skills.parent), (skills.parent, skills)):
            matches = partial(eq, child.name.casefold())
            watches.enter_context(_watch_names(checked_path(parent), matches, flags=_DIRECTORY_NAMES))
            try:
                child.lstat()
            except FileNotFoundError:
                break
        else:
            watches.enter_context(_watch_names(checked_path(skills), bool))
        yield


@contextmanager
def _watch_names(
    home: Path, matches: Callable[[str], bool], *, recursive: bool = False, flags: int = _NAME_CHANGES
) -> Iterator[None]:
    """Keep one bounded native name watch alive until the subject stops."""
    native = Native()
    open_directory = native.function(
        "kernel", "CreateFileW", [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE], w.HANDLE
    )
    read = native.function(
        "kernel",
        "ReadDirectoryChangesW",
        [w.HANDLE, w.LPVOID, w.DWORD, w.BOOL, w.DWORD, w.LPDWORD, c.POINTER(_Overlapped), w.LPVOID],
        w.BOOL,
    )
    cancel = native.function("kernel", "CancelIoEx", [w.HANDLE, c.POINTER(_Overlapped)], w.BOOL)
    finish = native.function(
        "kernel", "GetOverlappedResult", [w.HANDLE, c.POINTER(_Overlapped), w.LPDWORD, w.BOOL], w.BOOL
    )
    # One request per dedicated handle, so the handle itself signals completion.
    buffer = c.create_string_buffer(65536)
    # FILE_LIST_DIRECTORY, share read/write/delete, OPEN_EXISTING.
    handle = open_directory(str(home), 1, 7, None, 3, _DIRECTORY_ASYNC, None)
    require(handle and handle != w.HANDLE(-1).value)
    try:
        # Windows buffers subsequent changes on the directory handle. Drain any
        # batches queued behind unrelated runtime activity without polling a thread.
        for batch in range(16):
            request = _Overlapped()
            count = w.DWORD()
            require(read(handle, buffer, len(buffer), recursive, flags, None, c.byref(request), None))
            try:
                if batch == 0:
                    yield
            finally:
                # Cancellation may race a successful completion. Always wait for
                # the final status before reusing or freeing the native buffers.
                cancelled = cancel(handle, c.byref(request))
                error = 0 if cancelled else last_error()
                complete = finish(handle, c.byref(request), c.byref(count), True)
                status = 0 if complete else last_error()
            if error not in (0, _ALREADY_COMPLETE):
                raise win_error(error)
            if status == _CANCELLED:
                return
            if status:
                raise win_error(status)
            check_notifications(buffer.raw[: count.value], matches)
        raise TrialProfileChanged
    finally:
        native.close(handle)
