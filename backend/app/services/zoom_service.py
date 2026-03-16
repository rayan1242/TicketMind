import httpx
from app.config import settings

ZOOM_AUTH_URL = "https://zoom.us/oauth/authorize"
ZOOM_TOKEN_URL = "https://zoom.us/oauth/token"
ZOOM_API_BASE = "https://api.zoom.us/v2"


def get_oauth_url(state: str) -> str:
    """Generate Zoom OAuth authorization URL."""
    return (
        f"{ZOOM_AUTH_URL}?"
        f"response_type=code&"
        f"client_id={settings.ZOOM_CLIENT_ID}&"
        f"redirect_uri={settings.ZOOM_REDIRECT_URI}&"
        f"state={state}"
    )


async def exchange_code(code: str) -> dict:
    """Exchange authorization code for access + refresh tokens."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ZOOM_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.ZOOM_REDIRECT_URI,
            },
            auth=(settings.ZOOM_CLIENT_ID, settings.ZOOM_CLIENT_SECRET),
        )
        response.raise_for_status()
        return response.json()


async def refresh_access_token(refresh_token: str) -> dict:
    """Refresh an expired Zoom access token."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            ZOOM_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
            auth=(settings.ZOOM_CLIENT_ID, settings.ZOOM_CLIENT_SECRET),
        )
        response.raise_for_status()
        return response.json()


async def get_meeting_summary(meeting_id: str, access_token: str) -> dict:
    """Fetch AI-generated meeting summary from Zoom."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ZOOM_API_BASE}/meetings/{meeting_id}/meeting_summary",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()


async def get_user_info(access_token: str) -> dict:
    """Get the Zoom user's profile info."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ZOOM_API_BASE}/users/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()


async def get_meeting_transcript(meeting_id: str, access_token: str) -> list[dict]:
    """Fetch the VTT/transcript for a recorded Zoom meeting.

    Returns a list of {speaker, text, timestamp} dicts parsed from the
    Zoom recording transcript endpoint.
    """
    async with httpx.AsyncClient() as client:
        # First get recordings to find the transcript file
        rec_response = await client.get(
            f"{ZOOM_API_BASE}/meetings/{meeting_id}/recordings",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        rec_response.raise_for_status()
        recordings = rec_response.json()

        # Find the audio transcript file
        transcript_file = None
        for f in recordings.get("recording_files", []):
            if f.get("file_type") == "TRANSCRIPT":
                transcript_file = f
                break

        if not transcript_file:
            return []

        download_url = transcript_file["download_url"]
        vtt_response = await client.get(
            download_url,
            headers={"Authorization": f"Bearer {access_token}"},
            follow_redirects=True,
        )
        vtt_response.raise_for_status()

        return _parse_vtt(vtt_response.text)


def _parse_vtt(vtt_text: str) -> list[dict]:
    """Parse a Zoom VTT transcript into structured lines.

    Zoom VTT format:
        WEBVTT

        1
        00:00:01.000 --> 00:00:05.000
        Alice Johnson: We need to discuss the API redesign.

        2
        00:00:05.500 --> 00:00:10.000
        Bob Smith: I agree, let's prioritize the endpoints.
    """
    lines = []
    blocks = vtt_text.strip().split("\n\n")

    for block in blocks:
        parts = block.strip().split("\n")
        if len(parts) < 3:
            continue

        # parts[0] = cue number, parts[1] = timestamps, parts[2+] = text
        timestamp_line = parts[1]
        text_parts = parts[2:]
        full_text = " ".join(text_parts).strip()

        # Extract start timestamp
        start_ts = timestamp_line.split(" --> ")[0].strip() if " --> " in timestamp_line else None

        # Split "Speaker: text" if present
        speaker = "Unknown"
        text = full_text
        if ": " in full_text:
            first_colon = full_text.index(": ")
            possible_speaker = full_text[:first_colon]
            # Heuristic: speaker names are short, don't contain certain chars
            if len(possible_speaker) < 60 and "\n" not in possible_speaker:
                speaker = possible_speaker
                text = full_text[first_colon + 2:]

        lines.append({
            "speaker": speaker,
            "text": text,
            "timestamp": start_ts,
        })

    return lines
