"""
Обработчики команд и сообщений Telegram бота.
"""

from aiogram import Router, F, Bot
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.enums import ParseMode

from config import config
from services.storage import storage
from services.ai_service import ai_service
from utils.logger import bot_logger

router = Router()


# Приветственное сообщение
START_MESSAGE = """
👋 <b>Привет!</b> Я AI-ассистент на базе TimeWeb Cloud AI.

🤖 <b>Мои возможности:</b>
• Отвечаю на вопросы на русском языке
• Помню контекст разговора (последние 10 сообщений)
• Могу помочь с различными задачами

📋 <b>Доступные команды:</b>
/start — показать это сообщение
/new — начать новый диалог
/history — показать историю разговора
/status — проверить подключение к AI
/help — справка по командам

💬 Просто напишите мне сообщение, и я отвечу!
"""

HELP_MESSAGE = """
📖 <b>Справка по командам</b>

/start — Приветствие и описание возможностей
/new — Начать новый диалог (сбросить контекст)
/history — Показать историю текущего разговора
/status — Проверить статус подключения к AI
/help — Показать эту справку

💡 <b>Советы:</b>
• Я запоминаю контекст разговора
• Используйте /new для начала новой темы
• При проблемах проверьте /status
"""


@router.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start."""
    bot_logger.log_command(message.from_user.id, "start")
    await message.answer(START_MESSAGE, parse_mode=ParseMode.HTML)


@router.message(Command("help"))
async def cmd_help(message: Message):
    """Обработчик команды /help."""
    bot_logger.log_command(message.from_user.id, "help")
    await message.answer(HELP_MESSAGE, parse_mode=ParseMode.HTML)


@router.message(Command("new"))
async def cmd_new(message: Message):
    """Обработчик команды /new — сброс контекста."""
    bot_logger.log_command(message.from_user.id, "new")
    
    await storage.clear_context(message.from_user.id)
    
    await message.answer(
        "🔄 <b>Новый диалог начат!</b>\n\n"
        "Контекст разговора очищен. Можете задавать новые вопросы.",
        parse_mode=ParseMode.HTML
    )


@router.message(Command("history"))
async def cmd_history(message: Message):
    """Обработчик команды /history — показать историю."""
    bot_logger.log_command(message.from_user.id, "history")
    
    history_text = await storage.get_history_text(
        message.from_user.id, 
        limit=config.bot.max_context_messages
    )
    
    # Разбиваем длинные сообщения
    if len(history_text) > 4000:
        history_text = history_text[:4000] + "...\n\n<i>(История обрезана)</i>"
    
    await message.answer(history_text, parse_mode=ParseMode.HTML)


@router.message(Command("status"))
async def cmd_status(message: Message):
    """Обработчик команды /status — проверка подключения."""
    bot_logger.log_command(message.from_user.id, "status")
    
    # Отправляем сообщение о проверке
    status_msg = await message.answer("🔄 Проверяю подключение к AI...")
    
    # Проверяем соединение
    result = await ai_service.check_connection()
    
    response = result['message']
    
    if result['success']:
        response += f"\n\n📊 <b>Настройки:</b>"
        response += f"\n• Таймаут: {config.ai.request_timeout}с"
        response += f"\n• Попыток при ошибке: {config.ai.max_retries}"
        response += f"\n• Макс. сообщений в контексте: {config.bot.max_context_messages}"
    elif 'details' in result:
        response += f"\n\n<i>{result['details']}</i>"
    
    await status_msg.edit_text(response, parse_mode=ParseMode.HTML)


@router.message(F.text)
async def handle_message(message: Message):
    """Обработчик текстовых сообщений."""
    if not message.text:
        return
    
    user_id = message.from_user.id
    username = message.from_user.username
    text = message.text
    
    # Логируем полученное сообщение
    bot_logger.log_message_received(user_id, username, text)
    
    # Показываем индикатор "печатает"
    await message.bot.send_chat_action(user_id, "typing")
    
    # Получаем контекст диалога
    context_messages = await storage.get_context(user_id)
    
    # Конвертируем контекст в формат для AI
    context = [
        {"role": msg.role, "content": msg.content}
        for msg in context_messages
    ]
    
    # Отправляем запрос к AI
    result = await ai_service.send_message(text, context)
    
    if result['success']:
        # Сохраняем сообщение пользователя
        await storage.add_message(user_id, "user", text)
        
        # Сохраняем ответ AI
        ai_response = result['content']
        await storage.add_message(user_id, "assistant", ai_response)
        
        # Логируем ответ
        bot_logger.log_ai_response(
            user_id, 
            result.get('response_time', 0), 
            ai_response
        )
        
        # Отправляем ответ пользователю
        # Разбиваем длинные сообщения если нужно
        if len(ai_response) > 4000:
            # Разбиваем на части
            parts = []
            current_part = ""
            for line in ai_response.split('\n'):
                if len(current_part) + len(line) + 1 > 4000:
                    parts.append(current_part)
                    current_part = line
                else:
                    current_part += '\n' + line if current_part else line
            
            if current_part:
                parts.append(current_part)
            
            for i, part in enumerate(parts):
                await message.answer(part)
                if i < len(parts) - 1:
                    await message.bot.send_chat_action(user_id, "typing")
        else:
            await message.answer(ai_response)
    
    else:
        # Обработка ошибок
        error_msg = result.get('error', 'Неизвестная ошибка')
        error_code = result.get('error_code', 'UNKNOWN')
        
        bot_logger.error(f"Ошибка AI для пользователя {user_id}: {error_code} - {error_msg}")
        
        # Пользовательское сообщение об ошибке
        if error_code == 'TIMEOUT':
            await message.answer(
                "⏱️ <b>Превышено время ожидания</b>\n\n"
                "Попробуйте укоротить запрос или повторить позже.",
                parse_mode=ParseMode.HTML
            )
        elif error_code == 'CONNECTION_ERROR':
            await message.answer(
                "🔌 <b>Проблемы со связью</b>\n\n"
                "Не удалось подключиться к серверу AI. "
                "Пожалуйста, попробуйте позже.",
                parse_mode=ParseMode.HTML
            )
        elif error_code == 'RATE_LIMIT':
            await message.answer(
                "⏳ <b>Слишком много запросов</b>\n\n"
                "Превышен лимит запросов. Подождите немного и попробуйте снова.",
                parse_mode=ParseMode.HTML
            )
        elif error_code == 'AUTH_ERROR':
            await message.answer(
                "🔐 <b>Ошибка авторизации</b>\n\n"
                "Проблема с API ключом. Обратитесь к администратору.",
                parse_mode=ParseMode.HTML
            )
        else:
            await message.answer(
                "😔 <b>Произошла ошибка</b>\n\n"
                "Не удалось получить ответ от AI. Попробуйте позже.",
                parse_mode=ParseMode.HTML
            )


@router.message(F.photo | F.document | F.voice | F.video | F.audio)
async def handle_media(message: Message):
    """Обработчик медиа-сообщений."""
    await message.answer(
        "🖼️ <b>Медиа файлы</b>\n\n"
        "К сожалению, я пока не умею обрабатывать изображения, документы и другие медиа файлы. "
        "Пожалуйста, отправьте текстовое сообщение.",
        parse_mode=ParseMode.HTML
    )


@router.message(F.sticker)
async def handle_sticker(message: Message):
    """Обработчик стикеров."""
    await message.answer(
        "😊 Хороший стикер! Но я лучше работаю с текстом. Напишите что-нибудь!"
    )
