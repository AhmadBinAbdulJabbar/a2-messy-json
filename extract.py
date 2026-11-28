import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv
from google.genai.errors import APIError as GeminiAPIError
from groq import APIError as GroqAPIError
from pydantic import ValidationError

from schema import Extracted

load_dotenv()

MAX_ATTEMPTS = 3
REQUEST_TIMEOUT_SECONDS = 10
PROMPT_PATH = Path(__file__).parent / "prompts" / "extract.txt"

# Override in .env if a model gets retired. Check Groq's models page for current names.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


def log(msg: str) -> None:
    """Write progress and errors to stderr so stdout stays valid JSON."""
    print(msg, file=sys.stderr)


# Messages use one neutral format: {"role": "user" | "assistant", "content": str}.
# Each provider function converts it to what its own SDK expects.

def call_gemini(system: str, messages: list[dict]) -> str:
    """Ask Gemini for a response that follows the Extracted schema."""
    from google import genai
    from google.genai import types

    client = genai.Client(
        http_options=types.HttpOptions(
            timeout=REQUEST_TIMEOUT_SECONDS * 1000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )  # Reads GEMINI_API_KEY and times out after 10 seconds.
    contents = [
        types.Content(
            role="model" if m["role"] == "assistant" else "user",
            parts=[types.Part(text=m["content"])],
        )
        for m in messages
    ]
    resp = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=Extracted,
            temperature=0,
        ),
    )
    return resp.text or ""


def call_groq(system: str, messages: list[dict]) -> str:
    """Ask Groq for JSON, including our schema in the system instructions."""
    from groq import Groq

    client = Groq(timeout=REQUEST_TIMEOUT_SECONDS, max_retries=0)  # Reads GROQ_API_KEY.
    schema = json.dumps(Extracted.model_json_schema())
    full_system = (
        system
        + "\n\nReply with JSON only, matching this JSON schema:\n"
        + schema
    )
    resp = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "system", "content": full_system}, *messages],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return resp.choices[0].message.content or ""


# Order matters: first one is preferred, the rest are fallbacks.
PROVIDERS = [
    ("gemini", "GEMINI_API_KEY", call_gemini),
    ("groq", "GROQ_API_KEY", call_groq),
]


def call_llm(system: str, messages: list[dict]) -> str:
    """Try configured providers in order, moving on after an API error."""
    for name, key_env, fn in PROVIDERS:
        if not os.getenv(key_env):
            log(f"Skipping {name}: {key_env} not set")
            continue
        try:
            log(f"Calling {name}")
            return fn(system, messages)
        except (GeminiAPIError, GroqAPIError, httpx.TimeoutException) as e:
            log(f"{name} failed: {e}")
    raise RuntimeError("All providers failed or no API keys are set")


def extract(text: str) -> Extracted | None:
    """Extract job details, retrying with validation feedback up to three times."""
    if not text.strip():
        return Extracted(is_job_post=False)

    system_prompt = PROMPT_PATH.read_text()
    messages = [{
        "role": "user",
        "content": f"Text to extract (JSON string):\n{json.dumps(text, ensure_ascii=False)}",
    }]

    for attempt in range(1, MAX_ATTEMPTS + 1):
        log(f"Attempt {attempt}/{MAX_ATTEMPTS}")
        raw = call_llm(system_prompt, messages)
        try:
            return Extracted.model_validate_json(raw)
        except ValidationError as e:
            log(f"Validation failed:\n{e}")
            messages.append({"role": "assistant", "content": raw})
            messages.append({
                "role": "user",
                "content": f"Your reply failed validation:\n{e}\nReturn corrected JSON only.",
            })
    return None


def main() -> None:
    """Handle command-line input and print only the validated JSON result."""
    if len(sys.argv) < 2:
        log('Error: no input text. Usage: uv run extract.py "your text"')
        sys.exit(1)

    try:
        result = extract(sys.argv[1])
    except RuntimeError as e:
        log(f"API error: {e}")
        sys.exit(2)

    if result is None:
        log(f"Error: no valid output after {MAX_ATTEMPTS} attempts.")
        sys.exit(1)

    print(result.model_dump_json(indent=2))  # the ONLY thing on stdout


if __name__ == "__main__":
    main()