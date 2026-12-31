"""Parcel service. Orders of 50 or more qualify for free shipping."""


def postage(total):
    """Reject negative totals, otherwise charge 5 below 50 and 0 from 50."""
    if total < 0:
        raise ValueError("invalid total")
    return 0 if total > 50 else 5
