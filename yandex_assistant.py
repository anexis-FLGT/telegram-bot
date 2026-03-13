"""
Модуль для интеграции с Yandex Assistant API и опционально AITUNNEL (чат по OpenAI-совместимому API).
"""
import aiohttp
import logging
from typing import Optional, Dict, Any
from config import (
    YANDEX_OAUTH_TOKEN,
    YANDEX_FOLDER_ID,
    YANDEX_GPT_API_KEY,
    AITUNNEL_API_KEY,
    AITUNNEL_BASE_URL,
    AITUNNEL_CHAT_MODEL,
)

logger = logging.getLogger(__name__)


class YandexAssistant:
    """Класс для работы с Yandex Assistant API с fallback на AITUNNEL Chat"""
    
    def __init__(self):
        self.oauth_token = YANDEX_OAUTH_TOKEN
        self.folder_id = YANDEX_FOLDER_ID
        self.gpt_api_key = (YANDEX_GPT_API_KEY or "").strip() or None
        self.aitunnel_key = AITUNNEL_API_KEY
        self.aitunnel_base = AITUNNEL_BASE_URL
        self.aitunnel_chat_model = AITUNNEL_CHAT_MODEL
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Получить или создать сессию aiohttp"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Закрыть сессию"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def process_query(self, user_query: str, context: str = "", *, reply_with: str = "yandex") -> str:
        """
        Сформировать ответ на запрос пользователя.

        reply_with: "yandex" — только Yandex GPT (для текстовых сообщений),
                     "aitunnel" — только AITUNNEL Chat (для голосовых сообщений).
        """
        system_prompt = """Ты - помощник для разработчиков, работающих с API Bitrix24.
Твоя задача - давать точные, краткие и полезные ответы на вопросы разработчиков,
основываясь на предоставленной документации Bitrix24 API.
Отвечай на русском языке, будь конкретным и приводи примеры кода, если это уместно."""
        user_prompt = f"""Контекст из документации Bitrix24 API:
{context}

Вопрос пользователя: {user_query}

Дай точный и полезный ответ на основе предоставленной документации."""

        if reply_with == "aitunnel":
            # Голосовые сообщения: только AITUNNEL Chat
            if self.aitunnel_key:
                result = await self._try_aitunnel_chat(system_prompt, user_prompt)
                if result is not None:
                    return result
            return await self._simple_response(user_query, context)

        # Текстовые сообщения: Yandex GPT, при 401/ошибке — fallback на AITUNNEL Chat
        if self.gpt_api_key:
            result = await self._try_yandex_gpt(system_prompt, user_prompt, user_query, context)
            if result is not None:
                return result
            if self.aitunnel_key:
                result = await self._try_aitunnel_chat(system_prompt, user_prompt)
                if result is not None:
                    return result
        return await self._simple_response(user_query, context)

    async def _try_yandex_gpt(
        self, system_prompt: str, user_prompt: str, user_query: str, context: str
    ) -> Optional[str]:
        """Запрос к Yandex GPT. Возвращает текст ответа или None при ошибке."""
        try:
            session = await self._get_session()
            url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
            headers = {
                "Authorization": f"Api-Key {self.gpt_api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "modelUri": f"gpt://{self.folder_id}/yandexgpt/latest",
                "completionOptions": {"stream": False, "temperature": 0.3, "maxTokens": 2000},
                "messages": [
                    {"role": "system", "text": system_prompt},
                    {"role": "user", "text": user_prompt}
                ]
            }
            async with session.post(url, headers=headers, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'result' in data and 'alternatives' in data['result']:
                        alts = data['result']['alternatives']
                        if alts:
                            return alts[0].get('message', {}).get('text', '').strip() or None
                    return None
                error_text = await response.text()
                if response.status == 401:
                    logger.debug(
                        "Yandex GPT API вернул 401: ключ не подходит для LLM (ключи AQVN... — от других сервисов Yandex Cloud). "
                        "Для текста будет использован AITUNNEL (если задан AITUNNEL_API_KEY) или упрощённый ответ по контексту."
                    )
                elif response.status == 403:
                    logger.debug(
                        "Yandex GPT API вернул 403 Forbidden: у ключа нет прав на папку/облако (resource-manager.folder/cloud denied). "
                        "Выдайте сервисному аккаунту роль, например: ai.languageModels.user на каталог с YANDEX_FOLDER_ID. "
                        "Пока будет использован AITUNNEL или упрощённый ответ."
                    )
                else:
                    logger.error("Ошибка Yandex GPT API: %s - %s", response.status, error_text[:300])
                return None
        except Exception as e:
            logger.error("Ошибка при запросе к Yandex GPT: %s", e)
            return None

    async def _try_aitunnel_chat(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """Запрос к AITUNNEL Chat Completions (OpenAI-совместимый API). Возвращает текст или None."""
        if not self.aitunnel_key:
            return None
        try:
            session = await self._get_session()
            url = f"{self.aitunnel_base}chat/completions"
            headers = {
                "Authorization": f"Bearer {self.aitunnel_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": self.aitunnel_chat_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "max_tokens": 2000,
                "temperature": 0.3
            }
            async with session.post(url, headers=headers, json=payload) as response:
                if response.status != 200:
                    logger.warning("AITUNNEL Chat: HTTP %s - %s", response.status, (await response.text())[:300])
                    return None
                data = await response.json()
                choice = (data.get("choices") or [None])[0]
                if not choice:
                    return None
                msg = choice.get("message") or {}
                text = (msg.get("content") or "").strip()
                return text or None
        except Exception as e:
            logger.error("Ошибка при запросе к AITUNNEL Chat: %s", e)
            return None
    
    async def _simple_response(self, user_query: str, context: str) -> str:
        """
        Упрощенная обработка запроса без Yandex GPT API
        
        Args:
            user_query: Запрос пользователя
            context: Контекст из базы знаний
            
        Returns:
            Простой ответ на основе контекста
        """
        if context and context != "Информация по вашему запросу не найдена в документации Bitrix24 API.":
            response = f"На основе документации Bitrix24 API:\n\n{context}\n\n"
            response += "Для получения более подробной информации посетите: https://apidocs.bitrix24.ru/"
            return response
        else:
            return f"""К сожалению, не удалось найти точную информацию по вашему запросу: "{user_query}"

Попробуйте:
1. Уточнить название метода API (например, crm.deal.add)
2. Переформулировать вопрос
3. Посетить документацию напрямую: https://apidocs.bitrix24.ru/

Если вы ищете информацию о конкретном методе, укажите его название в формате: раздел.метод (например, crm.deal.add)"""
