# Telegram-бот для Bitrix24 API на базе Yandex Assistant

Интеллектуальный чат-бот для Telegram, который помогает разработчикам находить информацию в документации API Bitrix24. Бот использует Yandex GPT для обработки текстовых запросов и AITUNNEL (Whisper) для распознавания голосовых сообщений, формируя точные ответы на основе технической документации.

## Возможности

- 🤖 Понимание естественного языка через Yandex GPT (Yandex Cloud)
- 📚 Поиск информации в документации Bitrix24 API
- 🎙 Распознавание голосовых сообщений через AITUNNEL (модель Whisper‑1)
- 💬 Текстовые и голосовые вопросы от разработчиков
- 🎯 Точные и краткие ответы на вопросы разработчиков
- 🔍 Поиск методов API и их параметров

## Требования

- Python 3.8 или выше
- PostgreSQL 12 или выше (для хранения пользователей и истории взаимодействий)
- Telegram Bot Token (получить у [@BotFather](https://t.me/BotFather))
- Yandex Cloud аккаунт (для Yandex GPT API, опционально, для текстовых запросов)
- Аккаунт AITUNNEL и API‑ключ (для распознавания голоса и, при необходимости, ответов по голосовым сообщениям)
- Доступ к интернету для работы с документацией Bitrix24 и внешними API

## Установка

1. Клонируйте репозиторий или скачайте файлы проекта

2. Установите зависимости:
```bash
pip install -r requirements.txt
```

3. Создайте файл `.env` в корне проекта и добавьте необходимые переменные:
```env
# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here

# Yandex Cloud Configuration (опционально, для текстовых запросов)
YANDEX_CLOUD_ID=your_yandex_cloud_id
YANDEX_FOLDER_ID=your_yandex_folder_id
YANDEX_OAUTH_TOKEN=your_yandex_oauth_token

# Yandex GPT Configuration (опционально)
YANDEX_GPT_API_KEY=your_yandex_gpt_api_key

# AITUNNEL Configuration (для голосовых сообщений и, при желании, ответов по голосу)
AITUNNEL_API_KEY=sk-aitunnel-your_key_here
# AITUNNEL_BASE_URL=https://api.aitunnel.ru/v1/
# AITUNNEL_WHISPER_MODEL=whisper-1
# AITUNNEL_CHAT_MODEL=gpt-4o-mini

# PostgreSQL Database Configuration (опционально, но рекомендуется)
# Вариант 1: Использовать отдельные параметры
DB_HOST=localhost
DB_PORT=5432
DB_NAME=bitrix24_bot
DB_USER=postgres
DB_PASSWORD=your_postgres_password

# Вариант 2: Использовать полный URL (приоритет над отдельными параметрами)
# DATABASE_URL=postgresql://postgres:password@localhost:5432/bitrix24_bot

# Bitrix24 API Documentation URL
BITRIX24_API_DOCS_URL=https://apidocs.bitrix24.ru/
```

### Получение токенов

#### Telegram Bot Token
1. Откройте Telegram и найдите [@BotFather](https://t.me/BotFather)
2. Отправьте команду `/newbot`
3. Следуйте инструкциям для создания бота
4. Скопируйте полученный токен в `.env` файл

#### Yandex Cloud (опционально)
1. Зарегистрируйтесь на [Yandex Cloud](https://cloud.yandex.ru/)
2. Создайте каталог (folder)
3. Получите OAuth токен в разделе "Сервисные аккаунты"
4. Создайте API ключ для Yandex GPT (если планируете использовать)

## Запуск

Запустите бота командой:
```bash
python bot.py
```

Бот начнет работать и будет отвечать на сообщения в Telegram.

## Использование

1. Найдите вашего бота в Telegram по имени, которое вы указали при создании
2. Отправьте команду `/start` для начала работы
3. Задавайте вопросы о Bitrix24 API текстом или голосом

### Примеры вопросов

- "Как создать сделку через API?"
- "Метод crm.deal.add - какие параметры нужны?"
- "Как получить список контактов?"
- "Пример создания лида"
- "Параметры для метода crm.company.add"

## Структура проекта

```
tg_bot/
├── bot.py                          # Основной модуль бота
├── config.py                       # Конфигурация и загрузка переменных окружения
├── bitrix24_knowledge_base.py      # Модуль для работы с документацией Bitrix24
├── yandex_assistant.py             # Интеграция с Yandex GPT (и AITUNNEL Chat при необходимости)
├── aitunnel_whisper.py             # Интеграция с AITUNNEL (Whisper) для распознавания голоса
├── requirements.txt                # Зависимости проекта
├── .env                            # Переменные окружения (не коммитится)
├── .gitignore                      # Игнорируемые файлы
└── README.md                       # Документация
```

## Архитектура

Проект состоит из следующих основных компонентов:

1. **bot.py** - Telegram-бот, обрабатывает сообщения пользователей
2. **database.py** - Модуль интеграции с PostgreSQL:
   - Хранение информации о пользователях
   - Сохранение истории взаимодействий
   - Использует SQLAlchemy ORM
3. **bitrix24_knowledge_base.py** - Работа с документацией Bitrix24 API:
   - Поиск в документации
   - Парсинг страниц методов API
   - Извлечение контекста для запросов
4. **yandex_assistant.py** - Интеграция с Yandex GPT (и AITUNNEL Chat при необходимости):
   - Обработка текстовых запросов
   - Формирование ответов на основе контекста из документации
5. **aitunnel_whisper.py** - Интеграция с AITUNNEL (Whisper):
   - Распознавание речи (STT) из голосовых сообщений Telegram
   - Передача распознанного текста в общую логику обработки
6. **config.py** - Управление конфигурацией и переменными окружения

## Особенности реализации

- Асинхронная обработка запросов через `aiohttp`
- Парсинг HTML документации через `BeautifulSoup`
- Интеграция с Yandex GPT API для обработки текстовых запросов
- Распознавание голосовых сообщений через AITUNNEL (Whisper‑1)
- Обработка ошибок и логирование
- Поддержка текстовых и голосовых сообщений

## Разработка

### Добавление новых функций

1. Для улучшения поиска в документации - модифицируйте `bitrix24_knowledge_base.py`
2. Для изменения логики ответов - редактируйте `yandex_assistant.py`
3. Для добавления новых команд бота - обновите `bot.py`

### Логирование

Все события логируются в консоль. Для изменения уровня логирования измените параметр `level` в `bot.py`:
```python
logging.basicConfig(level=logging.DEBUG)  # Для детального логирования
```

## Ограничения

- Для работы с голосовыми сообщениями требуется действующий аккаунт AITUNNEL и корректно настроенный API‑ключ
- Поиск в документации зависит от структуры сайта Bitrix24
- Yandex GPT API требует активного аккаунта Yandex Cloud и настроенных прав доступа

## Лицензия

Проект создан в образовательных целях.

## Поддержка

При возникновении проблем:
1. Проверьте правильность настройки переменных окружения
2. Убедитесь, что все зависимости установлены
3. Проверьте логи бота на наличие ошибок
4. Убедитесь, что у вас есть доступ к интернету

## Ссылки

- [Документация Bitrix24 API](https://apidocs.bitrix24.ru/)
- [Документация python-telegram-bot](https://python-telegram-bot.org/)
- [Yandex Cloud](https://cloud.yandex.ru/)
- [Yandex GPT](https://yandex.cloud/ru/docs/yandexgpt/)
#   t e l e g r a m - b o t 
 
 
