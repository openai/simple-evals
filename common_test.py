from .common import map_with_progress


def test_map_with_progress_empty():
    assert map_with_progress(lambda x: x, []) == []


def test_map_with_progress_non_empty():
    assert map_with_progress(lambda x: x + 1, [1, 2, 3], pbar=False) == [2, 3, 4]
