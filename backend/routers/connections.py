"""
Connections Status & Provider Configuration Router (Telegram Bot + WhatsApp Cloud API).
"""

import os
from typing import Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.providers.telegram_bot import TelegramBotProvider
from backend.providers.whatsapp_cloud import WhatsAppCloudProvider

router = APIRouter(prefix="/api/connections", tags=["Connections"])


class TelegramConfigRequest(BaseModel):
    bot_token: str


@router.get("/providers/status")
def get_providers_status() -> Dict[str, Any]:
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    cloud = WhatsAppCloudProvider()
    return {
        "whatsapp_web": {"status": "available", "label": "WhatsApp Web (Selenium)"},
        "telegram_bot": {
            "configured": bool(tg_token),
            "status": "configured" if tg_token else "not_connected",
            "label": "Telegram Bot API",
        },
        "whatsapp_cloud": {
            "configured": cloud.is_configured(),
            "status": "implemented_not_configured" if not cloud.is_configured() else "configured",
            "label": "WhatsApp Cloud API (Official)",
        },
    }


@router.post("/telegram/verify")
def verify_telegram_bot(payload: TelegramConfigRequest) -> Dict[str, Any]:
    token = payload.bot_token.strip()
    if not token:
        raise HTTPException(status_code=400, detail="Bot token is required.")
    tg = TelegramBotProvider(bot_token=token)
    res = tg._call_api("getMe", {})
    if res.get("ok"):
        os.environ["TELEGRAM_BOT_TOKEN"] = token
        bot_info = res.get("result", {})
        return {
            "connected": True,
            "username": bot_info.get("username", ""),
            "first_name": bot_info.get("first_name", ""),
        }
    return {
        "connected": False,
        "error": res.get("description", "Failed to verify Telegram bot token."),
    }
