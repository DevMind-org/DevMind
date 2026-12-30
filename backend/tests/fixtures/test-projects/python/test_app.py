from app import discount_price


def test_discount_uses_percentage():
    assert discount_price(200, 25) == 150
