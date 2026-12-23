from pathlib import Path
from types import SimpleNamespace

import pytest

from . import run_multilingual_mmlu as runner


@pytest.mark.parametrize("missing_read", [False, True])
def test_summary_keeps_language_and_sampler_names(monkeypatch, tmp_path, missing_read):
    filename_to_skip = "mmlu_FR-FR_o3-mini_high_DEBUG.json"
    tables = []

    def fake_eval(*, num_examples, language):
        score = 0.75 if language == "FR-FR" else 0.25
        return lambda sampler: SimpleNamespace(metrics={}, score=score)

    def local_open(filename, mode):
        path = tmp_path / Path(filename).name
        if missing_read and mode.startswith("r") and path.name == filename_to_skip:
            raise FileNotFoundError(path)
        return path.open(mode)

    monkeypatch.setattr(runner, "MMLUEval", fake_eval)
    monkeypatch.setattr(runner, "ChatCompletionSampler", lambda **kwargs: None)
    monkeypatch.setattr(runner, "OChatCompletionSampler", lambda **kwargs: None)
    monkeypatch.setattr(runner.common, "make_report", lambda result: "")
    monkeypatch.setattr(runner, "open", local_open, raising=False)
    monkeypatch.setattr(runner.pd.DataFrame, "to_markdown", lambda self: tables.append(self) or "")

    rows = runner.main()
    scores = {(r["sampler_name"], r["eval_name"]): r["metric"] for r in rows}
    assert (tmp_path / filename_to_skip).exists()
    assert scores["o3-mini_high", "mmlu_EN-US"] == 0.25
    assert scores["o3-mini_low", "mmlu_FR-FR"] == 0.75

    (table,) = tables
    target = ("o3-mini_high", "mmlu_FR-FR")
    assert table.shape == (7, 15)
    assert table.isna().sum().sum() == int(missing_read)
    if missing_read:
        assert target not in scores
        assert runner.pd.isna(table.loc[target[0], ("metric", target[1])])
    else:
        assert scores[target] == 0.75
