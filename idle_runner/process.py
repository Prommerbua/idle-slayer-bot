"""Process plumbing: starting Idle Slayer Bot's own sub-commands (the bot, the black box) as child processes,
stopping them without POSIX signals (Windows has no SIGINT for a child), and one bot at a time."""
import _thread
import socket
import sys
import threading
from collections.abc import Callable
from typing import IO

INSTANCE_NAME = r"Local\IdleSlayerBot"  # Windows: mutex held by the running bot
INSTANCE_PORT = 52671  # elsewhere: held on 127.0.0.1 by the running bot
ERROR_ALREADY_EXISTS = 183


def self_command(*args: str) -> list[str]:
    """argv that runs `idle_runner <args>`: the exe itself when frozen (PyInstaller), else `python -m`."""
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    return [sys.executable, "-m", "idle_runner", *args]


def stop_on_stdin_eof(stream: IO[str], stop: Callable[[], None] = _thread.interrupt_main,
                      commands: dict[str, Callable[[], None]] | None = None) -> threading.Thread:
    """Call `stop` once `stream` ends: the parent closed the pipe, or died. The default raises
    KeyboardInterrupt in the main thread, the same path as Ctrl+C, which releases every held key.
    A line that names one of `commands` (the window's "check-settings") runs it; other lines are ignored."""
    commands = commands or {}

    def watch() -> None:
        for line in stream:
            action = commands.get(line.strip())
            if action:
                action()
        stop()

    thread = threading.Thread(target=watch, name="stdin-watch", daemon=True)
    thread.start()
    return thread


class _Mutex:
    def __init__(self, handle: int, close_handle: Callable[[int], object]) -> None:
        self._handle, self._close_handle = handle, close_handle

    def close(self) -> None:
        if self._handle:
            self._close_handle(self._handle)
            self._handle = 0


def single_instance(name: str = INSTANCE_NAME, port: int = INSTANCE_PORT) -> _Mutex | socket.socket | None:
    """Something to hold (`close()` releases it) while this bot runs; None if another bot holds it. Two bots
    would fight over the same keys and clicks. The OS releases it when the process ends, however.
    Windows: a named mutex. A port there failed: Hyper-V/WSL reserve port ranges at boot (52655-52754 held
    52671 on 2026-11-30), and the refused bind read as "another bot is already running"."""
    if sys.platform == "win32":
        return _hold_mutex(name)
    return _hold_port(port)


def _hold_mutex(name: str) -> _Mutex | None:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return _Mutex(handle, kernel32.CloseHandle)


def _hold_port(port: int) -> socket.socket | None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        sock.close()
        return None
    return sock
