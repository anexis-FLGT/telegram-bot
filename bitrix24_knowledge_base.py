"""
Модуль для работы с базой знаний Bitrix24 API
"""
import aiohttp
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class Bitrix24KnowledgeBase:
    """Класс для работы с документацией Bitrix24 API"""
    
    def __init__(self, base_url: str = "https://apidocs.bitrix24.ru/"):
        self.base_url = base_url
        self.session: Optional[aiohttp.ClientSession] = None
        # GitHub репозиторий с актуальной документацией
        self.github_docs_base = "https://github.com/bitrix-tools/b24-rest-docs/blob/main/api-reference/"
    
    def _get_method_doc_url(self, method_name: str) -> str:
        """
        Получить рабочий URL документации для метода API
        
        Args:
            method_name: Название метода (например, 'crm.deal.add')
            
        Returns:
            URL на документацию метода
        """
        # Маппинг категорий для правильного формирования URL
        category_mapping = {
            'deal': 'deals',
            'deals': 'deals',
            'lead': 'leads',
            'leads': 'leads',
            'contact': 'contacts',
            'contacts': 'contacts',
            'company': 'companies',
            'companies': 'companies',
            'product': 'products',
            'products': 'products',
            'invoice': 'invoices',
            'invoices': 'invoices',
            'activity': 'activities',
            'activities': 'activities',
            'requisite': 'requisites',
            'requisites': 'requisites',
            'timeline': 'timeline',
            'comment': 'comments',
            'comments': 'comments',
        }
        
        # Преобразуем crm.deal.add -> crm/deals/crm-deal-add
        parts = method_name.split('.')
        if len(parts) >= 3:
            section = parts[0]  # crm
            entity = parts[1]   # deal
            action = parts[2]   # add
            
            # Преобразуем в множественное число для категории
            category = category_mapping.get(entity, entity + 's')
            
            # Формируем имя файла: crm-deal-add
            method_file = f"{section}-{entity}-{action}"
            
            # GitHub URL
            github_url = f"{self.github_docs_base}{section}/{category}/{method_file}.md"
            
            # Также пробуем официальный сайт
            official_url = f"{self.base_url}api-reference/{section}/{category}/{method_file}.html"
            
            # Возвращаем GitHub URL как основной (он более актуален)
            return github_url
        
        # Fallback: если не удалось распарсить, возвращаем поиск
        return f"{self.base_url}?q={method_name}"
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Получить или создать сессию aiohttp"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Закрыть сессию"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def search_documentation(self, query: str) -> List[Dict[str, str]]:
        """
        Поиск в документации Bitrix24 API
        
        Args:
            query: Поисковый запрос
            
        Returns:
            Список словарей с найденной информацией
        """
        try:
            session = await self._get_session()
            
            # Поиск через API документации Bitrix24
            search_url = f"{self.base_url}search/"
            params = {"q": query}
            
            async with session.get(search_url, params=params) as response:
                if response.status == 200:
                    html = await response.text()
                    return self._parse_search_results(html, query)
                else:
                    logger.warning(f"Ошибка при поиске: статус {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Ошибка при поиске документации: {e}")
            return []
    
    def _parse_search_results(self, html: str, query: str) -> List[Dict[str, str]]:
        """
        Парсинг результатов поиска из HTML
        
        Args:
            html: HTML содержимое страницы
            query: Исходный запрос
            
        Returns:
            Список словарей с результатами
        """
        results = []
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # Поиск ссылок на методы API - пробуем разные селекторы
            api_links = soup.find_all('a', href=True)
            seen_urls = set()  # Чтобы избежать дубликатов
            
            for link in api_links:
                href = link.get('href', '')
                text = link.get_text(strip=True)
                
                # Проверяем, что это ссылка на REST API метод
                if href and text and href not in seen_urls:
                    href_lower = href.lower()
                    text_lower = text.lower()
                    
                    # Ищем ссылки на методы API
                    if ('rest' in href_lower or 'api' in href_lower or 
                        'crm' in href_lower or 'deal' in href_lower or
                        'contact' in href_lower or 'company' in href_lower):
                        
                        full_url = href if href.startswith('http') else f"{self.base_url}{href.lstrip('/')}"
                        seen_urls.add(href)
                        
                        # Извлекаем описание из родительского элемента
                        snippet = text
                        parent = link.find_parent(['div', 'li', 'p', 'td'])
                        if parent:
                            parent_text = parent.get_text(strip=True, separator=' ')
                            if len(parent_text) > len(text):
                                snippet = parent_text[:200]
                        
                        results.append({
                            'title': text,
                            'url': full_url,
                            'snippet': snippet
                        })
                        
                        if len(results) >= 10:  # Ограничиваем до 10 результатов
                            break
            
            # Если результатов нет, возвращаем общую информацию
            if not results:
                results.append({
                    'title': 'Документация Bitrix24 API',
                    'url': self.base_url,
                    'snippet': f'Информация по запросу: {query}'
                })
        except Exception as e:
            logger.error(f"Ошибка при парсинге результатов: {e}")
        
        return results
    
    async def get_api_method_info(self, method_name: str) -> Optional[Dict[str, str]]:
        """
        Получить информацию о конкретном методе API
        
        Args:
            method_name: Название метода API (например, 'crm.deal.add')
            
        Returns:
            Словарь с информацией о методе или None
        """
        try:
            session = await self._get_session()
            
            # Очищаем название метода от лишних символов
            clean_method = method_name.strip('.,!?;:').replace(' ', '')
            logger.info(f"Поиск информации о методе: {clean_method}")
            
            # Пробуем разные форматы URL
            url_variants = [
                f"{self.base_url}rest/{clean_method.replace('.', '/')}/",
                f"{self.base_url}rest/{clean_method}/",
                f"{self.base_url}rest_api/{clean_method.replace('.', '/')}/",
                f"{self.base_url}api/{clean_method.replace('.', '/')}/",
            ]
            
            for method_url in url_variants:
                try:
                    logger.debug(f"Попытка загрузить: {method_url}")
                    async with session.get(method_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                        logger.debug(f"Статус ответа для {method_url}: {response.status}")
                        if response.status == 200:
                            html = await response.text()
                            method_info = self._parse_method_page(html, clean_method)
                            if method_info.get('description') or method_info.get('parameters'):
                                logger.info(f"Информация о методе {clean_method} успешно получена")
                                return method_info
                            else:
                                logger.warning(f"Метод {clean_method} найден, но описание пустое")
                                # Возвращаем хотя бы базовую структуру
                                return method_info
                except Exception as e:
                    logger.debug(f"Не удалось загрузить {method_url}: {e}")
                    continue
            
            logger.warning(f"Не удалось найти информацию о методе {clean_method}")
            return None
        except Exception as e:
            logger.error(f"Ошибка при получении информации о методе: {e}")
            return None
    
    def _parse_method_page(self, html: str, method_name: str) -> Dict[str, str]:
        """
        Парсинг страницы с описанием метода API
        
        Args:
            html: HTML содержимое страницы
            method_name: Название метода
            
        Returns:
            Словарь с информацией о методе
        """
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # Извлекаем основную информацию
            title = soup.find('h1') or soup.find('title')
            title_text = title.get_text(strip=True) if title else method_name
            
            # Ищем описание - пробуем разные селекторы
            description = (
                soup.find('div', class_='description') or
                soup.find('div', class_='method-description') or
                soup.find('p', class_='description') or
                soup.find('div', id='description') or
                soup.find('div', class_='content') or
                soup.find('p')
            )
            description_text = description.get_text(strip=True, separator=' ') if description else ''
            # Ограничиваем длину описания
            if len(description_text) > 500:
                description_text = description_text[:500] + '...'
            
            # Ищем параметры - пробуем разные селекторы
            params_section = (
                soup.find('div', class_='parameters') or
                soup.find('table', class_='parameters') or
                soup.find('div', class_='method-parameters') or
                soup.find('table') or
                soup.find('div', id='parameters') or
                soup.find('div', class_='params')
            )
            params_text = params_section.get_text(strip=True, separator='\n') if params_section else ''
            # Ограничиваем длину параметров
            if len(params_text) > 1000:
                params_text = params_text[:1000] + '...'
            
            # Ищем примеры кода
            code_example = (
                soup.find('pre', class_='code') or
                soup.find('code') or
                soup.find('div', class_='example') or
                soup.find('pre')
            )
            code_text = code_example.get_text(strip=True) if code_example else ''
            
            result = {
                'title': title_text,
                'description': description_text,
                'parameters': params_text,
                'method_name': method_name
            }
            
            if code_text:
                result['example'] = code_text[:500] if len(code_text) > 500 else code_text
            
            return result
        except Exception as e:
            logger.error(f"Ошибка при парсинге страницы метода: {e}")
            return {
                'title': method_name,
                'description': '',
                'parameters': '',
                'method_name': method_name
            }
    
    async def get_context_for_query(self, query: str) -> str:
        """
        Получить контекст из документации для запроса пользователя
        
        Args:
            query: Запрос пользователя
            
        Returns:
            Текст с контекстом из документации
        """
        query_lower = query.lower().strip()
        # Нормализуем пробелы (на случай лишних или необычных символов)
        query_normalized = ' '.join(query_lower.split())
        
        # Быстрый путь: известные фразы про обновление/удаление сделки — сразу отдаём контекст без запроса к документации
        fast_phrases = {
            'обновить сделку': 'crm.deal.update',
            'обновить сделку?': 'crm.deal.update',
            'как обновить сделку': 'crm.deal.update',
            'как обновить сделку?': 'crm.deal.update',
            'изменить сделку': 'crm.deal.update',
            'удалить сделку': 'crm.deal.delete',
        }
        for phrase, method_name in fast_phrases.items():
            if phrase in query_lower or phrase in query_normalized:
                context = f"Метод: {method_name}\n\n"
                if method_name == 'crm.deal.update':
                    context += "Обновляет сделку по ID. Параметры: id — ID сделки, fields — объект с полями (TITLE, STAGE_ID, OPPORTUNITY и т.д.).\n\n"
                    context += "Пример запроса (обновление сделки):\n```json\n{\n  \"id\": 123,\n  \"fields\": {\n    \"TITLE\": \"Новое название\",\n    \"STAGE_ID\": \"PREPARATION\",\n    \"OPPORTUNITY\": 50000\n  }\n}\n```\n\n"
                else:
                    context += "Удаляет сделку по ID. Передайте id — ID сделки.\n\n"
                context += f"Подробнее: {self._get_method_doc_url(method_name)}"
                return context
        
        # Маппинг ключевых слов на методы API
        method_mapping = {
            'добавить сделку': 'crm.deal.add',
            'создать сделку': 'crm.deal.add',
            'добавь сделку': 'crm.deal.add',
            'создай сделку': 'crm.deal.add',
            'создание сделки': 'crm.deal.add',
            'пример создания сделки': 'crm.deal.add',
            'добавить контакт': 'crm.contact.add',
            'создать контакт': 'crm.contact.add',
            'создание контакта': 'crm.contact.add',
            'пример создания контакта': 'crm.contact.add',
            'добавить компанию': 'crm.company.add',
            'создать компанию': 'crm.company.add',
            'создание компании': 'crm.company.add',
            'пример создания компании': 'crm.company.add',
            'добавить лид': 'crm.lead.add',
            'создать лид': 'crm.lead.add',
            'создание лида': 'crm.lead.add',
            'пример создания лида': 'crm.lead.add',
            'пример лида': 'crm.lead.add',
            'получить сделку': 'crm.deal.get',
            'получить контакт': 'crm.contact.get',
            'получить список сделок': 'crm.deal.list',
            'список сделок': 'crm.deal.list',
            'список контактов': 'crm.contact.list',
            'обновить сделку': 'crm.deal.update',
            'удалить сделку': 'crm.deal.delete',
        }
        
        # Дополнительные паттерны для распознавания (более гибкие)
        pattern_mapping = {
            ('добавить', 'сделк'): 'crm.deal.add',
            ('создать', 'сделк'): 'crm.deal.add',
            ('обновить', 'сделк'): 'crm.deal.update',
            ('изменить', 'сделк'): 'crm.deal.update',
            ('удалить', 'сделк'): 'crm.deal.delete',
            ('добавить', 'контакт'): 'crm.contact.add',
            ('создать', 'контакт'): 'crm.contact.add',
            ('добавить', 'компани'): 'crm.company.add',
            ('создать', 'компани'): 'crm.company.add',
            ('добавить', 'лид'): 'crm.lead.add',
            ('создать', 'лид'): 'crm.lead.add',
        }
        
        # Проверяем, есть ли прямое упоминание метода (например, "crm.deal.add")
        if '.' in query:
            # Извлекаем название метода из запроса
            method_name = None
            for word in query.split():
                clean_word = word.strip('.,!?;:()[]{}')
                if '.' in clean_word and ('crm' in clean_word.lower() or 'rest' in clean_word.lower()):
                    method_name = clean_word
                    break
            
            if method_name:
                method_info = await self.get_api_method_info(method_name)

                # Fallback-описания для ключевых методов, если документация недоступна
                direct_method_descriptions = {
                    'crm.deal.add': 'Создает новую сделку в CRM Bitrix24. Требует минимум поле TITLE (название сделки).',
                    'crm.deal.update': 'Обновляет существующую сделку. Передайте ID сделки в id и поля для изменения в fields (TITLE, STAGE_ID, OPPORTUNITY и др.).',
                    'crm.deal.get': 'Возвращает данные одной сделки по ID.',
                    'crm.deal.list': 'Возвращает список сделок с фильтрацией и сортировкой.',
                    'crm.deal.delete': 'Удаляет сделку по ID.',
                    'crm.lead.add': 'Создает новый лид в CRM Bitrix24. Требует минимум поле TITLE (название лида).',
                    'crm.contact.add': 'Создает новый контакт в CRM Bitrix24. Обычно используются поля NAME, LAST_NAME и PHONE.',
                    'crm.contact.list': 'Возвращает список контактов с фильтрацией.',
                    'crm.company.add': 'Создает новую компанию в CRM Bitrix24. Требует минимум поле TITLE (название компании).',
                }

                if method_info and (method_info.get('description') or method_info.get('parameters')):
                    # Если смогли получить информацию из документации
                    context = f"Метод: {method_info.get('title', method_name)}\n\n"
                    if method_info.get('description'):
                        context += f"Описание: {method_info['description']}\n\n"
                    if method_info.get('parameters'):
                        context += f"Параметры:\n{method_info['parameters']}\n\n"
                    if method_info.get('example'):
                        context += f"Пример:\n{method_info['example']}\n\n"
                    doc_url = self._get_method_doc_url(method_name)
                    context += f"Подробнее: {doc_url}"
                    return context
                else:
                    # Если документация не отвечает или пустая – всё равно даём информацию и ссылку
                    clean_name = method_name.strip('.,!?;:()[]{}')
                    context = f"Метод: {clean_name}\n\n"
                    if clean_name in direct_method_descriptions:
                        context += f"Описание: {direct_method_descriptions[clean_name]}\n\n"
                    context += "Основные параметры передаются в объекте fields.\n"
                    context += "Подробный список полей смотрите в официальной документации.\n\n"
                    doc_url = self._get_method_doc_url(clean_name)
                    context += f"Подробнее: {doc_url}"
                    return context
        
        # Fallback-описания для методов по ключевым словам (если страница документации недоступна)
        keyword_fallback_descriptions = {
            'crm.deal.add': 'Создает новую сделку. Параметры в fields: TITLE, STAGE_ID, CURRENCY_ID и др.',
            'crm.deal.update': 'Обновляет сделку по ID. Параметры: id — ID сделки, fields — объект с полями (TITLE, STAGE_ID, OPPORTUNITY и т.д.).',
            'crm.deal.get': 'Возвращает одну сделку по ID.',
            'crm.deal.list': 'Список сделок. Параметры фильтрации: filter, order, select.',
            'crm.deal.delete': 'Удаляет сделку по ID.',
            'crm.contact.add': 'Создает контакт. Поля: NAME, LAST_NAME, PHONE и др.',
            'crm.contact.get': 'Возвращает контакт по ID.',
            'crm.contact.list': 'Список контактов с фильтрацией.',
            'crm.company.add': 'Создает компанию. Минимум TITLE.',
            'crm.lead.add': 'Создает лид. Минимум TITLE.',
        }

        # Пытаемся определить метод по ключевым словам (проверяем по фразе и по нормализованному запросу)
        for keyword, method_name in method_mapping.items():
            if keyword not in query_lower and keyword not in query_normalized:
                continue
            try:
                method_info = await self.get_api_method_info(method_name)
                if method_info and (method_info.get('description') or method_info.get('parameters')):
                    context = f"Метод: {method_info.get('title', method_name)}\n\n"
                    if method_info.get('description'):
                        context += f"Описание: {method_info['description']}\n\n"
                    if method_info.get('parameters'):
                        context += f"Параметры:\n{method_info['parameters']}\n\n"
                    if method_info.get('example'):
                        context += f"Пример:\n{method_info['example']}\n\n"
                    doc_url = self._get_method_doc_url(method_name)
                    context += f"Подробнее: {doc_url}"
                    return context
            except Exception as e:
                logger.debug(f"get_api_method_info для {method_name}: {e}")
            # Документация недоступна или ошибка — всегда отдаём fallback
            logger.info(f"Используем fallback для метода по ключевому слову: {method_name}")
            context = f"Метод: {method_name}\n\n"
            context += keyword_fallback_descriptions.get(
                method_name,
                "Описание метода в документации Bitrix24 API."
            ) + "\n\n"
            if method_name == 'crm.deal.update':
                context += "Пример запроса (обновление сделки):\n```json\n{\n  \"id\": 123,\n  \"fields\": {\n    \"TITLE\": \"Новое название\",\n    \"STAGE_ID\": \"PREPARATION\",\n    \"OPPORTUNITY\": 50000\n  }\n}\n```\n\n"
            context += f"Подробнее: {self._get_method_doc_url(method_name)}"
            return context
        
        # Пытаемся определить метод по паттернам (обновить+сделк, изменить+сделк и т.д.)
        for pattern, method_name in pattern_mapping.items():
            if not all(word in query_lower for word in pattern):
                continue
            try:
                method_info = await self.get_api_method_info(method_name)
                if method_info and (method_info.get('description') or method_info.get('parameters')):
                    context = f"Метод: {method_info.get('title', method_name)}\n\n"
                    if method_info.get('description'):
                        context += f"Описание: {method_info['description']}\n\n"
                    if method_info.get('parameters'):
                        context += f"Параметры:\n{method_info['parameters']}\n\n"
                    if method_info.get('example'):
                        context += f"Пример:\n{method_info['example']}\n\n"
                    doc_url = self._get_method_doc_url(method_name)
                    context += f"Подробнее: {doc_url}"
                    return context
            except Exception as e:
                logger.debug(f"get_api_method_info для {method_name}: {e}")
            if method_name in keyword_fallback_descriptions:
                context = f"Метод: {method_name}\n\n"
                context += keyword_fallback_descriptions[method_name] + "\n\n"
                if method_name == 'crm.deal.update':
                    context += "Пример запроса:\n```json\n{\n  \"id\": 123,\n  \"fields\": {\n    \"TITLE\": \"Новое название\",\n    \"STAGE_ID\": \"PREPARATION\"\n  }\n}\n```\n\n"
                context += f"Подробнее: {self._get_method_doc_url(method_name)}"
                return context
        
        # Дополнительная логика: если есть слова "добавить"/"создать"/"создание"/"пример" и "сделка"/"контакт"/"компания"/"лид"
        action_words = ['добавить', 'создать', 'добавь', 'создай', 'создание', 'пример']
        entity_words = {
            'сделк': 'crm.deal.add',
            'контакт': 'crm.contact.add',
            'компани': 'crm.company.add',
            'лид': 'crm.lead.add',
        }
        
        # Базовые описания методов (fallback, если не удалось получить из документации)
        method_descriptions = {
            'crm.deal.add': 'Создает новую сделку в CRM Bitrix24. Требует обязательные поля: TITLE (название сделки).',
            'crm.contact.add': 'Создает новый контакт в CRM Bitrix24. Требует обязательные поля: NAME или LAST_NAME.',
            'crm.company.add': 'Создает новую компанию в CRM Bitrix24. Требует обязательное поле: TITLE (название компании).',
            'crm.lead.add': 'Создает новый лид в CRM Bitrix24. Требует обязательные поля: TITLE (название лида).',
        }
        
        has_action = any(action in query_lower for action in action_words)
        if has_action:
            for entity, method_name in entity_words.items():
                if entity in query_lower:
                    logger.info(f"Найден паттерн: действие + '{entity}' -> метод {method_name}")
                    method_info = await self.get_api_method_info(method_name)
                    
                    # Если метод найден и есть описание/параметры
                    if method_info and (method_info.get('description') or method_info.get('parameters')):
                        context = f"Метод: {method_info.get('title', method_name)}\n\n"
                        if method_info.get('description'):
                            context += f"Описание: {method_info['description']}\n\n"
                        if method_info.get('parameters'):
                            context += f"Параметры:\n{method_info['parameters']}\n\n"
                        if method_info.get('example'):
                            context += f"Пример:\n{method_info['example']}\n\n"
                        doc_url = self._get_method_doc_url(method_name)
                        context += f"Подробнее: {doc_url}"
                        return context
                    
                    # Fallback: возвращаем базовую информацию, даже если не удалось получить из документации
                    logger.info(f"Используем fallback для метода {method_name}")
                    context = f"Метод: {method_name}\n\n"
                    if method_name in method_descriptions:
                        context += f"Описание: {method_descriptions[method_name]}\n\n"
                    context += f"Пример использования:\n"
                    context += f"POST {self.base_url}rest/{method_name.replace('.', '/')}/\n"
                    context += f"Параметры передаются в теле запроса в формате JSON.\n\n"
                    context += f"Пример запроса:\n"
                    context += f"```json\n"
                    if method_name == 'crm.lead.add':
                        context += f'{{\n  "fields": {{\n    "TITLE": "Название лида",\n    "NAME": "Имя",\n    "LAST_NAME": "Фамилия",\n    "PHONE": [{{"VALUE": "+79001234567"}}]\n  }}\n}}\n'
                    elif method_name == 'crm.deal.add':
                        context += f'{{\n  "fields": {{\n    "TITLE": "Название сделки",\n    "STAGE_ID": "NEW",\n    "CURRENCY_ID": "RUB"\n  }}\n}}\n'
                    elif method_name == 'crm.contact.add':
                        context += f'{{\n  "fields": {{\n    "NAME": "Имя",\n    "LAST_NAME": "Фамилия",\n    "PHONE": [{{"VALUE": "+79001234567"}}]\n  }}\n}}\n'
                    elif method_name == 'crm.company.add':
                        context += f'{{\n  "fields": {{\n    "TITLE": "Название компании",\n    "PHONE": [{{"VALUE": "+79001234567"}}]\n  }}\n}}\n'
                    context += f"```\n\n"
                    doc_url = self._get_method_doc_url(method_name)
                    context += f"Подробнее: {doc_url}"
                    return context
        
        # Если метод не найден, выполняем поиск
        search_results = await self.search_documentation(query)
        
        if search_results:
            context = "Найденная информация из документации Bitrix24 API:\n\n"
            for i, result in enumerate(search_results[:3], 1):  # Берем топ-3 результата
                context += f"{i}. {result.get('title', 'Без названия')}\n"
                if result.get('snippet'):
                    snippet = result['snippet'][:200] + '...' if len(result['snippet']) > 200 else result['snippet']
                    context += f"   {snippet}\n"
                if result.get('url'):
                    context += f"   Ссылка: {result['url']}\n\n"
            return context
        
        return "Информация по вашему запросу не найдена в документации Bitrix24 API."
