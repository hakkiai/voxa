"""Rewrite each spoken sentence of the video as natural, conversational Hinglish using the LLM API.

Talks to an OpenAI-compatible chat endpoint:
  POST {LLM_API_BASE_URL}{LLM_API_PATH}   Authorization: Bearer <key>
  body {"model", "messages"}  ->  choices[0].message.content
If your gateway differs, this is the only file to change.

A long video makes hundreds of requests, so one odd answer must never sink the dub: lines come
back keyed by id, every valid line in an answer is kept, missing lines are asked for again in
smaller groups, and a line the model still can't produce is kept in its original English.
"""

import asyncio
import json
import logging
import re

import httpx

import cache
from config import settings
from errors import MediaError
from scheduling import PriorityLimiter
from transcript import Segment

logger = logging.getLogger(__name__)

# Bump when the prompt changes so cached translations from the old prompt aren't reused.
PROMPT_VERSION = 13
# Natural conversational pace; used to give every line a word budget that fits its time slot.
_WORDS_PER_SECOND = 2.6
_ATTEMPTS = 3
# Lines per request. Over long lists the model drifts away from the requested English/Hindi mix,
# so a chunk's lines go out as several small requests in parallel instead.
_GROUP_SIZE = 6

_limiter = PriorityLimiter(settings.llm_concurrency)

# The prompt that does the real work. Edit this to change how the dub sounds.
SYSTEM_PROMPT = """\
You convert video transcripts into natural, conversational Hinglish,
the kind of Hindi-English mix commonly spoken by urban Indians,
Indian tech YouTubers and startup professionals.

STYLE & MIX
- Use natural Hindi sentence structure with English vocabulary.
- Hindi provides the grammatical structure: pronouns, connectors,
  postpositions, auxiliary verbs and sentence endings.
- English carries most of the content: nouns, technical terms,
  adjectives, expressions and commonly used phrases.
- Prefer natural combinations such as "use कर रहे हैं",
  "merge कर दिया", "try करना", "figure out करते हैं".
- Keep commonly spoken English words in English, even when
  simple Hindi alternatives exist.
- Never force a Hindi translation just to increase the Hindi share.
- Avoid overly formal or textbook Hindi.
  Words like "परंतु", "उपयोग", "समस्या" and "आवश्यकता"
  should generally be replaced with conversational alternatives.
- Use common conversational words like "यार", "मतलब", "देखो",
  "वैसे", "बस", "तो", "और" naturally, without overusing them.
- Write Hindi in Devanagari and English in Latin script.

EXAMPLES
Original: "A year ago we were merging about 100 PRs per week
and now we are doing about 400."

Hinglish: "एक साल पहले हम हर week करीब 100 PRs merge कर रहे थे,
और अब करीब 400 कर रहे हैं."

Original: "This is honestly a really hard problem."

Hinglish: "सच में, ये काफी hard problem है."

Original: "If you're interested, you can scan the QR code."

Hinglish: "अगर interested हो, तो QR code scan कर सकते हो."

Original: "We need to figure out what's going wrong."

Hinglish: "हमें figure out करना है कि क्या गलत हो रहा है."

TONE
- Sound like a real person talking, not someone translating a script.
- Keep the original speaker's personality, energy, humour and intent.
- Use contractions and conversational phrasing where appropriate.
- Don't add explanations, opinions, fillers or information
  that wasn't present in the original.
- Don't make every sentence sound equally casual.
  Follow the original speaker's tone.

CONTENT PRESERVATION
- Preserve technical terms, product names, company names,
  people's names, URLs, acronyms and numbers.
- Never alter important statistics, dates, prices or measurements.
- Keep commonly used English expressions when they sound natural.
- Preserve the original meaning and emphasis.
- Never summarise, censor or omit meaningful information.

TIMING
- Each item includes a max_words value. Treat it as a soft target, not a hard limit.
- Aim to stay within it, and prefer concise, natural phrasing over literal translation.
- If natural Hinglish needs a few more words, go over it. Preserving the meaning always
  matters more than hitting an exact word count.
- Never drop meaningful information just to fit the number.
- Don't add unnecessary words that make the voice-over longer.

SEGMENTS
- Each item represents a separate part of the voice-over.
- Never merge or split items.
- Use the provided context only to maintain continuity.
- Don't translate the context again.
- Don't force a complete sentence when the original segment
  is intentionally incomplete.

FORMAT
- Input: A JSON object containing:
  {
    "items": [
      {"id": "1", "max_words": 20, "text": "..."}
    ],
    "context": []
  }

- Output ONLY a valid JSON object mapping every id to its
  corresponding Hinglish line.

Example:
{"1": "एक साल पहले हम हर week करीब 100 PRs merge कर रहे थे."}

- Return exactly one output line per input id.
- No markdown, commentary or additional text.
"""


class _BadRequest(Exception):
    """The gateway refused this particular request (HTTP 400)."""


def _parse(content: str, ids: set[int]) -> dict[int, str]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1:
        return {}
    try:
        parsed = json.loads(cleaned[start : end + 1])
    except ValueError:
        return {}
    if not isinstance(parsed, dict):
        return {}
    lines: dict[int, str] = {}
    for key, value in parsed.items():
        try:
            item_id = int(key)
        except (TypeError, ValueError):
            continue
        if item_id in ids and isinstance(value, str) and value.strip():
            lines[item_id] = value.strip()
    return lines


async def _ask(
    client: httpx.AsyncClient, title: str, items: list[dict], context: list[str], priority: tuple
) -> dict[int, str]:
    url = settings.llm_api_base_url.rstrip("/") + "/" + settings.llm_api_path.lstrip("/")
    body = {"items": items}
    if context:
        body["context"] = context
    payload = {
        "model": settings.llm_model,
        # No "temperature": some models (e.g. claude-sonnet-5-5) reject anything but the default.
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Video title (for context only): {title}\n\n{json.dumps(body, ensure_ascii=False)}",
            },
        ],
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    ids = {item["id"] for item in items}

    for attempt in range(_ATTEMPTS):
        if attempt:
            await asyncio.sleep(1.5 * attempt)
        try:
            async with _limiter.slot(priority):
                response = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as error:
            logger.warning("Translation request failed (%s), attempt %d", error, attempt + 1)
            continue

        if response.status_code in (401, 403):
            raise MediaError("The translation service rejected the API key. Check LLM_API_KEY.")
        if response.status_code == 429 or response.status_code >= 500:
            _limiter.throttled()
            continue
        _limiter.succeeded()
        if response.status_code >= 400:
            logger.warning("Translation API error %s: %s", response.status_code, response.text[:1000])
            raise _BadRequest(response.text[:300])
        try:
            lines = _parse(response.json()["choices"][0]["message"]["content"], ids)
        except (KeyError, IndexError, TypeError, ValueError):
            lines = {}
        if lines:
            return lines
    return {}


def _budget(segment: Segment, next_start: float) -> int:
    slot = min(max(next_start, segment.end) - segment.start, 15.0)
    return max(3, round(slot * _WORDS_PER_SECOND))


async def translate_segments(
    title: str,
    segments: list[Segment],
    next_starts: list[float],
    context: list[str],
    priority: tuple,
) -> list[str]:
    """Return one Hinglish line per segment, in order.

    `next_starts[i]` is when the line after segment i begins (its time budget ends there).
    """
    if not settings.llm_configured:
        raise MediaError("The translation API isn't configured yet. Add your base URL and key to backend/.env.")
    if not segments:
        return []

    if len(segments) != len(next_starts):
        raise ValueError(
            f"translate_segments got {len(segments)} segments but {len(next_starts)} next_starts"
        )

    items = [
        {
            "id": index + 1,
            "max_words": _budget(segment, next_start),
            "text": segment.text,
        }
        for index, (segment, next_start) in enumerate(zip(segments, next_starts, strict=True))
    ]
    digest = cache.key("translate", PROMPT_VERSION, settings.llm_model, title, items)
    cached = cache.read_json("translate", digest)
    if isinstance(cached, list) and len(cached) == len(items):
        return cached

    results: dict[int, str] = {}
    refused = 0
    sources = [*context, *(item["text"] for item in items)]

    def context_for(group: list[dict]) -> list[str]:
        # The few source lines just before this group, so a sentence split across groups still flows.
        position = len(context) + group[0]["id"] - 1
        return sources[max(0, position - 3) : position]

    timeout = httpx.Timeout(settings.llm_timeout_seconds, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        # Small groups in parallel (the model drifts from the requested mix over long lists),
        # then whatever is still missing in smaller groups, then one by one.
        for group_size in (_GROUP_SIZE, 3, 1):
            missing = [item for item in items if item["id"] not in results]
            if not missing:
                break
            groups = [missing[i : i + group_size] for i in range(0, len(missing), group_size)]
            answers = await asyncio.gather(
                *(_ask(client, title, group, context_for(group), priority) for group in groups),
                return_exceptions=True,
            )
            for answer in answers:
                if isinstance(answer, MediaError):
                    raise answer
                if isinstance(answer, _BadRequest):
                    refused += 1
                elif isinstance(answer, BaseException):
                    raise answer
                else:
                    results.update(answer)

    if not results and refused:
        raise MediaError("The translation service refused the request. Check the model name and gateway settings.")
    missing = [item for item in items if item["id"] not in results]
    for item in missing:
        logger.warning("Keeping line %r in English: the model didn't return it", item["text"][:80])
        results[item["id"]] = item["text"]

    lines = [results[item["id"]] for item in items]
    if not missing:
        cache.write_json("translate", digest, lines)
    return lines
