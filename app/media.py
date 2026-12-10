"""Client for optional self-hosted speech and image services."""
import httpx
from . import config

class MediaUnavailable(RuntimeError):
    pass

def _headers():
    if not config.MEDIA_BASE_URL:
        raise MediaUnavailable("Медиа-движок Max AI пока не подключён.")
    return {"Authorization": f"Bearer {config.MEDIA_API_KEY}"} if config.MEDIA_API_KEY else {}

async def transcribe(audio: bytes, filename: str = "voice.ogg") -> str:
    async with httpx.AsyncClient(timeout=180) as client:
        r=await client.post(config.MEDIA_BASE_URL+"/v1/audio/transcriptions",headers=_headers(),files={"file":(filename,audio,"application/octet-stream")})
        r.raise_for_status()
        return r.json()["text"]

async def clone_voice(audio: bytes, consent: bool, filename: str = "voice.ogg") -> str:
    if not consent: raise PermissionError("Нужно подтверждение разрешения владельца голоса.")
    async with httpx.AsyncClient(timeout=300) as client:
        r=await client.post(config.MEDIA_BASE_URL+"/v1/voices/clone",headers=_headers(),data={"consent":"true"},files={"file":(filename,audio,"application/octet-stream")})
        r.raise_for_status()
        return r.json()["voice_id"]

async def speech(text: str, voice_id: str) -> bytes:
    async with httpx.AsyncClient(timeout=300) as client:
        r=await client.post(config.MEDIA_BASE_URL+"/v1/audio/speech",headers=_headers(),json={"input":text,"voice_id":voice_id,"format":"ogg"})
        r.raise_for_status()
        return r.content

async def generate_image(prompt: str) -> bytes:
    async with httpx.AsyncClient(timeout=300) as client:
        r=await client.post(config.MEDIA_BASE_URL+"/v1/images/generations",headers=_headers(),json={"prompt":prompt})
        r.raise_for_status()
        return r.content

async def edit_image(image: bytes, prompt: str, filename: str = "photo.jpg") -> bytes:
    async with httpx.AsyncClient(timeout=300) as client:
        r=await client.post(config.MEDIA_BASE_URL+"/v1/images/edits",headers=_headers(),data={"prompt":prompt},files={"image":(filename,image,"application/octet-stream")})
        r.raise_for_status()
        return r.content
