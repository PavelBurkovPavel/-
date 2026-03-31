"""
Главный файл для запуска Telegram бота.
"""

import asyncio
import signal
import sys
from contextlib import suppress

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode

from config import config
from bot.handlers import router
from services.storage import storage
from services.ai_service import ai_service
from utils.logger import bot_logger


class BotApp:
    """Приложение Telegram бота."""
    
    def __init__(self):
        self.bot: Bot | None = None
        self.dp: Dispatcher | None = None
        self._shutdown_event = asyncio.Event()
        self._is_running = False
    
    async def startup(self):
        """Инициализация бота."""
        bot_logger.print_startup_banner()
        
        # Создаём бота
        self.bot = Bot(
            token=config.bot.token,
            parse_mode=ParseMode.HTML
        )
        
        # Создаём диспетчер
        self.dp = Dispatcher()
        self.dp.include_router(router)
        
        # Проверяем подключение к AI
        bot_logger.info("Проверка подключения к TimeWeb AI...")
        status = await ai_service.check_connection()
        
        if status['success']:
            bot_logger.info(status['message'])
        else:
            bot_logger.warning(f"{status['message']} — бот будет работать с возможными ошибками")
        
        # Получаем информацию о боте
        try:
            bot_info = await self.bot.get_me()
            bot_logger.info(f"Бот @{bot_info.username} готов к работе!")
            bot_logger.info(f"Имя: {bot_info.full_name}")
        except Exception as e:
            bot_logger.error(f"Ошибка получения информации о боте: {e}")
            raise
    
    async def run(self):
        """Запускает бота."""
        await self.startup()
        
        self._is_running = True
        
        # Настраиваем обработчики сигналов для graceful shutdown
        loop = asyncio.get_event_loop()
        
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, self._signal_handler)
            except NotImplementedError:
                # Windows не поддерживает add_signal_handler для некоторых сигналов
                pass
        
        try:
            # Запускаем polling
            bot_logger.info("Запуск polling... (нажмите Ctrl+C для остановки)")
            
            await self.dp.start_polling(
                self.bot,
                skip_updates=True,  # Пропускаем накопившиеся обновления
                on_shutdown=self._on_shutdown,
            )
        
        except Exception as e:
            bot_logger.error(f"Ошибка в работе бота: {e}")
        
        finally:
            await self.shutdown()
    
    def _signal_handler(self):
        """Обработчик сигналов остановки."""
        bot_logger.info("\nПолучен сигнал остановки...")
        self._shutdown_event.set()
        
        # Останавливаем polling
        if self.dp:
            self.dp.stop_polling()
    
    async def _on_shutdown(self):
        """Вызывается при остановке polling."""
        await self.shutdown()
    
    async def shutdown(self):
        """Корректное завершение работы."""
        if not self._is_running:
            return
        
        self._is_running = False
        bot_logger.info("Завершение работы...")
        
        # Сохраняем данные
        try:
            storage.force_save_sync()
        except Exception as e:
            bot_logger.error(f"Ошибка сохранения данных: {e}")
        
        # Закрываем сессию AI
        try:
            await ai_service.close()
        except Exception as e:
            bot_logger.error(f"Ошибка закрытия AI сервиса: {e}")
        
        # Закрываем бота
        if self.bot:
            try:
                await self.bot.session.close()
            except Exception as e:
                bot_logger.error(f"Ошибка закрытия сессии бота: {e}")
        
        # Выводим статистику
        bot_logger.print_stats()
        
        bot_logger.info("Бот остановлен. До свидания!")


def main():
    """Точка входа."""
    # Настраиваем обработчик Ctrl+C для Windows
    if sys.platform == 'win32':
        signal.signal(signal.SIGINT, lambda s, f: asyncio.create_task(app.shutdown()))
    
    app = BotApp()
    
    try:
        asyncio.run(app.run())
    except KeyboardInterrupt:
        # Ctrl+C нажат
        pass
    except Exception as e:
        bot_logger.error(f"Критическая ошибка: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
