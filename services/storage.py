"""
Модуль для хранения истории диалогов в JSON-файле.
"""

import json
import asyncio
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

from config import config
from utils.logger import bot_logger


@dataclass
class Message:
    """Сообщение в диалоге."""
    role: str  # 'user', 'assistant', 'system'
    content: str
    timestamp: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'role': self.role,
            'content': self.content,
            'timestamp': self.timestamp,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Message':
        return cls(
            role=data['role'],
            content=data['content'],
            timestamp=data['timestamp'],
        )


class ChatStorage:
    """Хранилище истории диалогов в JSON-файле."""
    
    def __init__(self, history_file: Optional[str] = None):
        self.history_file = Path(history_file or config.storage.history_file)
        self._lock = asyncio.Lock()
        self._cache: Dict[int, List[Message]] = {}
        self._dirty: set = set()  # ID пользователей с несохранёнными изменениями
        self._ensure_file_exists()
    
    def _ensure_file_exists(self):
        """Создаёт файл истории, если он не существует."""
        if not self.history_file.exists():
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            self._save_to_disk({})
            bot_logger.info(f"Создан файл истории: {self.history_file}")
    
    def _load_from_disk(self) -> Dict[str, Any]:
        """Загружает данные из файла."""
        try:
            with open(self.history_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError) as e:
            bot_logger.warning(f"Ошибка загрузки истории: {e}. Создаём новый файл.")
            return {}
    
    def _save_to_disk(self, data: Dict[str, Any]):
        """Сохраняет данные на диск."""
        with open(self.history_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    async def _load_data(self):
        """Загружает данные из файла в кэш (потокобезопасно)."""
        async with self._lock:
            if not self._cache:
                data = self._load_from_disk()
                for user_id_str, messages_data in data.items():
                    user_id = int(user_id_str)
                    self._cache[user_id] = [
                        Message.from_dict(msg) for msg in messages_data
                    ]
    
    async def _save_data(self):
        """Сохраняет изменённые данные на диск."""
        async with self._lock:
            if not self._dirty:
                return
            
            # Загружаем актуальные данные с диска
            data = self._load_from_disk()
            
            # Обновляем только изменённые записи
            for user_id in self._dirty:
                if user_id in self._cache:
                    data[str(user_id)] = [
                        msg.to_dict() for msg in self._cache[user_id]
                    ]
                else:
                    # Удаляем запись, если контекст сброшен
                    data.pop(str(user_id), None)
            
            self._save_to_disk(data)
            self._dirty.clear()
            bot_logger.debug(f"История сохранена в {self.history_file}")
    
    async def get_context(self, user_id: int, max_messages: Optional[int] = None) -> List[Message]:
        """Получает контекст диалога для пользователя."""
        await self._load_data()
        
        messages = self._cache.get(user_id, [])
        
        if max_messages:
            # Возвращаем последние N сообщений
            return messages[-max_messages:]
        return messages.copy()
    
    async def add_message(self, user_id: int, role: str, content: str):
        """Добавляет сообщение в историю."""
        await self._load_data()
        
        if user_id not in self._cache:
            self._cache[user_id] = []
        
        message = Message(
            role=role,
            content=content,
            timestamp=datetime.now().isoformat(),
        )
        
        self._cache[user_id].append(message)
        self._dirty.add(user_id)
        
        # Ограничиваем размер контекста
        max_context = config.bot.max_context_messages
        if len(self._cache[user_id]) > max_context:
            # Удаляем старые сообщения, сохраняя системные
            messages = self._cache[user_id]
            system_messages = [m for m in messages if m.role == 'system']
            other_messages = [m for m in messages if m.role != 'system']
            
            # Оставляем последние сообщения
            keep_count = max_context - len(system_messages)
            self._cache[user_id] = system_messages + other_messages[-keep_count:]
        
        # Сохраняем на диск
        await self._save_data()
    
    async def clear_context(self, user_id: int):
        """Очищает контекст диалога для пользователя."""
        await self._load_data()
        
        if user_id in self._cache:
            del self._cache[user_id]
            self._dirty.add(user_id)
            await self._save_data()
            bot_logger.info(f"Контекст очищен для пользователя {user_id}")
    
    async def get_history_text(self, user_id: int, limit: int = 10) -> str:
        """Возвращает историю диалога в текстовом формате."""
        messages = await self.get_context(user_id, limit)
        
        if not messages:
            return "История диалога пуста."
        
        lines = ["📜 <b>История диалога:</b>\n"]
        
        for msg in messages:
            timestamp = msg.timestamp[:16].replace('T', ' ') if len(msg.timestamp) > 16 else msg.timestamp
            
            if msg.role == 'user':
                icon = "👤"
                role_name = "Вы"
            elif msg.role == 'assistant':
                icon = "🤖"
                role_name = "AI"
            elif msg.role == 'system':
                icon = "⚙️"
                role_name = "Система"
            else:
                icon = "❓"
                role_name = msg.role
            
            # Экранируем HTML-теги в сообщении
            content = msg.content.replace('<', '&lt;').replace('>', '&gt;')
            lines.append(f"{icon} <b>{role_name}</b> <i>({timestamp})</i>:")
            lines.append(f"{content}\n")
        
        return "\n".join(lines)
    
    async def get_all_user_ids(self) -> List[int]:
        """Возвращает список всех пользователей с историей."""
        await self._load_data()
        return list(self._cache.keys())
    
    def force_save_sync(self):
        """Синхронное сохранение данных (для graceful shutdown)."""
        if not self._dirty:
            return
        
        try:
            data = self._load_from_disk()
            for user_id in self._dirty:
                if user_id in self._cache:
                    data[str(user_id)] = [
                        msg.to_dict() for msg in self._cache[user_id]
                    ]
            self._save_to_disk(data)
            bot_logger.info("История сохранена перед выходом")
        except Exception as e:
            bot_logger.error(f"Ошибка сохранения при выходе: {e}")


# Глобальный экземпляр хранилища
storage = ChatStorage()
