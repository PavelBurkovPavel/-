"""
Модуль цветного логирования для Telegram бота.
"""

import logging
import sys
from datetime import datetime
from typing import Optional

try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    COLORAMA_AVAILABLE = True
except ImportError:
    COLORAMA_AVAILABLE = False
    # Заглушки для цветов
    class _Fore:
        GREEN = ''
        BLUE = ''
        YELLOW = ''
        RED = ''
        CYAN = ''
        MAGENTA = ''
        WHITE = ''
        RESET = ''
    class _Style:
        BRIGHT = ''
        RESET_ALL = ''
    Fore = _Fore()
    Style = _Style()


class ColoredFormatter(logging.Formatter):
    """Форматтер с цветным выводом в терминал."""
    
    # Цвета для разных уровней логирования
    LEVEL_COLORS = {
        'DEBUG': Fore.CYAN,
        'INFO': Fore.GREEN,
        'WARNING': Fore.YELLOW,
        'ERROR': Fore.RED,
        'CRITICAL': Fore.RED + Style.BRIGHT,
    }
    
    # Цвета для разных типов событий
    MESSAGE_RECEIVED = Fore.GREEN
    AI_RESPONSE = Fore.BLUE
    USER_INFO = Fore.CYAN
    SYSTEM_INFO = Fore.MAGENTA
    
    def format(self, record: logging.LogRecord) -> str:
        # Добавляем цвет в зависимости от уровня
        level_color = self.LEVEL_COLORS.get(record.levelname, '')
        
        # Форматируем время
        timestamp = datetime.fromtimestamp(record.created).strftime('%H:%M:%S')
        
        # Основной формат
        if hasattr(record, 'colored'):
            # Если уже раскрашено, не добавляем префикс уровня
            return f"{Fore.WHITE}[{timestamp}]{Fore.RESET} {record.getMessage()}"
        
        return f"{Fore.WHITE}[{timestamp}]{Fore.RESET} {level_color}{record.levelname}{Fore.RESET}: {record.getMessage()}"


class BotLogger:
    """Кастомный логгер для бота с цветным выводом."""
    
    def __init__(self, name: str = 'telegram_bot'):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)
        
        # Убираем стандартные обработчики
        self.logger.handlers = []
        
        # Обработчик для консоли
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(ColoredFormatter())
        self.logger.addHandler(console_handler)
        
        # Статистика
        self.stats = {
            'messages_received': 0,
            'messages_sent': 0,
            'users': set(),
            'errors': 0,
            'start_time': datetime.now(),
        }
    
    def _color_msg(self, msg: str, color: str) -> str:
        """Добавляет цвет к сообщению."""
        if COLORAMA_AVAILABLE:
            return f"{color}{msg}{Fore.RESET}"
        return msg
    
    def log_message_received(self, user_id: int, username: Optional[str], text: str):
        """Логирует полученное сообщение (зелёный)."""
        self.stats['messages_received'] += 1
        self.stats['users'].add(user_id)
        
        user_str = f"@{username}" if username else f"ID:{user_id}"
        msg = (f"{self.MESSAGE_RECEIVED}📩 Получено сообщение{Fore.RESET} | "
               f"{self.USER_INFO}Пользователь: {user_str}{Fore.RESET} | "
               f"Текст: {text[:100]}{'...' if len(text) > 100 else ''}")
        
        record = self.logger.makeRecord(
            self.logger.name, logging.INFO, '', 0, msg, (), None
        )
        record.colored = True
        self.logger.handle(record)
    
    def log_ai_response(self, user_id: int, response_time: float, text: str):
        """Логирует ответ AI (синий)."""
        self.stats['messages_sent'] += 1
        
        msg = (f"{self.AI_RESPONSE}🤖 Ответ AI{Fore.RESET} | "
               f"{self.USER_INFO}Пользователь: ID:{user_id}{Fore.RESET} | "
               f"{self.SYSTEM_INFO}Время: {response_time:.2f}с{Fore.RESET} | "
               f"Текст: {text[:100]}{'...' if len(text) > 100 else ''}")
        
        record = self.logger.makeRecord(
            self.logger.name, logging.INFO, '', 0, msg, (), None
        )
        record.colored = True
        self.logger.handle(record)
    
    def log_api_request(self, method: str, url: str, status: Optional[int] = None, 
                       response_time: Optional[float] = None, error: Optional[str] = None):
        """Логирует запрос к API."""
        if error:
            msg = (f"{Fore.RED}❌ API Ошибка{Fore.RESET} | "
                   f"{method} {url} | {error}")
            self.stats['errors'] += 1
            self.logger.error(msg)
        elif status:
            status_color = Fore.GREEN if 200 <= status < 300 else Fore.YELLOW if status < 500 else Fore.RED
            msg = (f"{Fore.CYAN}🌐 API Запрос{Fore.RESET} | "
                   f"{method} {url} | "
                   f"{status_color}Статус: {status}{Fore.RESET} | "
                   f"Время: {response_time:.2f}с" if response_time else '')
            
            record = self.logger.makeRecord(
                self.logger.name, logging.INFO, '', 0, msg, (), None
            )
            record.colored = True
            self.logger.handle(record)
        else:
            msg = (f"{Fore.CYAN}🌐 API Запрос{Fore.RESET} | "
                   f"{method} {url}")
            
            record = self.logger.makeRecord(
                self.logger.name, logging.DEBUG, '', 0, msg, (), None
            )
            record.colored = True
            self.logger.handle(record)
    
    def log_command(self, user_id: int, command: str):
        """Логирует выполнение команды."""
        msg = (f"{Fore.MAGENTA}⚡ Команда{Fore.RESET} | "
               f"{self.USER_INFO}Пользователь: ID:{user_id}{Fore.RESET} | "
               f"/{command}")
        
        record = self.logger.makeRecord(
            self.logger.name, logging.INFO, '', 0, msg, (), None
        )
        record.colored = True
        self.logger.handle(record)
    
    def log_warning(self, msg: str):
        """Логирует предупреждение (жёлтый)."""
        self.logger.warning(f"{Fore.YELLOW}⚠️ {msg}{Fore.RESET}")
    
    def log_error(self, msg: str):
        """Логирует ошибку (красный)."""
        self.stats['errors'] += 1
        self.logger.error(f"{Fore.RED}❌ {msg}{Fore.RESET}")
    
    def log_info(self, msg: str):
        """Логирует информацию."""
        self.logger.info(msg)
    
    def log_debug(self, msg: str):
        """Логирует отладочную информацию."""
        self.logger.debug(msg)
    
    def print_startup_banner(self):
        """Выводит баннер при запуске."""
        banner = f"""
{Fore.CYAN}╔═══════════════════════════════════════════════════════════════╗
║                  🤖 Telegram AI Bot 🤖                         ║
║              TimeWeb Cloud AI Integration                      ║
╚═══════════════════════════════════════════════════════════════╝{Fore.RESET}
"""
        print(banner)
        self.logger.info(f"{Fore.GREEN}Бот запущен!{Fore.RESET}")
    
    def print_stats(self):
        """Выводит статистику сессии при выходе."""
        duration = datetime.now() - self.stats['start_time']
        hours, remainder = divmod(int(duration.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        
        stats_msg = f"""
{Fore.CYAN}╔═══════════════════════════════════════════════════════════════╗
║                    📊 Статистика сессии                        ║
╠═══════════════════════════════════════════════════════════════╣
║  ⏱️  Длительность:    {hours:02d}:{minutes:02d}:{seconds:02d}                              ║
║  📩 Сообщений получено:   {self.stats['messages_received']:<6}                          ║
║  📤 Сообщений отправлено: {self.stats['messages_sent']:<6}                          ║
║  👥 Уникальных пользователей: {len(self.stats['users']):<4}                          ║
║  ❌ Ошибок:               {self.stats['errors']:<6}                          ║
╚═══════════════════════════════════════════════════════════════╝{Fore.RESET}
"""
        print(stats_msg)
    
    def debug(self, msg: str):
        self.log_debug(msg)
    
    def info(self, msg: str):
        self.log_info(msg)
    
    def warning(self, msg: str):
        self.log_warning(msg)
    
    def error(self, msg: str):
        self.log_error(msg)


# Глобальный экземпляр логгера
bot_logger = BotLogger()
