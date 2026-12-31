from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.llm_service import LLMService
from services.voice_service import VoiceService
import datetime

router = APIRouter()

class VoiceCommandRequest(BaseModel):
    text: str

@router.post("/command")
async def process_voice_command(request: VoiceCommandRequest):
    text = request.text
    if not text:
        raise HTTPException(status_code=400, detail="Text is required")

    # 1. Get AI response and action from Gemini
    llm_response = await LLMService.chat(text)
    
    # 2. Generate high-quality lady voice (TTS)
    audio_file = await VoiceService.generate_speech(llm_response["text"])
    
    return {
        "success": True,
        "data": {
            "action": llm_response.get("action", "CHAT"),
            "targetChannel": "BLAST",
            "message": llm_response["text"],
            "audioUrl": f"http://localhost:8000/audio/{audio_file}" if audio_file else None,
            "text": text,
            "timestamp": datetime.datetime.now().isoformat()
        }
    }
