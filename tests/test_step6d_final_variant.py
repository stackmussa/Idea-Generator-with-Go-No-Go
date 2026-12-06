"""Focused checks for the pinned, opt-in final Q8 model variant."""

import pytest

from services.scorer.ollama import (
    FINAL,
    FINAL_TAG,
    TAG,
    TRIAL_TAG,
    OllamaQwen,
    OllamaSettings,
)


def test_final_tag_is_pinned_without_changing_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SCORER_MODEL_VARIANT", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL_TAG", raising=False)
    assert OllamaSettings.from_env().tag == TAG
    runtime = OllamaQwen(OllamaSettings(tag=FINAL_TAG))
    assert runtime.expected_digest == FINAL["digest"]
    assert runtime.expected_size == FINAL["size_bytes"]
    assert runtime.metadata["fine_tuned"] is True
    runtime.close()


@pytest.mark.parametrize(
    ("variant", "expected"),
    [("base", TAG), ("trial", TRIAL_TAG), ("final", FINAL_TAG)],
)
def test_environment_variant_selects_only_its_pinned_tag(
    monkeypatch: pytest.MonkeyPatch, variant: str, expected: str
) -> None:
    monkeypatch.setenv("SCORER_MODEL_VARIANT", variant)
    monkeypatch.delenv("OLLAMA_MODEL_TAG", raising=False)
    assert OllamaSettings.from_env().tag == expected


def test_final_variant_rejects_an_unpinned_tag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SCORER_MODEL_VARIANT", "final")
    monkeypatch.setenv("OLLAMA_MODEL_TAG", TRIAL_TAG)
    with pytest.raises(ValueError, match="does not match"):
        OllamaSettings.from_env()
