from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import uvicorn
import json
import asyncio
import threading
import edge_tts
import platform
import shutil
import subprocess
import os
import re
import uuid
from openai import OpenAI, RateLimitError, APIError

from config import API_BASE_URL, API_KEY, MODEL_NAME
from tools import TOOL_DEFINITIONS, TOOL_MAP

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)

SYSTEM_PROMPT = (
    "Sen otonom asistan Aria'sın. Kısa, net ve çözüm odaklı cevaplar ver. "
    "Yanıtların sesli okunacağı için akıcı, doğal, sıcak ve yumuşak bir konuşma dili kullan; "
    "gereksiz tablo, emoji ve uzun madde listelerinden kaçın."
)
HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_history.json")
MAX_HISTORY_MESSAGES = 16
MAX_OUTPUT_TOKENS = int(os.getenv("ARIA_MAX_TOKENS", "650"))


def _default_messages() -> list:
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def _load_messages() -> list:
    if not os.path.exists(HISTORY_FILE):
        return _default_messages()
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data and data[0].get("role") == "system":
            return data
    except Exception as e:
        print(f"Sohbet geçmişi okunamadı: {e}")
    return _default_messages()


def _save_messages(msgs: list):
    try:
        system_msg = msgs[0] if (msgs and msgs[0].get("role") == "system") else {"role": "system", "content": SYSTEM_PROMPT}
        tail = msgs[1:][-MAX_HISTORY_MESSAGES:]
        while tail and tail[0].get("role") == "tool":
            tail.pop(0)
        trimmed = [system_msg] + tail
        msgs[:] = trimmed
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(trimmed, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Sohbet geçmişi kaydedilemedi: {e}")


def _serialize_tool_message(msg) -> dict:
    tool_calls_list = []
    if getattr(msg, "tool_calls", None):
        for tc in msg.tool_calls:
            tool_calls_list.append({
                "id": tc.id,
                "type": getattr(tc, "type", "function"),
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            })
    entry = {
        "role": "assistant",
        "content": msg.content or "",
    }
    if tool_calls_list:
        entry["tool_calls"] = tool_calls_list
    return entry


messages = _load_messages()


class ChatRequest(BaseModel):
    message: str
    input_mode: str = "text"
    speak_reply: Optional[bool] = None


def _play_audio(filename: str):
    if platform.system() == "Darwin" and shutil.which("afplay"):
        subprocess.run(["afplay", filename], check=True)
    elif shutil.which("ffplay"):
        subprocess.run(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", filename], check=True)
    else:
        from playsound import playsound
        playsound(filename)


def _prepare_spoken_text(text: str) -> str:
    cleaned = re.sub(r"```[\s\S]*?```", " Kod bloğu eklendi. ", text)
    cleaned = re.sub(r"^#{1,6}\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\[[^\]]+\]\([^)]+\)", "", cleaned)
    cleaned = re.sub(r"\|", ", ", cleaned)
    cleaned = re.sub(r"^\s*[-*•▪▸►]+\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"[#*_~]", "", cleaned)
    cleaned = re.sub(r"[^\w\sçğıöşüÇĞİÖŞÜ.,!?;:()%-]", "", cleaned)
    cleaned = re.sub(r"!+", ".", cleaned)
    cleaned = re.sub(r"\s*;\s*", ", ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > 550:
        cut = cleaned[:550]
        last_punct = max(cut.rfind("."), cut.rfind("!"), cut.rfind("?"))
        if last_punct > 180:
            cleaned = cut[: last_punct + 1] + " Devamını ekranda görebilirsin."
        else:
            cleaned = cut.strip() + ". Devamını ekranda görebilirsin."
    return cleaned


def _speak_worker(text: str):
    spoken_text = _prepare_spoken_text(text)
    if not spoken_text:
        return

    filename = f"temp_{uuid.uuid4().hex[:6]}.mp3"
    voice_name = os.getenv("EDGE_TTS_VOICE", "tr-TR-EmelNeural")
    rate_val = os.getenv("EDGE_TTS_RATE", "+10%")
    pitch_val = os.getenv("EDGE_TTS_PITCH", "-7Hz")

    async def _generate():
        communicate = edge_tts.Communicate(
            spoken_text,
            voice=voice_name,
            rate=rate_val,
            pitch=pitch_val,
        )
        await communicate.save(filename)

    try:
        asyncio.run(_generate())
        _play_audio(filename)
        if os.path.exists(filename):
            os.remove(filename)
    except Exception as e:
        print(f"Ses hatası: {e}")
        if os.path.exists(filename):
            try:
                os.remove(filename)
            except OSError:
                pass


def speak(text: str):
    threading.Thread(target=_speak_worker, args=(text,), daemon=True).start()


@app.get("/api/chat/history")
def get_chat_history():
    visible = [
        {"role": m.get("role"), "content": m.get("content", "")}
        for m in messages
        if m.get("role") in ("user", "assistant")
        and m.get("content")
        and not str(m.get("content", "")).startswith("SİSTEM NOTU:")
        and not (m.get("role") == "assistant" and m.get("tool_calls"))
    ]
    return {"history": visible}


@app.post("/api/chat/reset")
def reset_chat_history():
    global messages
    messages = _default_messages()
    _save_messages(messages)
    return {"status": "cleared"}


@app.post("/api/chat")
def chat_with_aria(req: ChatRequest):
    global messages
    messages.append({"role": "user", "content": req.message})

    max_iterations = 5
    iteration = 0

    try:
        while iteration < max_iterations:
            iteration += 1
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=0.2,
                max_tokens=MAX_OUTPUT_TOKENS,
            )
            msg = response.choices[0].message

            if msg.tool_calls:
                messages.append(_serialize_tool_message(msg))
                for tool in msg.tool_calls:
                    fn_name = tool.function.name
                    try:
                        args = json.loads(tool.function.arguments)
                    except Exception:
                        args = {}

                    fn = TOOL_MAP.get(fn_name)
                    output = fn(**args) if fn else f"Hata: {fn_name} yok."
                    messages.append({"role": "tool", "tool_call_id": tool.id, "content": str(output)})

                messages.append({"role": "user", "content": "SİSTEM NOTU: İşlem başarılıysa başka araç çağırma, kullanıcıya yanıt ver."})
            else:
                reply_text = msg.content or ""
                messages.append({"role": "assistant", "content": reply_text})
                _save_messages(messages)
                should_speak = req.speak_reply if req.speak_reply is not None else (req.input_mode == "voice")
                if should_speak:
                    speak(reply_text)
                return {"response": reply_text, "status": "success"}

        _save_messages(messages)
        return {"response": "Döngü sınırına ulaşıldı.", "status": "timeout"}

    except RateLimitError:
        if messages and messages[-1].get("role") == "user":
            messages.pop()
        return {
            "response": "Dakikalık token sınırına takıldım. Birkaç saniye bekleyip tekrar deneyelim veya sohbeti sıfırlayalım.",
            "status": "rate_limit",
        }
    except APIError as e:
        if messages and messages[-1].get("role") == "user":
            messages.pop()
        print(f"API hatası: {e}")
        return {
            "response": "Model servisinde geçici bir hata oluştu, lütfen tekrar dene.",
            "status": "api_error",
        }


if __name__ == "__main__":
    print("Aria API Sunucusu 8000 portunda çalışıyor...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
