from rates import postage


def test_paid():
    assert postage(10) == 5
