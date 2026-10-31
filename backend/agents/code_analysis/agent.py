from pathlib import Path

from models.serving.client import generate


async def analyze_file(file_path: str) -> str:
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
    response = await generate(prompt)
    return response.text
