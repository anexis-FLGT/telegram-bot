"""
Конфигурационный модуль для загрузки переменных окружения
"""
import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')

# Yandex Cloud Configuration
YANDEX_CLOUD_ID = os.getenv('YANDEX_CLOUD_ID')
YANDEX_FOLDER_ID = os.getenv('YANDEX_FOLDER_ID')
YANDEX_OAUTH_TOKEN = os.getenv('YANDEX_OAUTH_TOKEN')

# Yandex GPT Configuration
YANDEX_GPT_API_KEY = os.getenv('YANDEX_GPT_API_KEY')

# AITUNNEL — голос: транскрипция (Whisper whisper-1) и ответы на голосовые (Chat)
# Регистрация: https://aitunnel.ru , раздел «Ключи». Формат ключа: sk-aitunnel-xxx
AITUNNEL_API_KEY = (os.getenv('AITUNNEL_API_KEY') or '').strip() or None
AITUNNEL_BASE_URL = os.getenv('AITUNNEL_BASE_URL', 'https://api.aitunnel.ru/v1/').rstrip('/') + '/'
# Модель транскрипции голоса (AITUNNEL): whisper-1
AITUNNEL_WHISPER_MODEL = os.getenv('AITUNNEL_WHISPER_MODEL', 'whisper-1')
# Модель для ответов на голосовые сообщения (AITUNNEL Chat)
AITUNNEL_CHAT_MODEL = os.getenv('AITUNNEL_CHAT_MODEL', 'gpt-4o-mini')

# Bitrix24 API Documentation URL
BITRIX24_API_DOCS_URL = os.getenv('BITRIX24_API_DOCS_URL', 'https://apidocs.bitrix24.ru/')

# Ссылка на страницу Telegraph с примерами вопросов (опционально).
# Создайте страницу на https://telegra.ph и вставьте сюда URL.
TELEGRAPH_HELP_URL = os.getenv('TELEGRAPH_HELP_URL', '')

# PostgreSQL Database Configuration
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'bitrix24_bot')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'postgres')

# Формируем URL подключения к БД
# Формат: postgresql://user:password@host:port/dbname
# Чтобы отключить БД (бота без сохранения истории), задайте в .env: DATABASE_URL=
_DEFAULT_DATABASE_URL = f'postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
_db_url = os.getenv('DATABASE_URL')
if _db_url is None:
    DATABASE_URL = _DEFAULT_DATABASE_URL
elif isinstance(_db_url, str) and _db_url.strip() == '':
    DATABASE_URL = None
else:
    DATABASE_URL = _db_url

# Проверка обязательных переменных
REQUIRED_VARS = ['TELEGRAM_BOT_TOKEN']
missing_vars = [var for var in REQUIRED_VARS if not globals().get(var)]
if missing_vars:
    raise ValueError(f"Отсутствуют обязательные переменные окружения: {', '.join(missing_vars)}")
