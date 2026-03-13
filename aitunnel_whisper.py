"""
Модуль распознавания речи через AITUNNEL (Whisper API).
"""
import aiohttp
import json
import logging
from pathlib import Path
from typing import Optional
from config import AITUNNEL_API_KEY, AITUNNEL_BASE_URL, AITUNNEL_WHISPER_MODEL

logger = logging.getLogger(__name__)


class AitunnelWhisper:
    """Распознавание речи через AITUNNEL Whisper API (совместим с OpenAI Audio API)."""

    def __init__(self):
        self.api_key = AITUNNEL_API_KEY
        self.base_url = AITUNNEL_BASE_URL
        self.whisper_model = AITUNNEL_WHISPER_MODEL  # whisper-1
        self.session: Optional[aiohttp.ClientSession] = None
        if self.api_key:
            logger.info("AITUNNEL Whisper: инициализирован (распознавание голоса включено)")
        else:
            logger.info("AITUNNEL Whisper: API ключ не задан, распознавание голоса отключено")

    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session

    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()

    async def recognize_speech(self, audio_data: bytes, filename: str = "audio.ogg") -> Optional[str]:
        """
        Распознать речь из аудио (байты).

        Args:
            audio_data: содержимое аудиофайла (Telegram отправляет OGG Opus — поддерживается Whisper).
            filename: имя файла для Content-Disposition (например voice.ogg).

        Returns:
            Распознанный текст или None при ошибке.
        """
        if not self.api_key:
            logger.warning("AITUNNEL_API_KEY не задан. Распознавание речи недоступно.")
            return None
        if not audio_data:
            logger.error("Получены пустые аудио данные")
            return None

        url = f"{self.base_url}audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.api_key}"}

        try:
            session = await self._get_session()
            data = aiohttp.FormData()
            data.add_field("file", audio_data, filename=filename, content_type="audio/ogg")
            data.add_field("model", self.whisper_model)
            data.add_field("language", "ru")

            logger.info("AITUNNEL Whisper: отправка запроса на транскрипцию (размер %s bytes)", len(audio_data))
            async with session.post(
                url,
                headers=headers,
                data=data,
                timeout=aiohttp.ClientTimeout(total=60),
            ) as resp:
                body = await resp.text()
                if resp.status != 200:
                    logger.error("AITUNNEL Whisper: HTTP %s — %s", resp.status, body[:500])
                    return None
                # Ответ OpenAI-совместимого API: {"text": "распознанный текст"}
                try:
                    out = json.loads(body)
                    text = out.get("text", "").strip()
                    if text:
                        logger.info("AITUNNEL Whisper: распознано: %s", text[:100])
                    return text or None
                except Exception as e:
                    logger.error("AITUNNEL Whisper: ошибка разбора ответа: %s", e)
                    return None
        except aiohttp.ClientError as e:
            logger.error("AITUNNEL Whisper: ошибка сети: %s", e)
            return None
        except Exception as e:
            logger.error("AITUNNEL Whisper: ошибка: %s", e, exc_info=True)
            return None

    async def recognize_telegram_voice(self, file_path: str) -> Optional[str]:
        """
        Распознать речь из файла голосового сообщения Telegram (OGG).

        Args:
            file_path: путь к файлу (например временный .ogg).

        Returns:
            Распознанный текст или None.
        """
        try:
            path = Path(file_path)
            with open(path, "rb") as f:
                audio_data = f.read()
            name = path.name or "voice.ogg"
            return await self.recognize_speech(audio_data, filename=name)
        except Exception as e:
            logger.error("Ошибка чтения голосового файла: %s", e)
            return None
