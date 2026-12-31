"""Conservative CPU scheduling. No automatic downloads or hardware telemetry."""
import os
import time

PROFILES = ('Oszczędny', 'Zrównoważony', 'Wydajny')


def ram_bytes():
    """Report physical memory locally. Zero means no reliable reading."""
    try:
        if os.name == 'nt':
            import ctypes
            class Memory(ctypes.Structure):
                _fields_ = [('size', ctypes.c_uint32), ('load', ctypes.c_uint32),
                            ('physical', ctypes.c_uint64), ('rest', ctypes.c_uint64 * 6)]
            status = Memory()
            status.size = ctypes.sizeof(Memory)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return status.physical
        elif hasattr(os, 'sysconf'):
            return os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')
    except (ValueError, OSError, AttributeError):
        pass
    return 0


def threads(profile='Zrównoważony', available=None):
    if available is None:
        count = getattr(os, 'process_cpu_count', os.cpu_count)() or 2
        try:
            count = min(count, len(os.sched_getaffinity(0)))
        except (AttributeError, OSError):
            pass
        if profile != 'Wydajny' and 0 < ram_bytes() < 12*1024**3:
            return max(1, min(1 if profile == 'Oszczędny' else 2, count-1))
    else:
        count = available
    # Memory bandwidth often limits token generation well before all logical CPUs.
    if profile == 'Oszczędny':
        return max(1, min(3, count//2))
    if profile == 'Wydajny':
        return max(1, min(12, count-1))
    return max(1, min(8, count-1))


class Pace:
    """Estimate time only after a completed, saved writing step in this session."""
    def __init__(self, total, clock=time.monotonic):
        self.total = total
        self.clock = clock
        self.started = clock()
        self.words = 0

    def saved(self, words, completed):
        self.words += words
        elapsed = self.clock()-self.started
        if not self.words or elapsed < 1:
            return ''
        rate = self.words*60/elapsed
        msg = f'{completed} z {self.total} rozdziałów · ok. {rate:.0f} słów/min'
        if completed < self.total:
            minutes = elapsed/60*(self.total-completed)/completed
            msg += ' · pozostało ' + ('poniżej minuty' if minutes<1 else f'ok. {round(minutes)} min')
        return msg

def capacity():
    """Memory currently available without swapping, or zero when unknown."""
    try:
        if os.name=='nt':
            import ctypes
            class Status(ctypes.Structure):
                _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32),
                          ('total',ctypes.c_uint64),('available',ctypes.c_uint64),
                          ('rest',ctypes.c_uint64*5)]
            info=Status()
            info.size=ctypes.sizeof(info)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
                return info.available
        elif os.path.isfile('/proc/meminfo'):
            with open('/proc/meminfo',encoding='ascii') as f:
                for line in f:
                    if line.startswith('MemAvailable:'):return int(line.split()[1])*1024
    except (OSError,ValueError,AttributeError):pass
    return 0

def automatic():
    cores=getattr(os,'process_cpu_count',os.cpu_count)() or 2
    if cores<=4 or 0<ram_bytes()<=8*1024**3 or 0<capacity()<4*1024**3:return PROFILES[0]
    return PROFILES[1]
