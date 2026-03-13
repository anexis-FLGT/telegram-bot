"""
Основной модуль Telegram-бота
"""
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from config import TELEGRAM_BOT_TOKEN, TELEGRAPH_HELP_URL
from bitrix24_knowledge_base import Bitrix24KnowledgeBase
from yandex_assistant import YandexAssistant
from aitunnel_whisper import AitunnelWhisper
from database import Database
import os
import tempfile

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Глобальные объекты для работы с базой знаний, ассистентом и распознаванием голоса (AITUNNEL Whisper)
knowledge_base = Bitrix24KnowledgeBase()
assistant = YandexAssistant()
speech_transcriber = AitunnelWhisper()

# Инициализация базы данных (опционально, если DATABASE_URL задан)
db = None
try:
    from config import DATABASE_URL
    if DATABASE_URL:
        db = Database(DATABASE_URL)
        db.create_tables()  # Создаём таблицы при первом запуске
        logger.info("База данных инициализирована")
except Exception as e:
    logger.warning(f"База данных не инициализирована: {e}. Бот будет работать без сохранения истории.")

# Текст со списком примеров вопросов для кнопки Help
EXAMPLES_MESSAGE = """📋 Примеры вопросов, которые можно задать боту

• Как создать сделку через API?
• Метод crm.deal.add — какие параметры нужны?
• Как добавить контакт через REST API?
• Параметры для создания лида
• Пример создания компании
• Как получить список сделок?
• Метод crm.contact.list
• crm.lead.add — описание и пример
• Как обновить сделку?
• Документация по crm.company.add

Можно писать текстом или отправить голосовое сообщение.

Документация: https://apidocs.bitrix24.ru/"""


def get_help_keyboard():
    """Клавиатура с кнопкой «Примеры вопросов» (ссылка на Telegraph или вывод в чат)."""
    if TELEGRAPH_HELP_URL:
        button = InlineKeyboardButton(
            "📋 Примеры вопросов (Telegraph)",
            url=TELEGRAPH_HELP_URL
        )
    else:
        button = InlineKeyboardButton(
            "📋 Примеры вопросов",
            callback_data="show_examples"
        )
    return InlineKeyboardMarkup([[button]])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_message = """👋 Привет! Я бот-помощник для разработчиков Bitrix24 API.

Я могу помочь вам:
• Найти информацию о методах API Bitrix24
• Ответить на вопросы по документации
• Предоставить примеры использования API

Просто задайте мне вопрос текстом или голосом!

Примеры вопросов:
• "Как создать сделку через API?"
• "Метод crm.deal.add"
• "Параметры для создания контакта"

Команды:
/start - Начать работу
/help - Показать справку
"""
    await update.message.reply_text(
        welcome_message,
        reply_markup=get_help_keyboard()
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = """📚 Справка по использованию бота

Я использую Yandex Assistant для понимания ваших вопросов и базу знаний Bitrix24 API для поиска информации.

Как задать вопрос:
1. Просто напишите ваш вопрос текстом
2. Или отправьте голосовое сообщение

Примеры вопросов:
• "Как добавить сделку через REST API?"
• "Метод crm.deal.add - какие параметры нужны?"
• "Как получить список контактов?"
• "Пример создания лида"

Для получения более подробной информации:
https://apidocs.bitrix24.ru/
"""
    await update.message.reply_text(
        help_text,
        reply_markup=get_help_keyboard()
    )


async def button_help_examples(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатия кнопки «Примеры вопросов» (если ссылка на Telegraph не задана)."""
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(EXAMPLES_MESSAGE, reply_markup=get_help_keyboard())


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений"""
    user_query = update.message.text
    user = update.effective_user
    user_id = user.id
    
    logger.info(f"Получен запрос от пользователя {user_id}: {user_query}")
    
    # Сохраняем пользователя в БД
    if db:
        try:
            db.get_or_create_user(
                telegram_id=user_id,
                username=user.username,
                first_name=user.first_name,
                last_name=user.last_name
            )
        except Exception as e:
            logger.error(f"Ошибка при сохранении пользователя в БД: {e}")
    
    # Отправляем сообщение о том, что бот думает
    thinking_message = await update.message.reply_text("🤔 Ищу информацию в документации Bitrix24 API...")
    
    context_used = None
    bot_response = None
    
    try:
        # Получаем контекст из базы знаний
        context_used = await knowledge_base.get_context_for_query(user_query)
        
        # Обрабатываем запрос через Yandex Assistant
        bot_response = await assistant.process_query(user_query, context_used)
        
        # Удаляем сообщение "думаю" и отправляем ответ
        await thinking_message.delete()
        await update.message.reply_text(bot_response)
        
        # Сохраняем взаимодействие в БД
        if db:
            try:
                db.save_interaction(
                    user_id=user_id,
                    message_type='text',
                    user_query=user_query,
                    bot_response=bot_response,
                    context_used=str(context_used)[:1000] if context_used else None  # Ограничиваем длину
                )
            except Exception as e:
                logger.error(f"Ошибка при сохранении взаимодействия в БД: {e}")
        
    except Exception as e:
        logger.error(f"Ошибка при обработке сообщения: {e}")
        await thinking_message.delete()
        error_message = (
            "❌ Произошла ошибка при обработке вашего запроса. "
            "Попробуйте еще раз или обратитесь к документации: https://apidocs.bitrix24.ru/"
        )
        await update.message.reply_text(error_message)
        
        # Сохраняем ошибку в БД
        if db:
            try:
                db.save_interaction(
                    user_id=user_id,
                    message_type='text',
                    user_query=user_query,
                    bot_response=error_message,
                    context_used=None
                )
            except Exception as e:
                logger.error(f"Ошибка при сохранении ошибки в БД: {e}")


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик голосовых сообщений"""
    voice_message = update.message.voice
    
    # Отправляем сообщение о том, что бот обрабатывает голос
    processing_message = await update.message.reply_text("🎤 Обрабатываю голосовое сообщение...")
    
    try:
        # Получаем файл голосового сообщения
        file = await context.bot.get_file(voice_message.file_id)
        
        # Скачиваем файл во временную директорию
        tmp_path = None
        with tempfile.NamedTemporaryFile(delete=False, suffix='.ogg') as tmp_file:
            tmp_path = tmp_file.name
        
        # Скачиваем файл
        await file.download_to_drive(tmp_path)
        
        try:
            # Распознаём речь через AITUNNEL (Whisper API)
            recognized_text = await speech_transcriber.recognize_telegram_voice(tmp_path)
            
            if recognized_text:
                await processing_message.edit_text(f"📝 Распознанный текст: {recognized_text}\n\n🤔 Ищу информацию...")
                
                # Сохраняем пользователя в БД
                user = update.effective_user
                if db:
                    try:
                        db.get_or_create_user(
                            telegram_id=user.id,
                            username=user.username,
                            first_name=user.first_name,
                            last_name=user.last_name
                        )
                    except Exception as e:
                        logger.error(f"Ошибка при сохранении пользователя в БД: {e}")

                # Получаем контекст из базы знаний
                context = await knowledge_base.get_context_for_query(recognized_text)
                
                # Ответ по голосу формируем через AITUNNEL Chat (не Yandex GPT)
                response = await assistant.process_query(recognized_text, context, reply_with="aitunnel")
                
                # Отправляем ответ
                await processing_message.edit_text(response)
                
                # Сохраняем взаимодействие в БД
                if db:
                    try:
                        db.save_interaction(
                            user_id=user.id,
                            message_type='voice',
                            user_query=recognized_text,
                            bot_response=response,
                            context_used=str(context)[:1000] if context else None
                        )
                    except Exception as e:
                        logger.error(f"Ошибка при сохранении взаимодействия в БД: {e}")
            else:
                # Если распознавание не удалось, но это может быть временная ошибка прав
                # Пробуем обработать как текстовый запрос с подсказкой
                await processing_message.edit_text(
                    "⚠️ Не удалось распознать голосовое сообщение.\n\n"
                    "Возможные причины:\n"
                    "• Не задан AITUNNEL_API_KEY в настройках бота\n"
                    "• Плохое качество аудио или тихий голос\n\n"
                    "Пожалуйста, отправьте ваш вопрос **текстом** — бот работает с текстовыми запросами.\n\n"
                    "Примеры:\n"
                    "• \"Как создать сделку через API?\"\n"
                    "• \"Метод crm.deal.add\"\n"
                    "• \"Пример создания лида\""
                )
        
        finally:
            # Удаляем временный файл
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        
    except Exception as e:
        logger.error(f"Ошибка при обработке голосового сообщения: {e}")
        await processing_message.edit_text(
            "⚠️ Ошибка при обработке голоса.\n\n"
            "Пожалуйста, отправьте ваш вопрос **текстом** — бот работает с текстовыми запросами."
        )


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Update {update} caused error {context.error}")


async def post_init(application: Application) -> None:
    """Инициализация после запуска бота. Устанавливаем меню команд рядом с полем ввода."""
    await application.bot.set_my_commands([
        BotCommand("start", "Начать работу / Перезапуск"),
        BotCommand("help", "Справка и примеры вопросов"),
    ])
    logger.info("Бот инициализирован и готов к работе")


async def post_shutdown(application: Application) -> None:
    """Корректное завершение работы бота"""
    logger.info("Завершение работы бота...")
    await knowledge_base.close()
    await assistant.close()
    await speech_transcriber.close()
    logger.info("Бот остановлен")


def main():
    """Основная функция запуска бота"""
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN не установлен в переменных окружения")
    
    # Создаем приложение
    application = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    
    # Регистрируем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(button_help_examples, pattern="^show_examples$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(MessageHandler(filters.VOICE, handle_voice))
    application.add_error_handler(error_handler)
    
    # Запускаем бота
    logger.info("Запуск бота...")
    try:
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except KeyboardInterrupt:
        logger.info("Получен сигнал прерывания")


if __name__ == '__main__':
    main()
