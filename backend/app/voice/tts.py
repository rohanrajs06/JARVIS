import edge_tts

DEFAULT_VOICE = "en-GB-RyanNeural"


async def synthesize_speech(
    text: str,
    voice: str = DEFAULT_VOICE,
    rate: str = "+0%",
) -> bytes:
    """Synthesize speech audio (MP3 bytes) using Microsoft Edge neural TTS."""
    clean_text = text.strip()
    if not clean_text:
        raise ValueError("Speech text cannot be empty")
    communicate = edge_tts.Communicate(clean_text[:3000], voice=voice, rate=rate)
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.append(chunk["data"])
    if not chunks:
        raise RuntimeError("TTS engine returned no audio data")
    return b"".join(chunks)
