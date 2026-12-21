"""Compare read-ahead behavior at each input pull, including partial consumption."""

import json
import runpy
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

ordered_window = runpy.run_path("included/improved/skills/python-ordered-work/scripts/ordered_window.py")[
    "ordered_window"
]


def run(method, limit, count, take):
    delivered = []
    lead = []

    def source():
        for i in range(count):
            lead.append(i + 1 - len(delivered))
            yield i // 2

    def consume(it):
        for _ in range(take):
            delivered.append(next(it))

    if method == "window":
        with ordered_window(str, source(), workers=1, window=limit) as stream:
            consume(stream)
    else:
        with ThreadPoolExecutor(1) as pool:
            stream = pool.map(str, source(), buffersize=limit)
            try:
                consume(stream)
            finally:
                stream.close()
    assert delivered == [str(i // 2) for i in range(take)]
    peak = max(lead, default=0)
    if method == "window":
        assert peak <= limit
    return dict(method=method, limit=limit, count=count, take=take, peak=peak, pulls=len(lead))


def main():
    before = set(threading.enumerate())
    records = []
    for limit in (1, 2, 4, 8):
        for count in (0, 1, 2, 3, 5, 9, 17):
            for take in sorted({min(count, 1), count}):
                for method in ["window", "map"] if sys.version_info >= (3, 14) else ["window"]:
                    records.append(run(method, limit, count, take))
    assert set(threading.enumerate()) == before
    print(json.dumps(dict(version=sys.version.split()[0], records=records)))


if __name__ == "__main__":
    main()
