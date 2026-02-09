from pathlib import Path


def load_prompt(filename: str) -> str:
    prompt_path = Path(__file__).resolve().parent / filename
    try:
        return prompt_path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return f"PROMPT NOT FOUND: {prompt_path}"
