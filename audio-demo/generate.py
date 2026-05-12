"""Generate MP3 + word-timing JSON for each demo sentence using Microsoft Edge TTS."""
import asyncio
import json
import re
from pathlib import Path

import edge_tts

SENTENCES = [
    "Hello? Oh my god. Hi. Welcome to Eros Realms.",
    "I know Vyas already gave you the whole serious speech. Very poetic, very grand. Very him. I will keep it simple — this place is extraordinary. You are going to have experiences here that you will not forget. I promise you that.",
    "And yes, before you ask — I insisted on calling first. So, here I am.",
    "Go explore. Let Vyas take you wherever he has planned. And then find me. I will be around. Cannot wait to meet you properly.",
]

VOICE = "en-GB-SoniaNeural"   # warm British female; change if you prefer another
RATE = "+0%"

OUT_DIR = Path(__file__).parent


async def synth(idx: int, text: str) -> None:
    mp3_path = OUT_DIR / f"line{idx}.mp3"
    json_path = OUT_DIR / f"line{idx}.json"

    communicate = edge_tts.Communicate(text, voice=VOICE, rate=RATE, boundary="WordBoundary")

    words, wtimes, wdurations = [], [], []
    with open(mp3_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                w = chunk["text"]
                clean = re.sub(r"[^\w'’]", "", w)
                if not clean:
                    continue
                offset_ms = chunk["offset"] / 10_000  # 100-nanosecond units
                duration_ms = chunk["duration"] / 10_000
                words.append(clean)
                wtimes.append(offset_ms)
                wdurations.append(duration_ms)

    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump({"text": text, "words": words, "wtimes": wtimes, "wdurations": wdurations}, jf, ensure_ascii=False, indent=2)
    print(f"line{idx}: {len(words)} words, {wtimes[-1] + wdurations[-1]:.0f} ms")


async def main() -> None:
    for i, sentence in enumerate(SENTENCES):
        await synth(i, sentence)


if __name__ == "__main__":
    asyncio.run(main())
