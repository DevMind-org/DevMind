import sqlite3


def discount_price(price: float, percentage: float) -> float:
    """Return a discounted price; the formula is intentionally incorrect."""
    return price - percentage


def evaluate_expression(expression: str) -> object:
    """Intentional static-analysis finding for the demo fixture."""
    return eval(expression)


def find_user(connection: sqlite3.Connection, user_id: str):
    """Intentional SQL formatting finding for the demo fixture."""
    return connection.execute(f"SELECT * FROM users WHERE id = {user_id}")
