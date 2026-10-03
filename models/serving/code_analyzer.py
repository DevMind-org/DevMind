from pathlib import Path

from models.serving.ollama_client import generate


def analyze_file(file_path: str):
    path = Path(file_path)

    code = path.read_text()

    prompt = f"""
                You are a code analysis assistant.

                Analyze this Python code.

                Return ONLY these sections:

                BUGS:
                - Real bugs only.
                - Explain the problem and give a correct fix.

                SECURITY:
                - Only report genuine security vulnerabilities.
                - If there are none, write "None".

                CODE QUALITY:
                - Code smells, maintainability, typing, edge cases, etc.

                Keep the answer under 200 words.
                Do not invent issues.
                Do not classify numerical precision or code quality problems as security vulnerabilities.

                File: {path.name}

                Code:
                ```python
                {code}

                """
    return generate(prompt)