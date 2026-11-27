import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import ValidationError

from schema import Extracted

load_dotenv()

MODEL = "gemini-2.5-flash"   # check the current model name in Google's docs
MAX_ATTEMPTS = 3
PROMPT_PATH = Path(__file__).parent / "prompts" / "extract.txt"


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def msg(role: str, text: str) -> types.Content:
    return types.Content(role=role, parts=[types.Part(text=text)])


def extract(text: str) -> Extracted | None:
    client = genai.Client()  # reads GEMINI_API_KEY
    system_prompt = PROMPT_PATH.read_text()
    messages = [msg("user", f"<text>\n{text}\n</text>")]

    for attempt in range(1, MAX_ATTEMPTS + 1):
        log(f"Attempt {attempt}/{MAX_ATTEMPTS}")
        resp = client.models.generate_content(
            model=MODEL,
            contents=messages,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                response_schema=Extracted,
                temperature=0,
            ),
        )
        raw = resp.text or ""
        try:
            return Extracted.model_validate_json(raw)
        except ValidationError as e:
            log(f"Validation failed:\n{e}")
            # send the model its own reply plus the error
            messages.append(msg("model", raw))
            messages.append(msg("user",
                f"Your reply failed validation:\n{e}\nReturn corrected JSON only."))
    return None


def main() -> None:
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        log("Error: no input text. Usage: uv run extract.py \"your text\"")
        sys.exit(1)

    try:
        result = extract(sys.argv[1])
    except Exception as e:  # network, auth, quota
        log(f"API error: {e}")
        sys.exit(2)

    if result is None:
        log(f"Error: no valid output after {MAX_ATTEMPTS} attempts.")
        sys.exit(1)

    print(result.model_dump_json(indent=2))  # the ONLY thing on stdout


if __name__ == "__main__":
    main()