from pathlib import Path
from types import SimpleNamespace

from . import run_multilingual_mmlu as runner


def test_summary_keeps_language_and_sampler_names(monkeypatch, tmp_path):
    def fake_eval(*, num_examples, language):
        score = 0.75 if language == "FR-FR" else 0.25
        return lambda sampler: SimpleNamespace(metrics={}, score=score)

    def local_open(filename, mode):
        return (tmp_path / Path(filename).name).open(mode)

    monkeypatch.setattr(runner, "MMLUEval", fake_eval)
    monkeypatch.setattr(runner, "ChatCompletionSampler", lambda **kwargs: None)
    monkeypatch.setattr(runner, "OChatCompletionSampler", lambda **kwargs: None)
    monkeypatch.setattr(runner.common, "make_report", lambda result: "")
    monkeypatch.setattr(runner, "open", local_open, raising=False)
    monkeypatch.setattr(runner.pd.DataFrame, "to_markdown", lambda self: "")

    rows = runner.main()
    scores = {(r["sampler_name"], r["eval_name"]): r["metric"] for r in rows}
    assert scores["o3-mini_high", "mmlu_FR-FR"] == 0.75
    assert scores["o3-mini_high", "mmlu_EN-US"] == 0.25
    assert (tmp_path / "mmlu_FR-FR_o3-mini_high_DEBUG.json").exists()
