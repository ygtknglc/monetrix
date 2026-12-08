import pytest

from app.documents.embed import EmbeddingUnavailable, LocalEmbedder


def test_no_texts_need_no_model():
    assert LocalEmbedder(model="does-not/exist").embed([]) == []


def test_a_model_that_cannot_load_is_reported(tmp_path):
    with pytest.raises(EmbeddingUnavailable):
        LocalEmbedder(model="does-not/exist", cache_dir=str(tmp_path)).embed(["kira"])
