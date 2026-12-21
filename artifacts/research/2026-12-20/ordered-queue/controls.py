"""Check object lifetime before releasing active calls, then verify every worker stops."""

import gc
import json
import runpy
import sys
import threading
import weakref
from itertools import product

ordered_window = runpy.run_path("included/improved/skills/python-ordered-work/scripts/ordered_window.py")[
    "ordered_window"
]


class Payload:
    def __init__(self):
        self.data = bytearray(65536)


def trial(workers, queued, stop):
    ready = threading.Barrier(workers + 1, timeout=10)
    release = threading.Event()
    refs = []
    threads = set()
    lock = threading.Lock()
    unexpected = threading.Event()

    def produce(index):
        if index <= workers:
            return index
        if not refs:
            ready.wait()
        if len(refs) == queued:
            raise LookupError("source")
        item = Payload()
        refs.append(weakref.ref(item))
        return item

    def work(item):
        with lock:
            threads.add(threading.current_thread())
        if isinstance(item, Payload):
            unexpected.set()
        elif item:
            ready.wait()
            if not release.wait(15):
                unexpected.set()
        elif stop == "worker":
            raise LookupError("worker")
        return item

    size = workers + queued + 1
    source = map(produce, range(size + int(stop == "source")))
    with ordered_window(work, source, workers=workers, window=size + 1) as stream:
        try:
            if stop == "close":
                assert next(stream) == 0
                stream.close()
            else:
                try:
                    next(stream)
                except LookupError as exc:
                    assert str(exc) == stop
                else:
                    raise AssertionError("missing failure")
            gc.collect()
            assert len(refs) == queued and all(thread.is_alive() for thread in threads)
            retained = sum(ref() is not None for ref in refs)
        finally:
            release.set()
    assert not unexpected.is_set()
    assert len(threads) == workers and not any(thread.is_alive() for thread in threads)
    assert all(ref() is None for ref in refs)
    return retained


if __name__ == "__main__":
    runs = [trial(*args) for args in product((1, 2, 4), (1, 8, 32), ("close", "worker", "source"))]
    print(json.dumps(dict(trials=len(runs), retained=sum(runs), peak_retained=max(runs))), file=sys.stderr)
