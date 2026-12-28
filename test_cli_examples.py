import pytest

from . import simple_evals


@pytest.mark.parametrize("count", ["0", "-1"])
def test_reject_nonpositive_examples_before_setup(monkeypatch, capsys, count):
    monkeypatch.setattr("sys.argv", ["simple_evals", "--eval", "math", "--examples", count])
    with pytest.raises(SystemExit) as exc:
        simple_evals.main()
    assert exc.value.code == 2
    assert "--examples must be a positive integer" in capsys.readouterr().err


@pytest.mark.parametrize("args", [[], ["--examples", "1"]])
def test_valid_examples_reach_sampler_setup(monkeypatch, args):
    monkeypatch.setattr("sys.argv", ["simple_evals", "--eval", "math", *args])

    def stop_at_setup(*args, **kwargs):
        raise StopIteration

    monkeypatch.setattr(simple_evals, "ResponsesSampler", stop_at_setup)
    with pytest.raises(StopIteration):
        simple_evals.main()
