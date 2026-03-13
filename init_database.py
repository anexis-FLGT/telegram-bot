"""
Скрипт для инициализации базы данных PostgreSQL
Создаёт все необходимые таблицы
"""
import logging
from database import Database, Base
from config import DATABASE_URL

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


def main():
    """Инициализация базы данных"""
    try:
        logger.info("Инициализация базы данных...")
        logger.info(f"Подключение к БД: {DATABASE_URL.split('@')[1] if '@' in DATABASE_URL else DATABASE_URL}")
        
        db = Database(DATABASE_URL)
        db.create_tables()
        
        logger.info("✅ База данных успешно инициализирована!")
        logger.info("Созданы таблицы:")
        logger.info("  - users (пользователи Telegram)")
        logger.info("  - interaction_history (история взаимодействий)")
        
    except Exception as e:
        logger.error(f"❌ Ошибка при инициализации базы данных: {e}")
        logger.error("\nУбедитесь, что:")
        logger.error("1. PostgreSQL установлен и запущен")
        logger.error("2. База данных создана (CREATE DATABASE bitrix24_bot;)")
        logger.error("3. Параметры подключения в .env корректны")
        raise


if __name__ == '__main__':
    main()

