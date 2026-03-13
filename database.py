"""
Модуль интеграции с базой данных PostgreSQL
Использует SQLAlchemy для работы с БД
"""
import logging
from datetime import datetime
from typing import Optional, List, Dict
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.pool import NullPool
from config import DATABASE_URL

logger = logging.getLogger(__name__)

Base = declarative_base()


class User(Base):
    """Модель пользователя Telegram"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    username = Column(String(255), nullable=True)
    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Связь с историей взаимодействий
    interactions = relationship("InteractionHistory", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User(telegram_id={self.telegram_id}, username={self.username})>"


class InteractionHistory(Base):
    """Модель истории взаимодействий с пользователями"""
    __tablename__ = 'interaction_history'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    message_type = Column(String(50), nullable=False)  # 'text' или 'voice'
    user_query = Column(Text, nullable=False)
    bot_response = Column(Text, nullable=True)
    context_used = Column(Text, nullable=True)  # Контекст из базы знаний
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Связь с пользователем
    user = relationship("User", back_populates="interactions")
    
    def __repr__(self):
        return f"<InteractionHistory(user_id={self.user_id}, message_type={self.message_type}, created_at={self.created_at})>"


class Database:
    """Класс для работы с базой данных"""
    
    def __init__(self, database_url: str):
        """
        Инициализация подключения к БД
        
        Args:
            database_url: URL подключения к PostgreSQL (формат: postgresql://user:password@host:port/dbname)
        """
        self.database_url = database_url
        # Используем NullPool для asyncpg (асинхронный драйвер)
        # Для синхронного использования используем обычный create_engine
        self.engine = create_engine(
            database_url,
            poolclass=NullPool,
            echo=False  # Установите True для отладки SQL запросов
        )
        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        logger.info("Инициализация подключения к базе данных PostgreSQL")
    
    def create_tables(self):
        """Создать все таблицы в базе данных"""
        try:
            Base.metadata.create_all(bind=self.engine)
            logger.info("Таблицы базы данных успешно созданы")
        except Exception as e:
            logger.error(f"Ошибка при создании таблиц: {e}")
            raise
    
    def get_session(self) -> Session:
        """Получить сессию для работы с БД"""
        return self.SessionLocal()
    
    def get_or_create_user(self, telegram_id: int, username: Optional[str] = None, 
                          first_name: Optional[str] = None, last_name: Optional[str] = None) -> User:
        """
        Получить пользователя из БД или создать нового
        
        Args:
            telegram_id: ID пользователя в Telegram
            username: Имя пользователя в Telegram
            first_name: Имя пользователя
            last_name: Фамилия пользователя
            
        Returns:
            Объект User
        """
        session = self.get_session()
        try:
            user = session.query(User).filter(User.telegram_id == telegram_id).first()
            if not user:
                user = User(
                    telegram_id=telegram_id,
                    username=username,
                    first_name=first_name,
                    last_name=last_name
                )
                session.add(user)
                session.commit()
                session.refresh(user)
                logger.info(f"Создан новый пользователь: telegram_id={telegram_id}")
            else:
                # Обновляем информацию о пользователе, если она изменилась
                updated = False
                if username and user.username != username:
                    user.username = username
                    updated = True
                if first_name and user.first_name != first_name:
                    user.first_name = first_name
                    updated = True
                if last_name and user.last_name != last_name:
                    user.last_name = last_name
                    updated = True
                if updated:
                    user.updated_at = datetime.utcnow()
                    session.commit()
            return user
        except Exception as e:
            session.rollback()
            logger.error(f"Ошибка при получении/создании пользователя: {e}")
            raise
        finally:
            session.close()
    
    def save_interaction(self, user_id: int, message_type: str, user_query: str, 
                        bot_response: Optional[str] = None, context_used: Optional[str] = None) -> InteractionHistory:
        """
        Сохранить взаимодействие с пользователем в историю
        
        Args:
            user_id: ID пользователя (telegram_id)
            message_type: Тип сообщения ('text' или 'voice')
            user_query: Запрос пользователя
            bot_response: Ответ бота
            context_used: Контекст из базы знаний
            
        Returns:
            Объект InteractionHistory
        """
        session = self.get_session()
        try:
            # Получаем пользователя по telegram_id
            user = session.query(User).filter(User.telegram_id == user_id).first()
            if not user:
                logger.warning(f"Пользователь с telegram_id={user_id} не найден. Создаём...")
                user = self.get_or_create_user(user_id)
                session.refresh(user)
            
            interaction = InteractionHistory(
                user_id=user.id,
                message_type=message_type,
                user_query=user_query,
                bot_response=bot_response,
                context_used=context_used
            )
            session.add(interaction)
            session.commit()
            session.refresh(interaction)
            logger.debug(f"Сохранено взаимодействие: user_id={user_id}, type={message_type}")
            return interaction
        except Exception as e:
            session.rollback()
            logger.error(f"Ошибка при сохранении взаимодействия: {e}")
            raise
        finally:
            session.close()
    
    def get_user_history(self, telegram_id: int, limit: int = 10) -> List[InteractionHistory]:
        """
        Получить историю взаимодействий пользователя
        
        Args:
            telegram_id: ID пользователя в Telegram
            limit: Максимальное количество записей
            
        Returns:
            Список объектов InteractionHistory
        """
        session = self.get_session()
        try:
            user = session.query(User).filter(User.telegram_id == telegram_id).first()
            if not user:
                return []
            
            interactions = session.query(InteractionHistory)\
                .filter(InteractionHistory.user_id == user.id)\
                .order_by(InteractionHistory.created_at.desc())\
                .limit(limit)\
                .all()
            return interactions
        except Exception as e:
            logger.error(f"Ошибка при получении истории пользователя: {e}")
            return []
        finally:
            session.close()
    
    def get_statistics(self) -> Dict:
        """
        Получить статистику использования бота
        
        Returns:
            Словарь со статистикой
        """
        session = self.get_session()
        try:
            total_users = session.query(User).count()
            total_interactions = session.query(InteractionHistory).count()
            text_messages = session.query(InteractionHistory).filter(
                InteractionHistory.message_type == 'text'
            ).count()
            voice_messages = session.query(InteractionHistory).filter(
                InteractionHistory.message_type == 'voice'
            ).count()
            
            return {
                'total_users': total_users,
                'total_interactions': total_interactions,
                'text_messages': text_messages,
                'voice_messages': voice_messages
            }
        except Exception as e:
            logger.error(f"Ошибка при получении статистики: {e}")
            return {}
        finally:
            session.close()
    
    def close(self):
        """Закрыть подключение к БД"""
        if self.engine:
            self.engine.dispose()
            logger.info("Подключение к базе данных закрыто")

