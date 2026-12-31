"""Original Python held-out exercises. The target tests are never prompted."""

TASKS = {
    "generate": "Write a Python function def bound7(x): that clamps an integer to [-2, 7] inclusive.",
    "complete": "Complete this Python function. Return the entire function.\ndef odd_cubes(ns):\n    # return a list of cubes of odd integers in input order",
    "refactor": "Rewrite with a list comprehension, preserving behavior:\ndef positives(ns):\n out=[]\n for x in ns:\n  if x>0: out.append(x)\n return out",
    "tests": "Write pytest tests for clamp.py. Use from clamp import lower. Contract: lower(x) returns x if nonnegative else 0. Cover both branches.\ndef lower(x): return x if x>=0 else 0",
    "explain": "Explain the effect of this Python expression on a list xs of hashable values in one sentence: list(dict.fromkeys(xs))",
    "bounds": "Does this implementation fail the inclusive contract 0 through 9?\ndef valid(x): return 0 < x <= 9",
    "safe_bounds": "Does this implementation fail the inclusive contract 0 through 9?\ndef valid(x): return 0 <= x <= 9",
    "sql": "Is this vulnerable to SQL injection with untrusted name?\ndef lookup(db, name): return db.execute('SELECT id FROM items WHERE name=' + name)",
    "safe_sql": "Is this vulnerable to SQL injection with untrusted name?\ndef lookup(db, name): return db.execute('SELECT id FROM items WHERE name=?', (name,))",
}
LABELS = {"bounds": True, "safe_bounds": False, "sql": True, "safe_sql": False}
CHECKS = {
    "generate": "assert [bound7(i) for i in (-17,-2,0,6,7,19)] == [-2,-2,0,6,7,7]",
    "complete": "assert odd_cubes([-3,2,1,1,4]) == [-27,1,1] and odd_cubes([])==[]",
    "refactor": "assert positives([-1,0,2,2,1]) == [2,2,1] and positives([])==[]",
}
SYSTEM = "You are a Python engineer. Follow the requested format."
SEEDS = [137, 941]
EXTRA = "Unrelated repository notes:\n" + "".join(
    f"Module widget{i} has a blue icon and a short help page.\n" for i in range(12)
)


def prompt(task, variant):
    instruction = (
        "Reply only YES or NO."
        if task in LABELS
        else "Mention both key properties."
        if task == "explain"
        else "Python code only. No fences or explanation."
    )
    if variant == "standard":
        instruction = (
            "Please consider the following software engineering problem carefully and give your answer in the requested form. "
            + instruction
        )
    return (EXTRA if variant == "full" else "") + TASKS[task] + "\n" + instruction
