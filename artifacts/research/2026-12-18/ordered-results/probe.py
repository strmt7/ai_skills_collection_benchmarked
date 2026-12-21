"""Observe result lifetime after a caller retains a failure for later reporting."""

import gc
import importlib.util
import json
import sys
import threading
import weakref


class Payload:
    def __init__(self):
        self.body = bytearray(1024 * 1024)


def observe(ordered_window, failure):
    references = []
    done = threading.Event()

    def work(i):
        if i == 0 and failure == "worker":
            raise LookupError("worker")
        obj = Payload()
        references.append(weakref.ref(obj))
        if i == 4:
            done.set()
        return obj

    def inputs():
        yield from range(5)
        if not done.wait(timeout=5):
            raise TimeoutError("work did not finish")
        if failure == "source":
            raise LookupError("source")

    def run():
        try:
            with ordered_window(work, inputs(), workers=1, window=6) as results:
                next(results)
        except LookupError as exc:
            assert exc.args == (failure,)
            return exc
        assert failure == "close"
        return None

    retained = run()
    gc.collect()
    alive = sum(ref() is not None for ref in references)
    del retained
    gc.collect()
    assert all(r() is None for r in references)
    return dict(produced=len(references), retained=alive)


def source_alive(ordered_window):
    class Source(list):
        pass

    def fail(_):
        raise LookupError("error")

    def capture(source):
        with ordered_window(fail, source, workers=1, window=1) as stream:
            del source
            next(stream)

    def run():
        source = Source([1, 2])
        ref = weakref.ref(source)
        try:
            capture(source)
        except LookupError as exc:
            del source
            return ref, exc

    ref, saved = run()
    gc.collect()
    held = ref() is not None
    del saved
    gc.collect()
    assert ref() is None
    return held


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location("ordered_window", sys.argv[1])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    print(
        json.dumps(
            dict(
                source_alive=source_alive(module.ordered_window),
                outcomes={mode: observe(module.ordered_window, mode) for mode in ("worker", "source", "close")},
            )
        )
    )
