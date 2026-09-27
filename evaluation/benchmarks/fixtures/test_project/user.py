def get_user_role(user):
    if user["role"] == "admin":
        return "admin"
    return "user"


def get_user_name(user):
    return user["name"]