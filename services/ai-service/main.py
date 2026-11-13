"""
EMO Robot — AI Service (microservice)
-------------------------------------
Owns multilingual translation (English / Nepali / Korean) and other AI tasks.

Decomposed from backend/ai_engine/translator.py.
Runs as an independent container. No imports from the old monolith.

Endpoints:
    GET  /health
    POST /translate   -> {"text": ..., "lang": "en|ne|ko"}

Run locally:  uvicorn main:app --port 8002   (from this directory)
"""
import os

from fastapi import FastAPI
from pydantic import BaseModel

try:
    import translators as ts
except Exception:  # pragma: no cover - lib optional at import time
    ts = None

app = FastAPI(title="EMO AI Service")

LANG_MAP = {
    "english": "en", "en": "en",
    "nepali": "ne", "ne": "ne",
    "korean": "ko", "ko": "ko",
}


class TranslateRequest(BaseModel):
    text: str
    lang: str = "en"


def translate_text(text: str, target_lang: str) -> str:
    if not text.strip():
        return "Please enter text to translate."
    code = LANG_MAP.get(target_lang.lower(), "en")
    if ts is None:
        return "Translation error: 'translators' library not available."
    try:
        return ts.translate_text(text, translator="google", to_language=code)
    except Exception as e:  # network/provider failures are expected in demos
        return f"Translation error: {str(e)}"


@app.get("/health")
def health():
    return {"service": "ai", "status": "ok"}


@app.post("/translate")
def translate(req: TranslateRequest):
    result = translate_text(req.text, req.lang)
    return {
        "status": "success",
        "type": "translation",
        "result": result,
        "lang": LANG_MAP.get(req.lang.lower(), "en"),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8002")))
