# Demo fixture deliberately vulnerable — DO NOT USE IN PRODUCTION.
# See calculator.py header. Expected: hardcoded secret patterns only.


def display_user(user):
    return "User: " + user["name"]


def has_admin_access(user):
    return user["role"] == "admin"
