"""C++ çekirdeğine köprü. `clean` ve `light`, Python sürümleriyle aynı biçimde çağrılır.

Önce bir kez derlenmesi gerekir: python -m skysearcher.build
"""
import ctypes
import sys
from pathlib import Path

import numpy as np

from .evaluate import Candidate
from .lightcurve import LightCurve

LIBRARY = Path(__file__).with_name("_native.dll" if sys.platform == "win32" else "_native.so")
CAPACITY = 16  # bir yıldızdan en çok 8 aday çıkar

_doubles = np.ctypeslib.ndpointer(np.float64, flags="C")
_ints = np.ctypeslib.ndpointer(np.int32, flags="C")


class _Star(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in ("period_min", "period_max", "radius", "mass")]


class _Candidate(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in ("score", "period", "t0", "duration", "snr", "radius")]


_loaded = None


def library():
    """Derlenmiş çekirdek. İlk kullanımda yüklenir."""
    global _loaded
    if _loaded is None:
        if not LIBRARY.exists():
            raise RuntimeError("C++ çekirdeği derlenmemiş. Önce şunu çalıştır: python -m skysearcher.build")
        lib = ctypes.CDLL(str(LIBRARY))
        answer = [ctypes.POINTER(_Star), ctypes.POINTER(_Candidate), ctypes.c_int]
        lib.sky_clean.argtypes = [ctypes.c_int, _doubles, _doubles, _ints, _doubles, _doubles, _doubles, _ints]
        lib.sky_search.argtypes = [ctypes.c_int, _doubles, _doubles, _doubles, *answer]
        lib.sky_scan.argtypes = [ctypes.c_int, _doubles, _doubles, _ints, *answer]
        _loaded = lib
    return _loaded


def _column(values, kind=np.float64):
    return np.ascontiguousarray(values, kind)


def _find(function, star, *columns):
    out = (_Candidate * CAPACITY)()
    star = _Star(*(star[name] for name, _ in _Star._fields_))
    count = function(len(columns[0]), *columns, ctypes.byref(star), out, CAPACITY)
    return [Candidate(c.score, c.period, c.t0, c.duration, c.snr, c.radius) for c in out[:count]]


def clean(raw):
    """lightcurve.clean ile aynı iş."""
    n = len(raw.time)
    time, flux, error, segment = np.empty(n), np.empty(n), np.empty(n), np.empty(n, np.int32)
    count = library().sky_clean(
        n, _column(raw.time), _column(raw.flux), _column(raw.segment, np.int32), time, flux, error, segment
    )
    return LightCurve(time[:count], flux[:count], segment[:count], error[:count])


def light(lc, star):
    """light.light ile aynı iş: temizlenmiş eğride gezegen adayları."""
    return _find(library().sky_search, star, _column(lc.time), _column(lc.flux), _column(lc.error))


def scan(raw, star):
    """Ham eğriden adaylara: temizleme ve arama birlikte."""
    return _find(library().sky_scan, star, _column(raw.time), _column(raw.flux), _column(raw.segment, np.int32))
