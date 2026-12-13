"""Small in-memory sliding-window rate limiter (one process; fine for gunicorn --workers 1)."""
import ipaddress
import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, limit, window_seconds, clock=time.monotonic):
        self.limit, self.window, self.clock = int(limit), float(window_seconds), clock
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def _trim(self, key, now):
        dq = self._hits[key]
        while dq and dq[0] <= now - self.window:
            dq.popleft()
        return dq

    def _cleanup(self, now):
        if len(self._hits) > 20000:                      # keep memory bounded
            for k in [k for k, dq in self._hits.items() if not dq or dq[-1] <= now - self.window]:
                del self._hits[k]

    def is_blocked(self, key):
        with self._lock:
            now = self.clock()
            return len(self._trim(key, now)) >= self.limit

    def hit(self, key):
        with self._lock:
            now = self.clock()
            self._cleanup(now)
            self._trim(key, now).append(now)

    def allow(self, key):
        """Count this request and say whether it may go ahead."""
        with self._lock:
            now = self.clock()
            self._cleanup(now)
            dq = self._trim(key, now)
            if len(dq) >= self.limit:
                return False
            dq.append(now)
            return True

    def retry_after(self, key):
        with self._lock:
            now = self.clock()
            dq = self._trim(key, now)
            return max(1, int(self.window - (now - dq[0]))) if dq else 1


def is_public_ip(value):
    """False for loopback / private / unparsable addresses (a sign that a proxy hides the real client)."""
    try:
        ip = ipaddress.ip_address(value)
    except (ValueError, TypeError):
        return False
    return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_unspecified)
