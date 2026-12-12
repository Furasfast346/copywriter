from app.evaluate import offline_cases


def test_offline_regression_cases():
    rows = offline_cases()
    assert len(rows) == 4
    assert all(row["passed"] for row in rows)
