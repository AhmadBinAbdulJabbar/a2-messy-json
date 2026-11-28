# Messy Text to JSON

This command extracts job-post details from unstructured text. Gemini is tried
first; Groq is used if Gemini is unavailable or its request fails. The reply is
validated with Pydantic, and a validation error is sent back for up to three
attempts.

## Setup

Install [uv](https://docs.astral.sh/uv/), then run:

```sh
uv sync
cp .env.example .env
```

Add your `GEMINI_API_KEY` from Google AI Studio. `GROQ_API_KEY` is optional, but
needed if you want Groq as a fallback. `.env` is ignored by git; never commit
API keys.

## Run

```sh
uv run extract.py "We're hiring a full-time Python developer at Acme in Lahore."
```

JSON is written to standard output. Attempt and error logs go to standard
error. Pass an empty string to get a valid non-job result; omitting the input
prints usage to standard error and exits with an error.

## Schema and prompt

`schema.py` defines `Extracted`. Unknown job details are `null`; skills are
always a list. The instructions are kept separately in `prompts/extract.txt`.

## Sample inputs

The `samples/` directory contains five job posts plus three edge cases. Their
model outputs are saved in `outputs/`; each JSON file is validated against
`Extracted`. Rerun a sample with `uv run extract.py "$(cat samples/name.txt)"`:

| Input | Output | What it checks |
| --- | --- | --- |
| `python-engineer.txt` | `python-engineer.json` | Salary range, location, and skills |
| `remote-designer.txt` | `remote-designer.json` | Remote work and missing salary |
| `internship.txt` | `internship.json` | Internship type and missing company |
| `contract-analyst.txt` | `contract-analyst.json` | Contract type and currency |
| `sales-manager.txt` | `sales-manager.json` | A job with no salary |
| `empty.txt` | `empty.json` | Empty input |
| `unrelated.txt` | `unrelated.json` | Text that is not a job post |
| `injection.txt` | `injection.json` | Instructions embedded in job-post text |