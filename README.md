# 🤖 Telegram AI Bot

Telegram-бот с интеграцией TimeWeb Cloud AI для общения на русском языке.

## 📋 Требования

- Python 3.10+
- Telegram Bot Token (получить у [@BotFather](https://t.me/BotFather))
- TimeWeb Cloud AI API Key

## 🚀 Быстрый старт

### 1. Установка зависимостей

```bash
# Создайте виртуальное окружение (рекомендуется)
python -m venv venv

# Активируйте окружение
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Установите зависимости
pip install -r requirements.txt
```

### 2. Настройка переменных окружения

Скопируйте файл `.env.example` в `.env` и заполните своими данными:

```bash
cp .env.example .env
```

Отредактируйте файл `.env`:

```env
# Telegram Bot Token (получить у @BotFather)
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here

# TimeWeb Cloud AI API Key
TW_API_KEY=your_timeweb_api_key_here

# TimeWeb Cloud AI API URL (опционально, по умолчанию используется из примера)
TW_API_URL=https://agent.timeweb.cloud/api/v1/cloud-ai/agents/8fa60e79-b8ba-4afe-9f9c-701d96462e90/v1

# Настройки бота (опционально)
MAX_CONTEXT_MESSAGES=10
REQUEST_TIMEOUT=60
MAX_RETRIES=3
HISTORY_FILE=chat_history.json
```

### 3. Запуск бота

```bash
python main.py
```

## 📁 Структура проекта

```
telegram_bot/
├── .env                    # Переменные окружения (не коммитить!)
├── .env.example            # Пример конфигурации
├── requirements.txt        # Зависимости Python
├── README.md              # Этот файл
├── config.py              # Конфигурация приложения
├── main.py                # Точка входа
├── bot/
│   ├── __init__.py
│   └── handlers.py        # Обработчики команд и сообщений
├── services/
│   ├── __init__.py
│   ├── ai_service.py      # Интеграция с TimeWeb AI
│   └── storage.py         # Хранение истории диалогов
└── utils/
    ├── __init__.py
    └── logger.py          # Цветное логирование
```

## 🤖 Команды бота

| Команда | Описание |
|---------|----------|
| `/start` | Приветствие и описание возможностей |
| `/new` | Начать новый диалог (сбросить контекст) |
| `/history` | Показать историю текущего разговора |
| `/status` | Проверить статус подключения к AI |
| `/help` | Справка по командам |

## 📊 Логирование

Бот выводит цветные логи в терминал:

- 🟢 **Зелёный** — получено сообщение
- 🔵 **Синий** — ответ AI  
- 🟡 **Жёлтый** — предупреждения
- 🔴 **Красный** — ошибки

При завершении работы выводится статистика сессии.

## ⚙️ Настройки

Все настройки задаются через переменные окружения в файле `.env`:

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `TELEGRAM_BOT_TOKEN` | Токен бота от @BotFather | — |
| `TW_API_KEY` | API ключ TimeWeb Cloud AI | — |
| `TW_API_URL` | URL API TimeWeb AI | см. .env.example |
| `MAX_CONTEXT_MESSAGES` | Максимум сообщений в контексте | 10 |
| `REQUEST_TIMEOUT` | Таймаут запроса к AI (сек) | 60 |
| `MAX_RETRIES` | Попыток при ошибке | 3 |
| `HISTORY_FILE` | Файл истории диалогов | chat_history.json |

## 🛠️ Разработка

### Добавление новой команды

1. Откройте `bot/handlers.py`
2. Добавьте обработчик:

```python
@router.message(Command("mycommand"))
async def cmd_mycommand(message: Message):
    bot_logger.log_command(message.from_user.id, "mycommand")
    await message.answer("Ответ на команду!")
```

### Изменение системного промпта

Отредактируйте метод `_prepare_messages` в `services/ai_service.py`:

```python
messages.append({
    "role": "system",
    "content": "Ваш новый системный промпт..."
})
```

## 🐛 Отладка

Для включения отладочных сообщений измените уровень логирования в `utils/logger.py`:

```python
self.logger.setLevel(logging.DEBUG)  # Вместо logging.INFO
```

## 📄 Лицензия

MIT License

## 🤝 Поддержка

При возникновении проблем:
1. Проверьте логи в терминале
2. Убедитесь, что `.env` настроен правильно
3. Проверьте подключение к интернету
4. Запустите `/status` в боте для проверки API
