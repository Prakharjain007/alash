"""How many photos to send to Google Drive at once, measured while uploading (the same rules as the
web app's `uploads/pace.ts`): one more photo at a time has to earn its place in throughput, a rate
limit or a dropped connection halves the number, and new photos start at most three a second."""

import threading
import time

EXTRA_FILE_COST = 1.02
BURST = 4


class Pace:
    def __init__(self, start=3, low=2, high=8, per_second=3, settle=2.0, window=5.0, hold=60.0,
                 now=time.monotonic):
        self.limit, self.low, self.high = start, low, high
        self.per_second, self.settle, self.window, self.hold, self.now = per_second, settle, window, hold, now
        self._ready = threading.Condition()
        self._used = 0
        self._tokens, self._tokens_at = float(BURST), now()
        self._from, self._bytes, self._samples, self._full = now(), 0, 0, 0
        self._last = None  # (limit, score) of the previous window
        self._up = True
        self._hold_until = 0.0
        self._trouble_at = float("-inf")

    def take(self, stop):
        """Waits for a place on the line. False when `stop` (an Event) was set meanwhile."""
        with self._ready:
            while not stop.is_set():
                now = self.now()
                self._tokens = min(BURST, self._tokens + (now - self._tokens_at) * self.per_second)
                self._tokens_at = now
                if self._used < self.limit and self._tokens >= 1:
                    self._tokens -= 1
                    self._used += 1
                    return True
                self._ready.wait(0.2)
            return False

    def give(self):
        with self._ready:
            self._used -= 1
            self._ready.notify_all()

    def moved(self, count):
        with self._ready:
            now = self.now()
            if now - self._from < self.settle:
                return  # the last change is still taking effect
            self._bytes += count
            self._samples += 1
            self._full += self._used >= self.limit
            elapsed = now - self._from - self.settle
            if elapsed >= self.window:
                self._judge(self._bytes / elapsed, now)

    def _judge(self, rate, now):
        busy = self._full >= self._samples * 0.8
        self._restart_window(now)
        if not busy:
            self._last = None  # places stood empty: says nothing about the line
            return
        score = rate / EXTRA_FILE_COST ** self.limit
        before = self._last
        if before is None or before[0] == self.limit:
            self._last = (self.limit, score)
            if now >= self._hold_until:
                self._step(now)
            return
        if score > before[1] * 1.02 if self._up else score >= before[1] * 0.99:
            self._last = (self.limit, score)
            self._step(now)
        else:
            self._up = not self._up
            self._hold_until = now + self.hold
            self._last = None
            self._change(before[0])

    def _step(self, now):
        by = max(1, round(self.limit / 2)) if self._up else -1
        limit = min(self.high, max(self.low, self.limit + by))
        if limit == self.limit:
            self._up = not self._up
            self._hold_until = now + self.hold
        else:
            self._change(limit)

    def _change(self, limit):
        self.limit = limit
        self._ready.notify_all()

    def _restart_window(self, now):
        self._from, self._bytes, self._samples, self._full = now, 0, 0, 0

    def trouble(self):
        with self._ready:
            now = self.now()
            if now - self._trouble_at < 5:
                return  # one dropped line fails every photo at once: count it once
            self._trouble_at = now
            self._last, self._up = None, True
            self._hold_until = now + self.hold / 2
            self._restart_window(now)
            self._change(max(self.low, self.limit // 2))
