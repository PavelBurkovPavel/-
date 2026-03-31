"""
Конфигурация бота.
"""

import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()


@dataclass
class BotConfig:
    """Конфигурация Telegram бота."""
    token: str
    max_context_messages: int = 10


@dataclass
class AIConfig:
    """Конфигурация TimeWeb Cloud AI."""
    api_key: str
    api_url: str
    request_timeout: int = 60
    max_retries: int = 3
    retry_delay: float = 1.0  # секунды между попытками


@dataclass
class StorageConfig:
    """Конфигурация хранилища."""
    history_file: str = "chat_history.json"


@dataclass
class Config:
    """Общая конфигурация приложения."""
    bot: BotConfig
    ai: AIConfig
    storage: StorageConfig


def load_config() -> Config:
    """Загружает конфигурацию из переменных окружения."""
    
    # Telegram Bot Token
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not bot_token:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN не задан! "
            "Создайте файл .env на основе .env.example"
        )
    
    # TimeWeb AI API Key
    tw_api_key = os.getenv('TW_API_KEY')
    if not tw_api_key:
        raise ValueError(
            "TW_API_KEY не задан! "
            "Создайте файл .env на основе .env.example"
        )
    
    # TimeWeb AI API URL
    tw_api_url = os.getenv(
        'TW_API_URL',
        'https://agent.timeweb.cloud/api/v1/cloud-ai/agents/8fa60e79-b8ba-4afe-9f9c-701d96462e90/v1'
    )
    
    return Config(
        bot=BotConfig(
            token=bot_token,
            max_context_messages=int(os.getenv('MAX_CONTEXT_MESSAGES', '10')),
        ),
        ai=AIConfig(
            api_key=tw_api_key,
            api_url=tw_api_url,
            request_timeout=int(os.getenv('REQUEST_TIMEOUT', '60')),
            max_retries=int(os.getenv('MAX_RETRIES', '3')),
        ),
        storage=StorageConfig(
            history_file=os.getenv('HISTORY_FILE', 'chat_history.json'),
        ),
    )


# Глобальный экземпляр конфигурации
config = load_config()
