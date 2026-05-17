import os
import json
import requests
import asyncio
import base64
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

# ==================== КОНФИГУРАЦИЯ ====================
BOT_TOKEN = "8845228411:AAEa4D0igwAjBf3f-J-_cmRXKx1wM8rDRcM"
CRYVEN_API_KEY = "@ouehy:9PXemzVR"
CRYVEN_API_BASE_URL = "http://cryven.info"

# Полные URL эндпоинтов
CRYVEN_SEARCH_URL = f"{CRYVEN_API_BASE_URL}/api/search"
CRYVEN_TELEGRAM_URL = f"{CRYVEN_API_BASE_URL}/api/telegram/search"
CRYVEN_PHOTO_URL = f"{CRYVEN_API_BASE_URL}/api/photo/search"

# Настройки
PHOTO_MAX_SIZE = 5 * 1024 * 1024
REQUEST_TIMEOUT = 60

# Папка для хранения HTML отчетов
REPORTS_DIR = "reports"
os.makedirs(REPORTS_DIR, exist_ok=True)

# ==================== ИНИЦИАЛИЗАЦИЯ ====================
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


class SearchStates(StatesGroup):
    waiting_for_photo = State()


def extract_data_from_results(data):
    """Рекурсивное извлечение всех данных из JSON"""

    phones = []
    emails = []
    names = []
    birthdates = []
    locations = []
    banks = []

    def extract_recursive(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                key_lower = str(key).lower()
                value_str = str(value) if value else ""

                if any(x in key_lower for x in ['phone', 'tel', 'mobile']):
                    if value and value_str not in phones and len(value_str) > 5:
                        phones.append(value_str)
                elif 'email' in key_lower:
                    if value and value_str not in emails and '@' in value_str:
                        emails.append(value_str)
                elif any(x in key_lower for x in ['name', 'fio', 'fullname']):
                    if value and value_str not in names and len(value_str) > 2:
                        names.append(value_str)
                elif any(x in key_lower for x in ['birth', 'born', 'bdate']):
                    if value and value_str not in birthdates:
                        birthdates.append(value_str)
                elif any(x in key_lower for x in ['location', 'address', 'country', 'region', 'city']):
                    if value and value_str not in locations:
                        locations.append(value_str)
                elif 'bank' in key_lower:
                    if value and value_str not in banks:
                        banks.append(value_str)

                extract_recursive(value)
        elif isinstance(obj, list):
            for item in obj:
                extract_recursive(item)

    extract_recursive(data)

    return {
        'phones': list(dict.fromkeys(phones))[:10],
        'emails': list(dict.fromkeys(emails))[:5],
        'names': list(dict.fromkeys(names))[:5],
        'birthdates': list(dict.fromkeys(birthdates))[:3],
        'locations': list(dict.fromkeys(locations))[:5],
        'banks': list(dict.fromkeys(banks))[:5]
    }


def create_html_report(search_query: str, results: dict, search_type: str = "auto") -> str:
    """Создает HTML отчет"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"report_{timestamp}.html"
    filepath = os.path.join(REPORTS_DIR, filename)

    success = results.get('success', False)

    html = f'''<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>CRYVEN Report - {search_query}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #0a0a1a 0%, #1a0a2a 50%, #0a0a1a 100%);
            color: #e0e0e0;
            padding: 20px;
            min-height: 100vh;
        }}
        .container {{
            max-width: 1000px;
            margin: 0 auto;
            background: rgba(30, 20, 50, 0.7);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 30px;
            border: 1px solid rgba(156, 89, 209, 0.3);
        }}
        .header {{
            text-align: center;
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 2px solid #9c59d1;
        }}
        .header h1 {{
            font-size: 32px;
            background: linear-gradient(135deg, #9c59d1, #7b2cbf);
            -webkit-background-clip: text;
            background-clip: text;
            color: transparent;
        }}
        .badge {{
            display: inline-block;
            padding: 5px 15px;
            border-radius: 20px;
            background: rgba(156, 89, 209, 0.2);
            border: 1px solid #9c59d1;
            color: #9c59d1;
            margin: 5px;
        }}
        .info-card {{
            background: rgba(20, 15, 35, 0.8);
            border-radius: 15px;
            padding: 20px;
            margin-bottom: 20px;
            border-left: 4px solid #9c59d1;
        }}
        .info-title {{
            font-size: 20px;
            font-weight: bold;
            color: #9c59d1;
            margin-bottom: 15px;
        }}
        .info-row {{
            margin: 10px 0;
            padding: 8px;
            background: rgba(156, 89, 209, 0.05);
            border-radius: 8px;
        }}
        .stats {{
            margin-top: 30px;
            padding-top: 20px;
            border-top: 1px solid rgba(156, 89, 209, 0.3);
            text-align: center;
            color: #888;
        }}
        .error-message {{
            background: rgba(244, 67, 54, 0.1);
            border: 1px solid #f44336;
            border-radius: 10px;
            padding: 20px;
            text-align: center;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔍 CRYVEN SEARCH REPORT</h1>
            <div>
                <span class="badge">API v1.0</span>
                <span class="badge">{search_type}</span>
            </div>
        </div>'''

    if success:
        result_data = results.get('results', {})
        extracted = extract_data_from_results(result_data)

        html += f'''
        <div class="info-card">
            <div class="info-title">📋 ИНФОРМАЦИЯ</div>
            <div class="info-row">📝 Запрос: {search_query}</div>
            <div class="info-row">🎯 Тип: {results.get('detected_type', 'Не определен')}</div>
            <div class="info-row">📡 Источник: {results.get('detected_source', 'Не определен')}</div>
            <div class="info-row">⏱ Время: {results.get('execution_time', 0):.2f} сек</div>
            <div class="info-row">📅 Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
        </div>'''

        if extracted['phones']:
            html += f'''
        <div class="info-card">
            <div class="info-title">📱 ТЕЛЕФОНЫ</div>'''
            for phone in extracted['phones']:
                html += f'<div class="info-row">{phone}</div>'
            html += '</div>'

        if extracted['emails']:
            html += f'''
        <div class="info-card">
            <div class="info-title">📧 EMAIL</div>'''
            for email in extracted['emails']:
                html += f'<div class="info-row">{email}</div>'
            html += '</div>'

        if extracted['names']:
            html += f'''
        <div class="info-card">
            <div class="info-title">👤 ФИО</div>'''
            for name in extracted['names']:
                html += f'<div class="info-row">{name}</div>'
            html += '</div>'

        if extracted['birthdates']:
            html += f'''
        <div class="info-card">
            <div class="info-title">🎂 ДАТА РОЖДЕНИЯ</div>'''
            for date in extracted['birthdates']:
                html += f'<div class="info-row">{date}</div>'
            html += '</div>'

        if extracted['locations']:
            html += f'''
        <div class="info-card">
            <div class="info-title">🌍 ЛОКАЦИЯ</div>'''
            for loc in extracted['locations']:
                html += f'<div class="info-row">{loc}</div>'
            html += '</div>'

        if extracted['banks']:
            html += f'''
        <div class="info-card">
            <div class="info-title">🏦 БАНКИ</div>'''
            for bank in extracted['banks']:
                html += f'<div class="info-row">{bank}</div>'
            html += '</div>'

        total = len(extracted['phones']) + len(extracted['emails']) + len(extracted['names'])
        html += f'''
        <div class="stats">
            <span>🔍 CRYVEN Search API</span>
            <span>📊 Всего найдено: {total}</span>
        </div>'''
    else:
        html += f'''
        <div class="error-message">
            <h3>❌ ОШИБКА</h3>
            <p>{results.get('error', 'Неизвестная ошибка')}</p>
        </div>'''

    html += '''
    </div>
</body>
</html>'''

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html)

    return filename


def format_short_message(search_query: str, results: dict, execution_time: float = 0) -> str:
    """Форматирует краткое сообщение"""
    output = []
    output.append(f"🔍 <b>Результат поиска</b>\n")
    output.append(f"📝 <b>Запрос:</b> {search_query}")
    output.append(f"⏱ <b>Время:</b> {execution_time:.1f} сек\n")

    if not results.get('success'):
        output.append("❌ <b>Ошибка!</b>")
        output.append(f"📛 {results.get('error', 'Неизвестная ошибка')}")
        return '\n'.join(output)

    result_data = results.get('results', {})
    extracted = extract_data_from_results(result_data)

    if extracted['phones']:
        output.append(f"\n📱 <b>Телефоны:</b>")
        for phone in extracted['phones'][:3]:
            output.append(f"└ {phone}")
        if len(extracted['phones']) > 3:
            output.append(f"└ и ещё {len(extracted['phones']) - 3}")

    if extracted['names']:
        output.append(f"\n👤 <b>ФИО:</b>")
        for name in extracted['names'][:2]:
            output.append(f"└ {name}")

    if extracted['birthdates']:
        output.append(f"\n🎂 <b>Дата рождения:</b>")
        for date in extracted['birthdates'][:2]:
            output.append(f"└ {date}")

    if extracted['locations']:
        output.append(f"\n🌎 <b>Локация:</b>")
        for loc in extracted['locations'][:2]:
            output.append(f"└ {loc}")

    if not any([extracted['phones'], extracted['names'], extracted['birthdates'], extracted['locations']]):
        output.append("\n❌ <b>Информация не найдена</b>")

    return '\n'.join(output)


async def search_cryven(search_query: str, method: str = "lite") -> dict:
    """Выполняет поиск через CRYVEN API"""

    params = {
        "key": CRYVEN_API_KEY,
        "search": search_query,
        "type": "auto",
        "method": method,
        "source": "auto"
    }

    try:
        start_time = datetime.now()
        response = requests.get(CRYVEN_SEARCH_URL, params=params, timeout=REQUEST_TIMEOUT)
        execution_time = (datetime.now() - start_time).total_seconds()

        if response.status_code == 200:
            data = response.json()
            data['execution_time'] = execution_time
            return data
        else:
            return {"success": False, "error": f"Ошибка API: {response.status_code}"}
    except Exception as e:
        return {"success": False, "error": f"Ошибка: {str(e)}"}


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    welcome_text = """
🔮 <b>CRYVEN Search Bot</b>

<b>✨ Возможности:</b>
• Поиск по телефону, email, ФИО
• Поиск в Telegram (Sherlock)
• Красивые HTML отчеты

<b>📝 Как использовать:</b>
Просто отправьте любой текст для поиска

<b>⚡ Команды:</b>
/search [запрос] - Поиск
/lite [запрос] - Быстрый поиск
/telegram [username] - Telegram Sherlock

<b>📊 Формат ответа:</b>
• Краткая информация в чате
• Полный HTML отчет по кнопке
"""
    await message.answer(welcome_text, parse_mode="HTML")


@dp.message(Command("search"))
async def cmd_search(message: types.Message):
    args = message.text.split(maxsplit=1)

    if len(args) < 2:
        await message.answer("❌ Укажите поисковый запрос.\nПример: /search 79999999999")
        return

    search_query = args[1]

    status_msg = await message.answer(f"🔍 <b>Поиск:</b> {search_query}\n⏳ Обработка...", parse_mode="HTML")

    results = await search_cryven(search_query)
    exec_time = results.get('execution_time', 0)

    short_msg = format_short_message(search_query, results, exec_time)

    html_filename = create_html_report(search_query, results, "search")

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 ПОЛНЫЙ ОТЧЕТ", callback_data=f"report_{html_filename}")]
    ])

    await status_msg.edit_text(short_msg, parse_mode="HTML", reply_markup=keyboard)


@dp.message(Command("lite"))
async def cmd_lite_search(message: types.Message):
    args = message.text.split(maxsplit=1)

    if len(args) < 2:
        await message.answer("❌ Укажите запрос.\nПример: /lite 79999999999")
        return

    search_query = args[1]

    status_msg = await message.answer(f"⚡ <b>Быстрый поиск:</b> {search_query}\n⏳ Обработка...", parse_mode="HTML")

    results = await search_cryven(search_query, method="lite")
    exec_time = results.get('execution_time', 0)

    short_msg = format_short_message(search_query, results, exec_time)

    html_filename = create_html_report(search_query, results, "lite")

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 ПОЛНЫЙ ОТЧЕТ", callback_data=f"report_{html_filename}")]
    ])

    await status_msg.edit_text(short_msg, parse_mode="HTML", reply_markup=keyboard)


@dp.message(Command("telegram"))
async def cmd_telegram(message: types.Message):
    args = message.text.split(maxsplit=1)

    if len(args) < 2:
        await message.answer("❌ Укажите Telegram username.\nПример: /telegram @username")
        return

    username = args[1]

    status_msg = await message.answer(f"🔍 <b>Поиск в Telegram:</b> {username}\n⏳ Подождите...", parse_mode="HTML")

    params = {
        "key": CRYVEN_API_KEY,
        "search": username
    }

    try:
        start_time = datetime.now()
        response = requests.get(CRYVEN_TELEGRAM_URL, params=params, timeout=REQUEST_TIMEOUT)
        exec_time = (datetime.now() - start_time).total_seconds()

        if response.status_code == 200:
            results = response.json()
            results['execution_time'] = exec_time

            short_msg = format_short_message(username, results, exec_time)
            html_filename = create_html_report(username, results, "telegram")

            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📊 ПОЛНЫЙ ОТЧЕТ", callback_data=f"report_{html_filename}")]
            ])

            await status_msg.edit_text(short_msg, parse_mode="HTML", reply_markup=keyboard)
        else:
            await status_msg.edit_text(f"❌ Ошибка: {response.status_code}")
    except Exception as e:
        await status_msg.edit_text(f"❌ Ошибка: {str(e)}")


@dp.callback_query()
async def handle_callback(callback: types.CallbackQuery):
    if callback.data.startswith("report_"):
        filename = callback.data.replace("report_", "")
        filepath = os.path.join(REPORTS_DIR, filename)

        if os.path.exists(filepath):
            document = FSInputFile(filepath)
            await callback.message.answer_document(
                document,
                caption="📄 <b>Полный HTML отчет</b>",
                parse_mode="HTML"
            )
            await callback.answer("✅ Отчет отправлен")
        else:
            await callback.answer("❌ Файл не найден", show_alert=True)


@dp.message(Command("photo"))
async def cmd_photo_start(message: types.Message, state: FSMContext):
    await state.set_state(SearchStates.waiting_for_photo)
    await message.answer(
        "📸 <b>Поиск по фото</b>\n\n"
        "Отправьте фото для поиска.\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML"
    )


@dp.message(SearchStates.waiting_for_photo)
async def process_photo(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Поиск отменен")
        return

    status_msg = await message.answer("🔍 <b>Обработка фото...</b>\n⏳ Пожалуйста, подождите", parse_mode="HTML")

    try:
        if message.photo:
            photo = message.photo[-1]
            file = await bot.get_file(photo.file_id)

            if file.file_size > PHOTO_MAX_SIZE:
                await status_msg.edit_text(f"❌ Файл слишком большой. Максимум: 5 MB")
                await state.clear()
                return

            file_path = await bot.download_file(file.file_path)
            image_base64 = base64.b64encode(file_path.read()).decode('utf-8')

            mime_type = "image/jpeg"
            if file.file_path.endswith('.png'):
                mime_type = "image/png"

            image_data = f"data:{mime_type};base64,{image_base64}"

            params = {
                "key": CRYVEN_API_KEY,
                "image_base64": image_data
            }

            start_time = datetime.now()
            response = requests.get(CRYVEN_PHOTO_URL, params=params, timeout=REQUEST_TIMEOUT)
            exec_time = (datetime.now() - start_time).total_seconds()

        else:
            await status_msg.edit_text("❌ Отправьте фото")
            return

        if response.status_code == 200:
            results = response.json()
            results['execution_time'] = exec_time

            short_msg = format_short_message("поиск по фото", results, exec_time)
            html_filename = create_html_report("photo_search", results, "photo")

            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📊 ПОЛНЫЙ ОТЧЕТ", callback_data=f"report_{html_filename}")]
            ])

            await status_msg.edit_text(short_msg, parse_mode="HTML", reply_markup=keyboard)
        else:
            await status_msg.edit_text(f"❌ Ошибка: {response.status_code}")

    except Exception as e:
        await status_msg.edit_text(f"❌ Ошибка: {str(e)}")
    finally:
        await state.clear()


@dp.message()
async def handle_text(message: types.Message):
    """Автоматический поиск по любому тексту"""
    if message.text.startswith('/'):
        return

    search_query = message.text.strip()

    status_msg = await message.answer(f"🔍 <b>Авто-поиск:</b> {search_query}\n⏳ Обработка...", parse_mode="HTML")

    results = await search_cryven(search_query)
    exec_time = results.get('execution_time', 0)

    short_msg = format_short_message(search_query, results, exec_time)

    html_filename = create_html_report(search_query, results, "auto")

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 ПОЛНЫЙ ОТЧЕТ", callback_data=f"report_{html_filename}")]
    ])

    await status_msg.edit_text(short_msg, parse_mode="HTML", reply_markup=keyboard)


async def main():
    print("=" * 50)
    print("🔮 CRYVEN Search Bot")
    print("=" * 50)
    print(f"📡 API: {CRYVEN_API_BASE_URL}")
    print(f"🔑 Key: {CRYVEN_API_KEY}")
    print(f"📁 Папка отчетов: {REPORTS_DIR}")
    print("=" * 50)

    # Проверяем подключение
    me = await bot.get_me()
    print(f"✅ Бот запущен: @{me.username}")
    print("💡 Отправьте любой текст для поиска")
    print("=" * 50)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())