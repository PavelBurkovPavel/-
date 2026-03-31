"""
Сервис для взаимодействия с TimeWeb Cloud AI API.
"""

import asyncio
from typing import List, Dict, Any, Optional, AsyncGenerator
import aiohttp
from aiohttp import ClientTimeout, ClientError

from config import config, AIConfig
from utils.logger import bot_logger


class TimeWebAIService:
    """Сервис для работы с TimeWeb Cloud AI API."""
    
    def __init__(self, ai_config: Optional[AIConfig] = None):
        self.config = ai_config or config.ai
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Получает или создаёт HTTP-сессию."""
        if self.session is None or self.session.closed:
            timeout = ClientTimeout(total=self.config.request_timeout)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self.session
    
    async def close(self):
        """Закрывает HTTP-сессию."""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    def _prepare_messages(self, context: List[Dict[str, str]], user_message: str) -> List[Dict[str, str]]:
        """Подготавливает список сообщений для API."""
        messages = []
        
        # Добавляем системное сообщение
        messages.append({
            "role": "system",
            "content": (
                "Ты — полезный ассистент. Отвечай на русском языке. "
                "Будь вежливым, кратким и по делу."
            )
        })
        
        # Добавляем контекст (без системных сообщений)
        for msg in context:
            if msg.get('role') != 'system':
                messages.append({
                    "role": msg['role'],
                    "content": msg['content']
                })
        
        # Добавляем текущее сообщение пользователя
        messages.append({
            "role": "user",
            "content": user_message
        })
        
        return messages
    
    async def send_message(
        self, 
        user_message: str, 
        context: List[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Отправляет сообщение в AI и возвращает ответ.
        
        Args:
            user_message: Сообщение пользователя
            context: История диалога
            
        Returns:
            Словарь с ответом или ошибкой
        """
        if context is None:
            context = []
        
        messages = self._prepare_messages(context, user_message)
        
        # Подготавливаем запрос
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": "gpt-4o-mini",  # Можно изменить на нужную модель
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 2000,
        }
        
        session = await self._get_session()
        
        last_error = None
        
        for attempt in range(1, self.config.max_retries + 1):
            start_time = asyncio.get_event_loop().time()
            
            try:
                bot_logger.log_api_request("POST", self.config.api_url)
                
                async with session.post(
                    self.config.api_url,
                    headers=headers,
                    json=payload,
                ) as response:
                    elapsed = asyncio.get_event_loop().time() - start_time
                    
                    bot_logger.log_api_request(
                        "POST", 
                        self.config.api_url,
                        status=response.status,
                        response_time=elapsed
                    )
                    
                    if response.status == 200:
                        data = await response.json()
                        
                        # Извлекаем текст ответа
                        content = self._extract_response_text(data)
                        
                        return {
                            "success": True,
                            "content": content,
                            "response_time": elapsed,
                            "raw_response": data,
                        }
                    
                    elif response.status == 401:
                        error_msg = "Ошибка авторизации. Проверьте API ключ."
                        bot_logger.error(error_msg)
                        return {
                            "success": False,
                            "error": error_msg,
                            "error_code": "AUTH_ERROR",
                        }
                    
                    elif response.status == 429:
                        error_msg = "Превышен лимит запросов. Попробуйте позже."
                        if attempt < self.config.max_retries:
                            bot_logger.warning(f"Rate limit, попытка {attempt + 1}...")
                            await asyncio.sleep(self.config.retry_delay * attempt)
                            continue
                        return {
                            "success": False,
                            "error": error_msg,
                            "error_code": "RATE_LIMIT",
                        }
                    
                    elif response.status >= 500:
                        error_msg = f"Ошибка сервера: {response.status}"
                        if attempt < self.config.max_retries:
                            bot_logger.warning(f"Server error {response.status}, попытка {attempt + 1}...")
                            await asyncio.sleep(self.config.retry_delay * attempt)
                            continue
                        return {
                            "success": False,
                            "error": error_msg,
                            "error_code": "SERVER_ERROR",
                        }
                    
                    else:
                        error_text = await response.text()
                        error_msg = f"HTTP ошибка {response.status}: {error_text[:200]}"
                        bot_logger.error(error_msg)
                        return {
                            "success": False,
                            "error": error_msg,
                            "error_code": f"HTTP_{response.status}",
                        }
            
            except asyncio.TimeoutError:
                elapsed = asyncio.get_event_loop().time() - start_time
                last_error = f"Превышен таймаут ({elapsed:.1f}с)"
                bot_logger.log_api_request(
                    "POST", 
                    self.config.api_url,
                    error=last_error
                )
                
                if attempt < self.config.max_retries:
                    bot_logger.warning(f"Таймаут, попытка {attempt + 1}...")
                    await asyncio.sleep(self.config.retry_delay * attempt)
                    continue
                
                return {
                    "success": False,
                    "error": "Превышено время ожидания ответа. Попробуйте укоротить запрос или повторить позже.",
                    "error_code": "TIMEOUT",
                }
            
            except ClientError as e:
                last_error = f"Ошибка соединения: {str(e)}"
                bot_logger.log_api_request(
                    "POST", 
                    self.config.api_url,
                    error=last_error
                )
                
                if attempt < self.config.max_retries:
                    bot_logger.warning(f"Ошибка соединения, попытка {attempt + 1}...")
                    await asyncio.sleep(self.config.retry_delay * attempt)
                    continue
                
                return {
                    "success": False,
                    "error": "Проблемы со связью, попробуйте позже",
                    "error_code": "CONNECTION_ERROR",
                }
            
            except Exception as e:
                last_error = f"Неожиданная ошибка: {str(e)}"
                bot_logger.error(last_error)
                return {
                    "success": False,
                    "error": "Произошла внутренняя ошибка. Попробуйте позже.",
                    "error_code": "INTERNAL_ERROR",
                }
        
        # Если все попытки исчерпаны
        return {
            "success": False,
            "error": last_error or "Неизвестная ошибка",
            "error_code": "UNKNOWN_ERROR",
        }
    
    def _extract_response_text(self, data: Dict[str, Any]) -> str:
        """Извлекает текст ответа из JSON-ответа API."""
        try:
            # Стандартный формат OpenAI-compatible API
            if 'choices' in data and len(data['choices']) > 0:
                choice = data['choices'][0]
                if 'message' in choice:
                    return choice['message'].get('content', '')
                elif 'text' in choice:
                    return choice['text']
            
            # Альтернативные форматы
            if 'response' in data:
                return data['response']
            
            if 'text' in data:
                return data['text']
            
            if 'content' in data:
                return data['content']
            
            if 'output' in data:
                return data['output']
            
            # Если не удалось найти текст, возвращаем всё как строку
            return str(data)
        
        except Exception as e:
            bot_logger.error(f"Ошибка извлечения текста ответа: {e}")
            return str(data)
    
    async def check_connection(self) -> Dict[str, Any]:
        """Проверяет подключение к API."""
        try:
            messages = [
                {"role": "user", "content": "Привет"}
            ]
            
            headers = {
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            }
            
            payload = {
                "model": "gpt-4o-mini",
                "messages": messages,
                "max_tokens": 10,
            }
            
            session = await self._get_session()
            
            async with session.post(
                self.config.api_url,
                headers=headers,
                json=payload,
                timeout=ClientTimeout(total=10)
            ) as response:
                if response.status == 200:
                    return {
                        "success": True,
                        "status": "connected",
                        "message": "✅ Подключение к TimeWeb AI установлено",
                    }
                else:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "status": "error",
                        "message": f"❌ Ошибка подключения: HTTP {response.status}",
                        "details": error_text[:200],
                    }
        
        except asyncio.TimeoutError:
            return {
                "success": False,
                "status": "timeout",
                "message": "❌ Превышен таймаут при проверке подключения",
            }
        
        except ClientError as e:
            return {
                "success": False,
                "status": "connection_error",
                "message": f"❌ Ошибка соединения: {str(e)}",
            }
        
        except Exception as e:
            return {
                "success": False,
                "status": "error",
                "message": f"❌ Неожиданная ошибка: {str(e)}",
            }


# Глобальный экземпляр сервиса
ai_service = TimeWebAIService()
