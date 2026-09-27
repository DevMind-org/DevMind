from pathlib import Path

from models.serving.ollama_client import generate


def analyze_file(file_path: str):
    path = Path(file_path)

    code = path.read_text()

    prompt = f"""
            You are a software engineering assistant.

            Analyze the following Python code.

            Find:
            1. Bugs
            2. Security issues
            3. Code smells
            4. Possible improvements

            For each issue, explain:
            - What is wrong
            - Why it is a problem
            - How to fix it

            File: {path.name}

            Code:
            ```python
            {code}
        """
    return generate(prompt)