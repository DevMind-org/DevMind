def display_user(user):
    return "User: " + user["name"]


def has_admin_access(user):
    return user["role"] == "admin"
