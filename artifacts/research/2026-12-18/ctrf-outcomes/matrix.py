import itertools
import os

import pytest


@pytest.fixture
def result(request):
    if request.param == "E":
        raise RuntimeError("setup failed")
    return request.param


def case(outcomes):
    @pytest.mark.parametrize("result", list(outcomes), indirect=True, ids=list("abc"[: len(outcomes)]))
    def test_outcome(result):
        if result == "S":
            pytest.skip("skipped")
        assert result != "F"

    return test_outcome


for sequence in itertools.product("PFSE", repeat=int(os.environ["WIDTH"])):
    globals()["test_" + "".join(sequence)] = case(sequence)
