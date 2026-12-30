"""Run AIR on a private, never activated Windows desktop, including SDK dialogs."""

import ctypes as ct
from ctypes import wintypes as wt
import os
import subprocess
import uuid


class Startup(ct.Structure):
    _fields_ = [
        ("cb", wt.DWORD), ("reserved", wt.LPWSTR), ("desktop", wt.LPWSTR), ("title", wt.LPWSTR),
        ("geometry", wt.DWORD * 7), ("flags", wt.DWORD), ("show", wt.WORD),
        ("reservedSize", wt.WORD), ("reservedPtr", ct.c_void_p),
        ("stdin", wt.HANDLE), ("stdout", wt.HANDLE), ("stderr", wt.HANDLE),
    ]


class Process(ct.Structure):
    _fields_ = [("process", wt.HANDLE), ("thread", wt.HANDLE),
                ("pid", wt.DWORD), ("tid", wt.DWORD)]


def _bind(dll, name, result, *args):
    f = getattr(dll, name)
    f.argtypes, f.restype = args, result
    return f


def run_air(command, *, cwd, timeout, on_start=None):
    """Fail closed. Do not fall back to the interactive desktop on startup errors."""
    if os.name != "nt":
        raise RuntimeError("The isolated AIR test launcher requires Windows")
    user = ct.WinDLL("user32", use_last_error=True)
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    desktop = _bind(user, "CreateDesktopW", wt.HDESK, wt.LPCWSTR, wt.LPCWSTR, ct.c_void_p,
                    wt.DWORD, wt.DWORD, ct.c_void_p)
    close_desktop = _bind(user, "CloseDesktop", wt.BOOL, wt.HDESK)
    create = _bind(kernel, "CreateProcessW", wt.BOOL, wt.LPCWSTR, wt.LPWSTR,
                   ct.c_void_p, ct.c_void_p, wt.BOOL, wt.DWORD, ct.c_void_p, wt.LPCWSTR,
                   ct.POINTER(Startup), ct.POINTER(Process))
    close = _bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
    wait = _bind(kernel, "WaitForSingleObject", wt.DWORD, wt.HANDLE, wt.DWORD)
    terminate = _bind(kernel, "TerminateProcess", wt.BOOL, wt.HANDLE, wt.UINT)
    exit_code = _bind(kernel, "GetExitCodeProcess", wt.BOOL, wt.HANDLE, ct.POINTER(wt.DWORD))
    name = "LalCampaign_" + uuid.uuid4().hex
    # DESKTOP_CREATEWINDOW | DESKTOP_READOBJECTS | DESKTOP_WRITEOBJECTS
    handle = desktop(name, None, None, 0, 0x83, None)
    if not handle:
        raise ct.WinError(ct.get_last_error())
    try:
        info = Startup(cb=ct.sizeof(Startup), desktop=name, flags=1, show=0)  # SW_HIDE
        proc = Process()
        line = ct.create_unicode_buffer(subprocess.list2cmdline(command))
        if not create(os.fspath(command[0]), line, None, None, False,
                      subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
                      None, os.fspath(cwd), ct.byref(info), ct.byref(proc)):
            raise ct.WinError(ct.get_last_error())
        try:
            if on_start:
                on_start(proc.pid, proc.tid, name)
            result = wait(proc.process, int(timeout * 1000))
            if result == 258:
                raise subprocess.TimeoutExpired(command, timeout)
            status = wt.DWORD()
            if result or not exit_code(proc.process, ct.byref(status)):
                raise ct.WinError(ct.get_last_error())
            if status.value:
                raise subprocess.CalledProcessError(status.value, command)
        finally:
            if wait(proc.process, 0) == 258:
                terminate(proc.process, 1)
                wait(proc.process, 5000)
            close(proc.thread)
            close(proc.process)
    finally:
        close_desktop(handle)
