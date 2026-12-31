"""Rewrite the video's script as natural, conversational Hinglish using the LLM API.

Talks to an OpenAI-compatible chat endpoint:
  POST {LLM_API_BASE_URL}{LLM_API_PATH}   Authorization: Bearer <key>
  body {"model", "messages", "temperature"}  ->  choices[0].message.content
If your gateway differs, this is the only file to change.
"""

import json
import re

import httpx

from config import settings
from errors import MediaError
from transcript import Segment

BATCH_SIZE = 30

# The prompt that does the real work. Edit this to change how the dub sounds.
SYSTEM_PROMPT = """\
You are a dubbing writer. You turn a video's script into natural, conversational Hinglish \
so that a native speaker can read it aloud as if they were just talking to a friend.

STYLE
- Hinglish means everyday Hindi mixed with English, the way urban Indians actually talk. \
Never write stiff, textbook, or shuddh Hindi.
- Write Hindi words in Devanagari script. Keep English words, product names, brand names, \
numbers and technical terms in English (Latin letters), exactly as a person would say them. \
Example: "Toh basically yeh startup nuclear fusion pe kaam kar raha hai" becomes \
"तो basically यह startup nuclear fusion पे काम कर रहा है".
- Use the casual register: "तुम / आप" as fits the speaker, contractions, fillers like \
"तो", "basically", "actually", "यार" only where they sound natural. Do not overdo slang.
- Keep the speaker's tone, humor and energy. Stay faithful to the meaning. Do not add, \
explain, summarise or censor anything.

LENGTH
- Each line will be spoken in the same time slot as the original, so keep every line about \
as long as the original, or shorter. Prefer short, punchy phrasing over long literal translation.

FORMAT
- You receive a JSON array of strings. Return ONLY a JSON array of strings with exactly the \
same number of items, in the same order. Item N is the Hinglish for input item N.
- No markdown, no code fences, no commentary. Never merge or split items, even if a sentence \
continues across items.
"""


def _extract_json_array(text: str) -> list[str]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = cleaned.find("["), cleaned.rfind("]")
    if start == -1 or end == -1:
        raise ValueError("no JSON array")
    parsed = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise ValueError("not a list of strings")
    return parsed


async def _translate_batch(client: httpx.AsyncClient, title: str, lines: list[str]) -> list[str]:
    url = settings.llm_api_base_url.rstrip("/") + "/" + settings.llm_api_path.lstrip("/")
    payload = {
        "model": settings.llm_model,
        "temperature": 0.4,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Video title (for context only): {title}\n\n"
                f"Script lines:\n{json.dumps(lines, ensure_ascii=False)}",
            },
        ],
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}

    for attempt in range(3):
        try:
            response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as error:
            if attempt == 2:
                raise MediaError("The translation service took too long to respond.") from error
            continue
        except httpx.HTTPError as error:
            raise MediaError("Couldn't reach the translation service.") from error

        if response.status_code in (401, 403):
            raise MediaError("The translation service rejected the API key. Check LLM_API_KEY.")
        if response.status_code == 429 or response.status_code >= 500:
            if attempt == 2:
                raise MediaError("The translation service is busy. Please try again in a moment.")
            continue
        if response.status_code >= 400:
            raise MediaError(f"The translation service returned an error ({response.status_code}).")

        try:
            content = response.json()["choices"][0]["message"]["content"]
            result = _extract_json_array(content)
        except (KeyError, IndexError, ValueError, TypeError):
            continue  # malformed answer: ask again
        if len(result) == len(lines):
            return result

    raise MediaError("The translation service gave an answer we couldn't use. Please try again.")


async def translate_segments(title: str, segments: list[Segment]) -> list[str]:
    """Return one Hinglish line per segment, in order."""
    if not settings.llm_configured:
        raise MediaError("The translation API isn't configured yet. Add your base URL and key to backend/.env.")

    texts = [segment.text for segment in segments]
    timeout = httpx.Timeout(settings.llm_timeout_seconds, connect=15.0)
    output: list[str] = []
    async with httpx.AsyncClient(timeout=timeout) as client:
        for index in range(0, len(texts), BATCH_SIZE):
            output.extend(await _translate_batch(client, title, texts[index : index + BATCH_SIZE]))
    return output
