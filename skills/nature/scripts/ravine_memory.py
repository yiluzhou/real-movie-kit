"""Prints every two seconds how much main memory is left for all programs and how much the browser of ravine_film has
taken.

Two numbers in GB. Started and ended by ravine_film; alone: python kit.py run ravine_memory PROCESS_ID. The share of the
browser is only known on Windows.
"""

# kit: runs=python card=no

import ctypes, os, sys, time
from ctypes import wintypes as w

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

if os.name != 'nt':
    # other systems: what is available, without the share of the browser
    while True:
        try:
            kb = next((int(q.split()[1]) for q in open('/proc/meminfo') if q.startswith('MemAvailable')), 99 << 20)
        except OSError:
            kb = 99 << 20
        print('%.1f 0.0' % (kb / 2 ** 20), flush=True)
        time.sleep(2)
K, P = ctypes.WinDLL('kernel32'), ctypes.WinDLL('psapi')


class M(ctypes.Structure):
    _fields_ = [('n', w.DWORD),
        ('load', w.DWORD)] + [(x, ctypes.c_uint64) for x in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'ax')]


class C(ctypes.Structure):
    _fields_ = [('cb', w.DWORD),
        ('pf', w.DWORD)] + [(x, ctypes.c_size_t) for x in ('peak', 'ws', 'qp', 'q', 'qnp', 'qn', 'pagefile',
            'peakpf')]


class E(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('use', w.DWORD), ('pid', w.DWORD), ('heap', ctypes.c_size_t), ('mod', w.DWORD),
        ('th', w.DWORD), ('parent', w.DWORD), ('pri', ctypes.c_long), ('fl', w.DWORD), ('name', ctypes.c_char * 260)]


K.CreateToolhelp32Snapshot.restype = K.OpenProcess.restype = w.HANDLE
root = int(sys.argv[1])


def free():
    m = M()
    m.n = ctypes.sizeof(m)
    K.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.apf / 2 ** 30


def family():
    s, e, kids = K.CreateToolhelp32Snapshot(2, 0), E(), {}
    e.size = ctypes.sizeof(e)
    go = K.Process32First(w.HANDLE(s), ctypes.byref(e))
    while go:
        kids.setdefault(e.parent, []).append((e.pid, e.name))
        go = K.Process32Next(w.HANDLE(s), ctypes.byref(e))
    K.CloseHandle(w.HANDLE(s))
    todo, out = [root], []
    while todo:
        for pid, name in kids.get(todo.pop(), []):
            todo.append(pid)
            out += [pid] if b'chrome' in name.lower() else []
    return out


def used():
    n = 0
    for pid in family():
        h = K.OpenProcess(0x1010, False, pid)
        if h:
            c = C()
            c.cb = ctypes.sizeof(c)
            P.GetProcessMemoryInfo(w.HANDLE(h), ctypes.byref(c), c.cb)
            n += c.pagefile
            K.CloseHandle(w.HANDLE(h))
    return n / 2 ** 30


while True:
    try:
        print('%.1f %.1f' % (free(), used()), flush=True)
    except OSError:
        break
    time.sleep(2)
