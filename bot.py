import asyncio
import logging
import random
import sqlite3
import os
from datetime import datetime

import pandas as pd
from aiogram import Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
    Message,
    FSInputFile
)
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Enable logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- SOZLAMALAR ---
BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_ID'))

# Database Setup
DB_FILE = os.path.join(os.path.dirname(__file__), 'hackathon.db')


def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
                   CREATE TABLE IF NOT EXISTS teams
                   (
                       id
                       INTEGER
                       PRIMARY
                       KEY
                       AUTOINCREMENT,
                       team_name
                       TEXT,
                       team_code
                       TEXT
                       UNIQUE,
                       category
                       TEXT,
                       topic
                       TEXT,
                       created_at
                       TIMESTAMP
                       DEFAULT
                       CURRENT_TIMESTAMP
                   )
                   ''')
    cursor.execute('''
                   CREATE TABLE IF NOT EXISTS users
                   (
                       id
                       INTEGER
                       PRIMARY
                       KEY
                       AUTOINCREMENT,
                       telegram_id
                       INTEGER
                       UNIQUE,
                       username
                       TEXT,
                       ism
                       TEXT,
                       familiya
                       TEXT,
                       category
                       TEXT,
                       type
                       TEXT,
                       team_id
                       INTEGER,
                       topic
                       TEXT,
                       created_at
                       TIMESTAMP
                       DEFAULT
                       CURRENT_TIMESTAMP,
                       FOREIGN
                       KEY
                   (
                       team_id
                   ) REFERENCES teams
                   (
                       id
                   )
                       )
                   ''')
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN username TEXT")
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()


init_db()

CATEGORIES = [
    "🌾 Qishloq xo‘jaligi (Agrotexnologiyalar)",
    "🛒 Agrobiznes va savdo",
    "✈️ Turizm va gastronomiya",
    "🎓 EdTech (Ta’lim)",
    "🚇 Transport va infrastruktura",
    "🩺 Tibbiyot va salomatlik",
    "🌍 Ekologiya (Eko-monitoring)"
]


class Registration(StatesGroup):
    selecting_category = State()
    selecting_type = State()
    ind_name = State()
    ind_surname = State()
    ind_topic = State()
    team_choice = State()
    create_team_name = State()
    join_team_code = State()
    member_name = State()
    member_surname = State()
    creator_topic = State()


bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher(storage=MemoryStorage())


# --- KEYBOARDS ---

def get_team_menu():
    kb = [[KeyboardButton(text="👥 Mening jamoadoshlarim")]]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)


# --- FUNKSIYALAR ---

def get_telegram_username(user: types.User):
    if user.username:
        return f"@{user.username}"
    return "Mavjud emas"


# --- HANDLERS ---

@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    user_id = message.from_user.id
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT type, team_id FROM users WHERE telegram_id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()

    if user:
        if user[0] == 'team' and user[1]:
            await message.answer("✅ Siz allaqachon ro‘yxatdan o‘tgansiz!", reply_markup=get_team_menu())
        else:
            await message.answer("✅ Siz allaqachon ro‘yxatdan o‘tgansiz!")
        return

    buttons = [[InlineKeyboardButton(text=cat, callback_data=f"cat_{i}")] for i, cat in enumerate(CATEGORIES)]
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer(
        "✨ <b>Assalomu alaykum! Hackathon botiga xush kelibsiz.</b>\n\n🚀 Iltimos, yo‘nalishingizni tanlang:",
        reply_markup=keyboard)
    await state.set_state(Registration.selecting_category)


@dp.callback_query(F.data.startswith("cat_"), Registration.selecting_category)
async def process_category(callback: CallbackQuery, state: FSMContext):
    cat_index = int(callback.data.split("_")[1])
    category = CATEGORIES[cat_index]
    await state.update_data(category=category)

    buttons = [
        [InlineKeyboardButton(text="👤 Yakka qatnashish", callback_data="type_ind")],
        [InlineKeyboardButton(text="👥 Jamoaviy qatnashish", callback_data="type_team")]
    ]
    await callback.message.edit_text(f"📍 <b>Yo‘nalish:</b> {category}\n\n❓ Qanday qatnashasiz?",
                                     reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await state.set_state(Registration.selecting_type)


@dp.callback_query(F.data.startswith("type_"), Registration.selecting_type)
async def process_type(callback: CallbackQuery, state: FSMContext):
    p_type = callback.data.split("_")[1]
    if p_type == 'ind':
        await callback.message.edit_text("<b>👤 Ismingizni kiriting:</b>")
        await state.set_state(Registration.ind_name)
    else:
        buttons = [
            [InlineKeyboardButton(text="🆕 Yangi jamoa yaratish", callback_data="team_create")],
            [InlineKeyboardButton(text="🔑 Jamoaga qo‘shilish", callback_data="team_join")]
        ]
        await callback.message.edit_text("<b>👥 Jamoa bo‘limi:</b>",
                                         reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
        await state.set_state(Registration.team_choice)


@dp.message(Registration.ind_name)
async def process_ind_name(message: Message, state: FSMContext):
    await state.update_data(ism=message.text)
    await message.answer("<b>✍️ Familiyangizni kiriting:</b>")
    await state.set_state(Registration.ind_surname)


@dp.message(Registration.ind_surname)
async def process_ind_surname(message: Message, state: FSMContext):
    await state.update_data(familiya=message.text)
    await message.answer("<b>💡 Loyiha mavzusi yoki g'oyangizni qisqacha yozing:</b>")
    await state.set_state(Registration.ind_topic)


@dp.message(Registration.ind_topic)
async def process_ind_topic(message: Message, state: FSMContext):
    data = await state.get_data()
    username = get_telegram_username(message.from_user)
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO users (telegram_id, username, ism, familiya, category, type, topic) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (message.from_user.id, username, data['ism'], data['familiya'], data['category'], 'individual', message.text))
    conn.commit()
    conn.close()
    await message.answer("<b>✅ Tabriklaymiz! Ro‘yxatdan muvaffaqiyatli o‘tdingiz.</b>")
    await state.clear()


@dp.callback_query(F.data.startswith("team_"), Registration.team_choice)
async def process_team_choice(callback: CallbackQuery, state: FSMContext):
    choice = callback.data.split("_")[1]
    if choice == 'create':
        await callback.message.edit_text("<b>🏷 Jamoa nomini kiriting:</b>")
        await state.set_state(Registration.create_team_name)
    else:
        await callback.message.edit_text("<b>🔑 Jamoa kodini kiriting:</b>")
        await state.set_state(Registration.join_team_code)


@dp.message(Registration.create_team_name)
async def process_create_team(message: Message, state: FSMContext):
    await state.update_data(team_name=message.text, is_creator=True)
    await message.answer("<b>👤 Ismingizni kiriting:</b>")
    await state.set_state(Registration.member_name)


@dp.message(Registration.join_team_code)
async def process_join_team(message: Message, state: FSMContext):
    code = message.text.upper().strip()
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT id, category, topic FROM teams WHERE team_code = ?', (code,))
    team = cursor.fetchone()
    conn.close()
    if team:
        await state.update_data(team_id=team[0], category=team[1], team_topic=team[2], is_creator=False)
        await message.answer("<b>✅ Jamoa topildi! Ismingizni kiriting:</b>")
        await state.set_state(Registration.member_name)
    else:
        await message.answer("<b>❌ Xato kod! Qayta kiriting:</b>")


@dp.message(Registration.member_name)
async def process_mem_name(message: Message, state: FSMContext):
    await state.update_data(ism=message.text)
    await message.answer("<b>✍️ Familiyangizni kiriting:</b>")
    await state.set_state(Registration.member_surname)


@dp.message(Registration.member_surname)
async def process_mem_surname(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.update_data(familiya=message.text)

    if data.get('is_creator'):
        await message.answer("<b>💡 Jamoa loyihasi mavzusini kiriting:</b>")
        await state.set_state(Registration.creator_topic)
    else:
        username = get_telegram_username(message.from_user)
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO users (telegram_id, username, ism, familiya, category, type, team_id, topic) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (message.from_user.id, username, data['ism'], message.text, data['category'], 'team', data['team_id'],
             data['team_topic']))
        conn.commit()
        conn.close()
        await message.answer("<b>✅ Jamoaga muvaffaqiyatli qo'shildingiz!</b>", reply_markup=get_team_menu())
        await state.clear()


@dp.message(Registration.creator_topic)
async def process_creator_topic(message: Message, state: FSMContext):
    data = await state.get_data()
    team_code = f"TEAM-{random.randint(1000, 9999)}"
    username = get_telegram_username(message.from_user)

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT INTO teams (team_name, team_code, category, topic) VALUES (?, ?, ?, ?)',
                       (data['team_name'], team_code, data['category'], message.text))
        team_id = cursor.lastrowid
        cursor.execute(
            'INSERT INTO users (telegram_id, username, ism, familiya, category, type, team_id, topic) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (message.from_user.id, username, data['ism'], data['familiya'], data['category'], 'team', team_id,
             message.text))
        conn.commit()
        await message.answer(
            f"<b>🚀 Jamoa yaratildi!</b>\n\n📦 Jamoa kodi: <code>{team_code}</code>\n<i>(Kod ustiga bossangiz nusxa olinadi)</i>\n\n👥 Ushbu kodni sheriklaringizga yuboring.",
            reply_markup=get_team_menu())
    except Exception as e:
        await message.answer(f"❌ Xatolik yuz berdi: {e}")
    finally:
        conn.close()
    await state.clear()


@dp.message(F.text == "👥 Mening jamoadoshlarim")
async def show_teammates(message: Message):
    user_id = message.from_user.id
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT team_id FROM users WHERE telegram_id = ?', (user_id,))
    res = cursor.fetchone()
    if not res or not res[0]:
        await message.answer("❌ Siz jamoada emassiz!")
        conn.close()
        return

    team_id = res[0]
    cursor.execute('SELECT team_name, topic, team_code FROM teams WHERE id = ?', (team_id,))
    team_info = cursor.fetchone()
    cursor.execute('SELECT ism, familiya, username FROM users WHERE team_id = ?', (team_id,))
    members = cursor.fetchall()
    conn.close()

    msg = f"<b>🏷 Jamoa:</b> {team_info[0]}\n<b>🔑 Kod:</b> <code>{team_info[2]}</code>\n<b>💡 Mavzu:</b> {team_info[1]}\n\n<b>👥 Jamoa a'zolari:</b>\n"
    for i, m in enumerate(members, 1):
        msg += f"{i}. {m[0]} {m[1]} ({m[2]})\n"
    await message.answer(msg)


@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if message.from_user.id != ADMIN_ID: return
    btn = [[InlineKeyboardButton(text="📊 Statistikani yuklab olish", callback_data="export_data")]]
    await message.answer("<b>👨‍💻 Admin panelga xush kelibsiz.</b>",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=btn))


@dp.callback_query(F.data == "export_data")
async def export_data(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    await callback.answer("Fayl tayyorlanmoqda...")

    conn = sqlite3.connect(DB_FILE)
    df_part = pd.read_sql_query('''
                                SELECT u.id as 'ID', u.ism as 'Ism', u.familiya as 'Familiya', u.username as 'Telegram manzili', u.category as 'Yo‘nalish', CASE WHEN u.type = 'individual' THEN 'Yakka' ELSE 'Jamoaviy' END as 'Qatnashish turi', t.team_name as 'Jamoa nomi', u.topic as 'Loyiha mavzusi'
                                FROM users u
                                         LEFT JOIN teams t ON u.team_id = t.id
                                ''', conn)

    df_teams = pd.read_sql_query('''
                                 SELECT t.team_name as 'Jamoa nomi', t.team_code as 'Jamoa kodi', t.category as 'Yo‘nalish', t.topic as 'Loyiha mavzusi', (SELECT GROUP_CONCAT(
                                                                                                                                                                          u.ism ||
                                                                                                                                                                          ' ' ||
                                                                                                                                                                          u.familiya ||
                                                                                                                                                                          ' (' ||
                                                                                                                                                                          u.username ||
                                                                                                                                                                          ')',
                                                                                                                                                                          ', ')
                                                                                                                                                           FROM users u
                                                                                                                                                           WHERE u.team_id = t.id) as 'A’zolar'
                                 FROM teams t
                                 ''', conn)
    conn.close()

    file_path = 'hackathon_stats.xlsx'
    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        df_part.to_excel(writer, sheet_name='Barcha qatnashuvchilar', index=False)
        df_teams.to_excel(writer, sheet_name='Jamoalar', index=False)

    await callback.message.answer_document(FSInputFile(file_path),
                                           caption="📊 <b>Hackathon statistikasi ro'yxatdan o'tganlar</b>")


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())