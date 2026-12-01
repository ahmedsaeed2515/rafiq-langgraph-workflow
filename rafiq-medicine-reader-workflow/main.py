"""FastAPI entrypoint for Rafiq Smart Medicine & Label Reader."""

import base64
from typing import Any

from fastapi import FastAPI, File, Form, UploadFile

from graph import medicine_graph

app = FastAPI(
    title="Rafiq - Smart Medicine & Label Reader (LangGraph)",
    version="1.0.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


async def _optional_edge_tts(text: str) -> str | None:
    """Return base64 MP3 using edge-tts if installed; otherwise return None silently."""
    try:
        import edge_tts  # type: ignore

        communicate = edge_tts.Communicate(text, voice="ar-EG-SalmaNeural")
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        if chunks:
            return base64.b64encode(b"".join(chunks)).decode("ascii")
    except Exception:
        pass
    return None


@app.post("/rafiq-read-label")
async def rafiq_read_label(
    frames: list[UploadFile] = File(...),
    command: str | None = Form(default=None),
    lang: str | None = Form(default="ar"),
    tts: bool = Form(default=False),
) -> dict[str, Any]:
    """Read a medicine box / label from 1-3 uploaded image frames."""
    frame_items = []
    for f in frames[:3]:
        data = await f.read()
        frame_items.append({"bytes": data, "filename": f.filename or ""})

    result = medicine_graph.invoke(
        {
            "frames": frame_items,
            "command": command,
            "lang": lang,
        }
    )
    response = result["response"]
    if tts and response.get("spoken_reply_ar"):
        audio_b64 = await _optional_edge_tts(response["spoken_reply_ar"])
        if audio_b64:
            response["tts_audio_base64"] = audio_b64
    return response
