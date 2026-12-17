"""Conservative CPU scheduling. No automatic downloads or hardware telemetry."""
import os
import time

PROFILES = ('Oszczędny', 'Zrównoważony', 'Wydajny')


def threads(profile='Zrównoważony', available=None):
    if available is None:
        count = getattr(os, 'process_cpu_count', os.cpu_count)() or 2
        try:
            count = min(count, len(os.sched_getaffinity(0)))
        except (AttributeError, OSError):
            pass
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
