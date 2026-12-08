"""Secrets kept in Windows Credential Manager (encrypted for this Windows user). Standard library only."""
import ctypes
from ctypes import wintypes

PREFIX = "market-desk/marwadi-xts/"
GENERIC = 1
PERSIST_LOCAL_MACHINE = 2
NOT_FOUND = 1168


class _CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
    ]


_adv = ctypes.WinDLL("advapi32", use_last_error=True)
_PCRED = ctypes.POINTER(_CREDENTIAL)
_adv.CredWriteW.argtypes = [_PCRED, wintypes.DWORD]
_adv.CredWriteW.restype = wintypes.BOOL
_adv.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(_PCRED)]
_adv.CredReadW.restype = wintypes.BOOL
_adv.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_adv.CredDeleteW.restype = wintypes.BOOL
_adv.CredFree.argtypes = [ctypes.c_void_p]


def save(name: str, value: str) -> None:
    raw = value.encode("utf-8")
    blob = (ctypes.c_ubyte * len(raw)).from_buffer_copy(raw)
    cred = _CREDENTIAL(Type=GENERIC, TargetName=PREFIX + name, CredentialBlobSize=len(raw),
                       CredentialBlob=blob, Persist=PERSIST_LOCAL_MACHINE, UserName="market-desk")
    if not _adv.CredWriteW(ctypes.byref(cred), 0):
        raise ctypes.WinError(ctypes.get_last_error())


def load(name: str) -> str | None:
    found = _PCRED()
    if not _adv.CredReadW(PREFIX + name, GENERIC, 0, ctypes.byref(found)):
        error = ctypes.get_last_error()
        if error == NOT_FOUND:
            return None
        raise ctypes.WinError(error)
    try:
        cred = found.contents
        return ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize).decode("utf-8")
    finally:
        _adv.CredFree(found)


def delete(name: str) -> None:
    if not _adv.CredDeleteW(PREFIX + name, GENERIC, 0):
        error = ctypes.get_last_error()
        if error != NOT_FOUND:
            raise ctypes.WinError(error)
