"""Client for the third-party API that turns audio into Hinglish speech.

ASSUMPTION: the exact request/response format of your provider isn't known
yet, so this uses the most common shape. If your API differs, this is the
only file to change:

  Request : POST {base_url}{path}   (multipart/form-data)
            header  Authorization: Bearer <key>
            fields  file=<audio>, target_language="hinglish", style="conversational"
  Response: either raw audio bytes (Content-Type audio/*),
            or JSON containing an audio link under "audio_url" / "url" / "output_url".
"""

import shutil
from pathlib import Path

import httpx

from config import settings
from media import MediaError

_URL_KEYS = ("audio_url", "url", "output_url")


async def dub_audio(original: Path, job_dir: Path) -> Path:
    """Send the original audio to the API and return the path of the Hinglish audio."""
    output = job_dir / "dubbed.mp3"

    if settings.dubbing_mock:
        shutil.copyfile(original, output)
        return output

    if not settings.dubbing_configured:
        raise MediaError("The dubbing API isn't configured yet. Add your base URL and key to backend/.env.")

    base = settings.dubbing_api_base_url.rstrip("/")
    path = "/" + settings.dubbing_api_path.lstrip("/")
    headers = {"Authorization": f"Bearer {settings.dubbing_api_key}"}
    timeout = httpx.Timeout(settings.dubbing_api_timeout_seconds, connect=15.0)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            with original.open("rb") as handle:
                response = await client.post(
                    f"{base}{path}",
                    headers=headers,
                    files={"file": (original.name, handle, "audio/mpeg")},
                    data={"target_language": "hinglish", "style": "conversational"},
                )
            if response.status_code in (401, 403):
                raise MediaError("The dubbing API rejected the key. Check DUBBING_API_KEY.")
            if response.status_code >= 400:
                raise MediaError(f"The dubbing API returned an error ({response.status_code}).")

            content_type = response.headers.get("content-type", "")
            if content_type.startswith("audio/") or content_type == "application/octet-stream":
                output.write_bytes(response.content)
                return output

            try:
                payload = response.json()
            except ValueError as error:
                raise MediaError("The dubbing API sent a response we couldn't read.") from error

            link = next((payload.get(key) for key in _URL_KEYS if isinstance(payload, dict) and payload.get(key)), None)
            if not link:
                raise MediaError("The dubbing API response had no audio in it.")

            audio = await client.get(link, headers=headers)
            if audio.status_code >= 400:
                raise MediaError("Couldn't fetch the dubbed audio from the API.")
            output.write_bytes(audio.content)
            return output
    except httpx.TimeoutException as error:
        raise MediaError("The dubbing API took too long to respond.") from error
    except httpx.HTTPError as error:
        raise MediaError("Couldn't reach the dubbing API.") from error
