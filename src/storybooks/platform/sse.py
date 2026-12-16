import threading
import time
from collections import OrderedDict, deque

from .ports import check


class EventHub:
    def __init__(self):
        self.cv = threading.Condition()
        self.serial = 0

    def notify(self):
        with self.cv:
            self.serial += 1
            self.cv.notify_all()

    def wait(self, serial, timeout):
        with self.cv:
            return self.cv.wait_for(lambda: self.serial != serial, timeout)


class Probes:
    def __init__(self, limit):
        self.limit = limit
        self.log = OrderedDict()
        self.lock = threading.Lock()

    def charge(self, ip):
        with self.lock:
            t = time.monotonic()
            q = self.log.setdefault(ip, deque())
            self.log.move_to_end(ip)
            if len(self.log) > 4096:
                self.log.popitem(last=False)
            while q and q[0] <= t - 60:
                q.popleft()
            check(len(q) < self.limit, 429, "probe_limit")
            q.append(t)
