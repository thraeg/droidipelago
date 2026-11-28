"""Prints name, version string and sha256 of each libretro core given on the command line.

The version string is what the core itself reports (retro_get_system_info) and normally ends in the
git commit it was built from.  Usage: python3 core-versions.py <core.so>...
"""
import ctypes
import hashlib
import os
import sys


class Info(ctypes.Structure):
    _fields_ = [("library_name", ctypes.c_char_p), ("library_version", ctypes.c_char_p),
                ("valid_extensions", ctypes.c_char_p), ("need_fullpath", ctypes.c_bool),
                ("block_extract", ctypes.c_bool)]


for path in sys.argv[1:]:
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    try:
        lib = ctypes.CDLL(os.path.abspath(path))
        info = Info()
        lib.retro_get_system_info(ctypes.byref(info))
        name, ver = info.library_name.decode(), info.library_version.decode()
    except Exception as e:  # noqa: BLE001
        name, ver = "?", "could not load: %s" % e
    print("%s|%s|%s|%s" % (os.path.basename(path), name, ver, sha))
