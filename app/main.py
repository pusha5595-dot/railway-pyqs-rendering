"""Thin Telegram webhook: validation and GitHub Actions dispatch only."""
import hmac
import os

import httpx
from fastapi import FastAPI, Header, HTTPException, Request

app = FastAPI(title="Railway PYQs Rendering")


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/telegram/webhook")
async def telegram_webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(None)):
    expected = require_env("WEBHOOK_SECRET")
    if not x_telegram_bot_api_secret_token or not hmac.compare_digest(expected, x_telegram_bot_api_secret_token):
        raise HTTPException(status_code=401, detail="Invalid Telegram webhook secret")
    update = await request.json()
    message = update.get("message") or update.get("channel_post") or {}
    document = message.get("document") or {}
    if document.get("mime_type") != "application/pdf":
        return {"ok": True}
    payload = {"event_type": "telegram-pdf", "client_payload": {"file_id": document["file_id"], "file_name": document.get("file_name", "questions.pdf"), "chat_id": str(message["chat"]["id"]), "update_id": str(update["update_id"])}}
    url = f"https://api.github.com/repos/{require_env('GITHUB_REPOSITORY')}/dispatches"
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(url, json=payload, headers={"Authorization": f"Bearer {require_env('GITHUB_TOKEN')}", "Accept": "application/vnd.github+json"})
        response.raise_for_status()
    return {"ok": True}
