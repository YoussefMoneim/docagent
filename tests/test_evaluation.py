def test_counts_abstentions_and_false_suggestions():
    from evaluation.compare import score

    rows = [
        {"expected": "unknown", "m": "total"},
        {"expected": "date", "m": "unknown"},
        {"expected": "total", "m": "total"},
        {"expected": "unknown", "m": "unknown"},
    ]
    assert score(rows, "m") == {"correct": 2, "wrong_suggestions": 1, "missed": 1}
