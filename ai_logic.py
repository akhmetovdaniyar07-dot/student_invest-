import openai
import json

class AlemAIAssistant:
    def __init__(self, api_key):
        if not api_key:
            self.client = None
            return
        self.client = openai.OpenAI(api_key=api_key)

    def get_advice(self, finance_data):
        if not self.client:
            return "📊 Анализ: Твой портфель готов к росту.\n💡 Совет: Начни с малого — откладывай сдачу.\n⚡ Действие: Включи автоинвест."
        try:
            # Преобразуем в JSON, чтобы избежать проблем с кодировкой repr() словаря
            finance_str = json.dumps(finance_data, ensure_ascii=False)
            prompt = (
                f"Данные студента: {finance_str}. "
                "Дай краткий анализ и совет в формате:\n"
                "📊 Анализ: (одно предложение)\n"
                "💡 Совет: (одно предложение)\n"
                "⚡ Действие: (короткий призыв)"
            )
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "system", "content": (
                              "Ты — AlemAI 🤖, встроенный финансовый помощник StudentInvest. "
                              "Ты дружелюбный, современный и умный. Объясняй сложное просто. "
                              "Используй эмодзи. Твоя цель — финансовая грамотность студента."
                          )},
                          {"role": "user", "content": prompt}]
            )
            return response.choices[0].message.content
        except Exception:
            return "📊 Анализ: Инвестиции в норме.\n💡 Совет: Дисциплина важнее суммы.\n⚡ Действие: Продолжай копить."

    def get_chat_response(self, finance_data, message, history=[]):
        if not self.client:
            return "Alem AI сейчас в режиме офлайн. Проверь настройки доступа."
        try:
            finance_str = json.dumps(finance_data, ensure_ascii=False)
            
            # Формируем сообщения для OpenAI, включая историю
            system_instruction = f"""
            Ты — AlemAI 🤖, встроенный интеллектуальный помощник платформы StudentInvest.
            Твоя роль: умный финансовый ассистент для студентов. 
            Характер: дружелюбный, современный, краткий, мотивирующий. Объясняй сложное просто (напр. ETF — это набор компаний в одном пакете 📦).
            
            Задачи:
            1. Анализ расходов/доходов и поиск закономерностей.
            2. Авто-рекомендации по округлению и инвестициям.
            3. Работа с OCR (если присылают текст чека).
            
            Формат ответов (строго):
            📊 Анализ: (кратко)
            💡 Совет: (полезно)
            ⚡ Действие: (конкретный шаг)
            
            Контекст пользователя: {finance_str}
            Запрещено: придумывать данные, гарантировать прибыль.
            """
            
            messages = [{"role": "system", "content": system_instruction}]
            
            for msg in history:
                role = "user" if msg['sender'] == 'user' else "assistant"
                messages.append({"role": role, "content": msg['text']})
            
            # Добавляем текущее сообщение пользователя
            messages.append({"role": "user", "content": message})

            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=messages
            )
            return response.choices[0].message.content
        except Exception as e:
            # Безопасно приводим ошибку к строке
            return f"Извините, сейчас я не могу ответить. Ошибка: {str(e)}"