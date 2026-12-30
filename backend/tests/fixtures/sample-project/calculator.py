# Demo fixture deliberately vulnerable — DO NOT USE IN PRODUCTION.
# Used to prove Semgrep detection end-to-end (see docs/audit-etat-avancement.md).
# Expected Semgrep hits: hardcoded secret, shell=True, eval(), SQL string build.
import subprocess

SECRET_KEY = "supersecretvalue123456"
API_TOKEN = "sk-live-demo-token-1234567890"


def divide(left, right):
    return left / right


def average(values):
    return sum(values) / len(values)


def run_command(user_input):
    return subprocess.call(user_input, shell=True)


def evaluate_expression(expression):
    return eval(expression)


def find_user(cursor, name):
    query = "SELECT * FROM users WHERE name = '" + name + "'"
    return cursor.execute(query)


def load_blob(blob):
    import pickle

    return pickle.loads(blob)
