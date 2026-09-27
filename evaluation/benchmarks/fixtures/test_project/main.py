from calculator import divide, calculate_average
from user import get_user_role, get_user_name


def main():
    user = {
        "name": "Ilyass",
        "role": "admin"
    }

    print("User:", get_user_name(user))
    print("Role:", get_user_role(user))

    print("Division:", divide(10, 2))
    print("Average:", calculate_average([10, 20, 30]))


if __name__ == "__main__":
    main()