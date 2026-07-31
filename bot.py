import asyncio
import logging
import os
import sqlite3
import tempfile
import uuid
from datetime import datetime, timedelta
from io import BytesIO

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    KeyboardButton,
    ReplyKeyboardMarkup,
    BufferedInputFile,
    FSInputFile,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.client.default import DefaultBotProperties
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

from PIL import Image, ImageDraw, ImageFont

# =========================================================
# НАСТРОЙКИ
# =========================================================
BOT_TOKEN = "8759423610:AAG79DzhK6NzbCalLJQytMK1kxuHIAQaGMQ"

ADMIN_IDS = [163093934, 7033557236]

ADMIN_PHONE = "+998885900757"
ADMIN_LINK = "@akesstyle"
INSTAGRAM_LINK = "https://www.instagram.com/akes_style?igsh=MWJvbzZxOWJrcGE3Yw=="

CASHBACK_PERCENT = 0.01
DB_PATH = "cashback.db"

logging.basicConfig(level=logging.INFO)
dp = Dispatcher(storage=MemoryStorage())

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row


# =========================================================
# СОСТОЯНИЯ
# =========================================================
class SpendState(StatesGroup):
    waiting_phone = State()
    waiting_amount = State()


class AddState(StatesGroup):
    waiting_phone = State()
    waiting_amount = State()


class BroadcastState(StatesGroup):
    waiting_content = State()


# =========================================================
# ПОМОЩНИКИ
# =========================================================
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def get_text(lang: str, key: str) -> str:
    texts = {
        "ru": {
            "welcome_phone": "Добро пожаловать 👋\n\nДля регистрации отправьте ваш номер телефона:",
            "welcome_back": "Добро пожаловать 👋",
            "registration_done": "✅ Регистрация завершена.\nВаш номер сохранён.",
            "send_own_phone": "Пожалуйста, отправьте свой собственный номер.",
            "need_phone_first": "Сначала завершите регистрацию и отправьте номер телефона.",
            "help": f"📞 Телефон: {ADMIN_PHONE}\n💬 Telegram: {ADMIN_LINK}",
            "continue_send_phone": "Для продолжения отправьте номер телефона.",
            "use_buttons": "Используйте кнопки ниже 👇",
            "language_changed": "✅ Язык изменён на русский.",
            "broadcast_prompt": "Отправьте текст, фото или видео для рассылки.",
            "broadcast_done": "✅ Рассылка завершена\n\nОтправлено: <b>{sent}</b>\nОшибок: <b>{failed}</b>",
            "no_clients": "Нет клиентов для рассылки.",
            "client_not_found": "❌ Клиент с таким номером не найден.",
            "enter_client_phone": "Введите номер клиента:\nПример: +998901234567",
            "enter_amount_add": "Введите сумму покупки клиента:",
            "client_found_add": "Клиент найден ✅\n\nТелефон: <b>{phone}</b>\nТеперь введите сумму покупки:",
            "client_found": "Клиент найден ✅\n\nТелефон: <b>{phone}</b>\nНакопленный кэшбек: <b>{balance:.2f}</b>\n\nТеперь введите сумму списания:",
            "enter_sum": "Введите сумму текстом.",
            "invalid_sum": "❌ Неверная сумма.",
            "sum_positive": "❌ Сумма должна быть больше нуля.",
            "not_enough": "❌ Недостаточно средств.\nНакопленный кэшбек клиента: <b>{balance:.2f}</b>\nВведите сумму меньше или равную балансу.",
            "spent_done": "✅ Списано\n\nТелефон: <b>{phone}</b>\nБыло: <b>{old_balance:.2f}</b>\nСписано: <b>{amount:.2f}</b>\nОсталось: <b>{new_balance:.2f}</b>",
            "added_done": "✅ Начислено\n\nТелефон: <b>{phone}</b>\nПокупка: <b>{amount:.2f}</b>\nКэшбек 1%: <b>{cashback:.2f}</b>\nНовый баланс клиента: <b>{new_balance:.2f}</b>",
            "clients_empty": "Пока нет зарегистрированных клиентов.",
            "clients_title": "👤 Зарегистрированные клиенты\n\nСортировка: от большего к меньшему кэшбеку\n",
            "contacts_title": "📩 <b>Предложения и жалобы</b>\n\nВы можете связаться с нами:\n\n👤 <b>Администратор</b>\n👉 {admin}",
            "delete_broadcast_empty": "Нет рассылки для удаления.",
            "delete_broadcast_done": "✅ Последняя рассылка удалена\n\nУдалено: <b>{deleted}</b>\nОшибок: <b>{failed}</b>",
            "backup_caption": "📦 Ежедневный бэкап базы\nДата: <b>{date}</b>",
        },
        "uz": {
            "welcome_phone": "Xush kelibsiz 👋\n\nRo‘yxatdan o‘tish uchun telefon raqamingizni yuboring:",
            "welcome_back": "Xush kelibsiz 👋",
            "registration_done": "✅ Ro‘yxatdan o‘tish yakunlandi.\nTelefon raqamingiz saqlandi.",
            "send_own_phone": "Iltimos, o‘zingizning telefon raqamingizni yuboring.",
            "need_phone_first": "Avval ro‘yxatdan o‘ting va telefon raqamingizni yuboring.",
            "help": f"📞 Telefon: {ADMIN_PHONE}\n💬 Telegram: {ADMIN_LINK}",
            "continue_send_phone": "Davom etish uchun telefon raqamingizni yuboring.",
            "use_buttons": "Quyidagi tugmalardan foydalaning 👇",
            "language_changed": "✅ Til o‘zbek tiliga o‘zgartirildi.",
            "broadcast_prompt": "Tarqatish uchun matn, rasm yoki video yuboring.",
            "broadcast_done": "✅ Tarqatish yakunlandi\n\nYuborildi: <b>{sent}</b>\nXatolar: <b>{failed}</b>",
            "no_clients": "Tarqatish uchun mijozlar yo‘q.",
            "client_not_found": "❌ Bunday telefon raqamli mijoz topilmadi.",
            "enter_client_phone": "Mijoz raqamini kiriting:\nMisol: +998901234567",
            "enter_amount_add": "Mijoz xarid summasini kiriting:",
            "client_found_add": "Mijoz topildi ✅\n\nTelefon: <b>{phone}</b>\nEndi xarid summasini kiriting:",
            "client_found": "Mijoz topildi ✅\n\nTelefon: <b>{phone}</b>\nYig‘ilgan cashback: <b>{balance:.2f}</b>\n\nEndi yechiladigan summani kiriting:",
            "enter_sum": "Summani matn ko‘rinishida kiriting.",
            "invalid_sum": "❌ Noto‘g‘ri summa.",
            "sum_positive": "❌ Summa noldan katta bo‘lishi kerak.",
            "not_enough": "❌ Mablag‘ yetarli emas.\nMijoz cashbacki: <b>{balance:.2f}</b>\nBalansdan kamroq summa kiriting.",
            "spent_done": "✅ Yechildi\n\nTelefon: <b>{phone}</b>\nOldin: <b>{old_balance:.2f}</b>\nYechildi: <b>{amount:.2f}</b>\nQoldi: <b>{new_balance:.2f}</b>",
            "added_done": "✅ Hisoblandi\n\nTelefon: <b>{phone}</b>\nXarid: <b>{amount:.2f}</b>\nCashback 1%: <b>{cashback:.2f}</b>\nYangi balans: <b>{new_balance:.2f}</b>",
            "clients_empty": "Hali ro‘yxatdan o‘tgan mijozlar yo‘q.",
            "clients_title": "👤 Ro‘yxatdan o‘tgan mijozlar\n\nSaralash: cashback ko‘pdan kamga\n",
            "contacts_title": "📩 <b>Taklif va shikoyatlar</b>\n\nBiz bilan bog‘lanish:\n\n👤 <b>Administrator</b>\n👉 {admin}",
            "delete_broadcast_empty": "O‘chirish uchun tarqatma topilmadi.",
            "delete_broadcast_done": "✅ Oxirgi tarqatma o‘chirildi\n\nO‘chirildi: <b>{deleted}</b>\nXatolar: <b>{failed}</b>",
            "backup_caption": "📦 Bazaning kunlik nusxasi\nSana: <b>{date}</b>",
        }
    }
    return texts.get(lang, texts["ru"]).get(key, "")


def get_next_midnight_delay() -> float:
    now = datetime.now()
    next_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return (next_midnight - now).total_seconds()


def create_sqlite_backup_file() -> tuple[str, str]:
    date_str = datetime.now().strftime("%Y-%m-%d")
    backup_filename = f"cashback_{date_str}.db"

    temp_dir = tempfile.gettempdir()
    backup_path = os.path.join(temp_dir, backup_filename)

    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(backup_path)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    return backup_path, date_str


async def backup_db_daily(bot: Bot):
    while True:
        try:
            delay = get_next_midnight_delay()
            await asyncio.sleep(delay)

            backup_path, date_str = create_sqlite_backup_file()
            file_to_send = FSInputFile(backup_path)

            for admin_id in ADMIN_IDS:
                try:
                    await bot.send_document(
                        admin_id,
                        document=file_to_send,
                        caption=get_text("ru", "backup_caption").format(date=date_str),
                    )
                except Exception as e:
                    logging.warning("Не удалось отправить бэкап админу %s: %s", admin_id, e)

            try:
                os.remove(backup_path)
            except OSError:
                pass

        except Exception as e:
            logging.exception("Ошибка ежедневного бэкапа: %s", e)
            await asyncio.sleep(60)


# =========================================================
# БАЗА
# =========================================================
def init_db():
    cur = db.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        full_name TEXT DEFAULT '',
        username TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        balance REAL DEFAULT 0,
        language TEXT DEFAULT ''
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS broadcast_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        broadcast_id TEXT,
        user_id INTEGER,
        message_id INTEGER
    )
    """)

    cur.execute("PRAGMA table_info(users)")
    columns = [row["name"] for row in cur.fetchall()]

    if "full_name" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN full_name TEXT DEFAULT ''")

    if "username" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN username TEXT DEFAULT ''")

    if "phone" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")

    if "balance" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN balance REAL DEFAULT 0")

    if "language" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN language TEXT DEFAULT ''")

    db.commit()


def get_user(user_id: int):
    cur = db.cursor()
    cur.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    return cur.fetchone()


def get_user_by_phone(phone: str):
    cur = db.cursor()
    cur.execute("SELECT * FROM users WHERE phone=?", (phone,))
    return cur.fetchone()


def get_balance(user_id: int) -> float:
    cur = db.cursor()
    cur.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    return float(row["balance"]) if row else 0.0


def add_or_update_user_basic(user_id: int, full_name: str = "", username: str = ""):
    cur = db.cursor()
    cur.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()

    if row is None:
        cur.execute(
            "INSERT INTO users (user_id, full_name, username, phone, balance, language) VALUES (?, ?, ?, '', 0, '')",
            (user_id, full_name, username)
        )
        db.commit()
        return True
    else:
        cur.execute(
            "UPDATE users SET full_name=?, username=? WHERE user_id=?",
            (full_name, username, user_id)
        )
        db.commit()
        return False


def save_user_phone(user_id: int, phone: str):
    cur = db.cursor()
    cur.execute("UPDATE users SET phone=? WHERE user_id=?", (phone, user_id))
    db.commit()


def save_user_language(user_id: int, language: str):
    cur = db.cursor()
    cur.execute("UPDATE users SET language=? WHERE user_id=?", (language, user_id))
    db.commit()


def get_user_language(user_id: int) -> str:
    user = get_user(user_id)
    if user and user["language"]:
        return user["language"]
    return "ru"


def add_cashback(user_id: int, amount: float):
    cashback = round(amount * CASHBACK_PERCENT, 2)
    cur = db.cursor()
    cur.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()

    if row is None:
        return None

    cur.execute(
        "UPDATE users SET balance = balance + ? WHERE user_id=?",
        (cashback, user_id)
    )
    db.commit()
    return cashback


def spend_cashback(user_id: int, amount: float):
    cur = db.cursor()
    cur.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()

    if not row:
        return False

    if float(row["balance"]) < amount:
        return False

    cur.execute(
        "UPDATE users SET balance = balance - ? WHERE user_id=?",
        (amount, user_id)
    )
    db.commit()
    return True


def get_all_users_sorted():
    cur = db.cursor()
    cur.execute("""
        SELECT user_id, full_name, username, phone, balance, language
        FROM users
        ORDER BY balance DESC, user_id ASC
    """)
    return cur.fetchall()


def get_all_clients():
    cur = db.cursor()
    cur.execute("""
        SELECT user_id, full_name, username, phone, balance, language
        FROM users
        WHERE phone IS NOT NULL AND phone != ''
        ORDER BY user_id ASC
    """)
    return cur.fetchall()


def save_broadcast_message(broadcast_id: str, user_id: int, message_id: int):
    cur = db.cursor()
    cur.execute(
        "INSERT INTO broadcast_log (broadcast_id, user_id, message_id) VALUES (?, ?, ?)",
        (broadcast_id, user_id, message_id)
    )
    db.commit()


def get_last_broadcast_id():
    cur = db.cursor()
    cur.execute("SELECT broadcast_id FROM broadcast_log ORDER BY id DESC LIMIT 1")
    row = cur.fetchone()
    return row["broadcast_id"] if row else None


def get_broadcast_messages(broadcast_id: str):
    cur = db.cursor()
    cur.execute(
        "SELECT user_id, message_id FROM broadcast_log WHERE broadcast_id=? ORDER BY id ASC",
        (broadcast_id,)
    )
    return cur.fetchall()


def clear_broadcast_log(broadcast_id: str):
    cur = db.cursor()
    cur.execute("DELETE FROM broadcast_log WHERE broadcast_id=?", (broadcast_id,))
    db.commit()


# =========================================================
# КАРТА БАЛАНСА
# =========================================================
def get_font(size: int, bold: bool = False):
    candidates = []
    if bold:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]

    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)

    return ImageFont.load_default()


def create_balance_card_image(full_name: str, card_number: str, balance: float, lang: str) -> bytes:
    width, height = 1200, 700
    img = Image.new("RGB", (width, height), (9, 18, 42))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((40, 40, width - 40, height - 40), radius=45, fill=(17, 24, 39))
    draw.ellipse((750, -80, 1250, 420), fill=(31, 64, 175))
    draw.ellipse((-120, 360, 460, 980), fill=(3, 105, 161))
    draw.rounded_rectangle((40, 40, width - 40, height - 40), radius=45, outline=(120, 140, 255), width=2)

    font_title = get_font(44, bold=True)
    font_small = get_font(28, bold=False)
    font_label = get_font(24, bold=False)
    font_big = get_font(54, bold=True)
    font_name = get_font(34, bold=True)
    font_number = get_font(36, bold=True)

    subtitle = "Bonus Card" if lang == "ru" else "Bonus Karta"
    holder_label = "Владелец карты" if lang == "ru" else "Karta egasi"
    number_label = "Номер карты" if lang == "ru" else "Karta raqami"
    balance_label = "Ваш баланс" if lang == "ru" else "Sizning balansingiz"

    draw.text((90, 90), "AKES Style", font=font_title, fill=(255, 255, 255))
    draw.text((92, 148), subtitle, font=font_small, fill=(180, 200, 255))

    draw.rounded_rectangle((860, 92, 1060, 165), radius=22, fill=(255, 255, 255))
    draw.text((910, 112), "UZS", font=get_font(30, bold=True), fill=(17, 24, 39))

    draw.text((90, 290), holder_label.upper(), font=font_label, fill=(180, 200, 255))
    draw.text((90, 330), full_name[:28], font=font_name, fill=(255, 255, 255))

    draw.text((90, 430), number_label.upper(), font=font_label, fill=(180, 200, 255))
    draw.text((90, 472), card_number, font=font_number, fill=(255, 255, 255))

    draw.text((90, 560), balance_label.upper(), font=font_label, fill=(180, 200, 255))
    draw.text((90, 595), f"UZS {balance:,.2f}".replace(",", " "), font=font_big, fill=(255, 255, 255))

    draw.rounded_rectangle((900, 260, 1040, 360), radius=18, fill=(214, 179, 66))
    draw.line((935, 275, 935, 345), fill=(155, 123, 36), width=4)
    draw.line((970, 275, 970, 345), fill=(155, 123, 36), width=4)
    draw.line((1005, 275, 1005, 345), fill=(155, 123, 36), width=4)
    draw.line((915, 310, 1025, 310), fill=(155, 123, 36), width=4)

    bio = BytesIO()
    img.save(bio, format="PNG")
    return bio.getvalue()


# =========================================================
# КЛАВИАТУРЫ
# =========================================================
def language_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🇺🇿 O‘zbek tili")],
            [KeyboardButton(text="🇷🇺 Русский")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def phone_request_keyboard(lang: str):
    button_text = "📱 Telefon raqamni yuborish" if lang == "uz" else "📱 Отправить номер"
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=button_text, request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def user_menu(lang: str):
    kb = ReplyKeyboardBuilder()
    if lang == "uz":
        kb.button(text="💰 Balans")
        kb.button(text="📸 Yangiliklar")
        kb.button(text="⚙️ Sozlamalar")
        kb.button(text="📩 Taklif va shikoyatlar")
    else:
        kb.button(text="💰 Баланс")
        kb.button(text="📸 Новости")
        kb.button(text="⚙️ Настройки")
        kb.button(text="📩 Предложения и жалобы")

    kb.adjust(1)
    return kb.as_markup(resize_keyboard=True)


def admin_menu():
    kb = ReplyKeyboardBuilder()
    kb.button(text="➕ Начислить")
    kb.button(text="➖ Списать")
    kb.button(text="👤 Баланс клиента")
    kb.button(text="📢 Рассылка")
    kb.button(text="🗑 Удалить рассылку")
    kb.adjust(2)
    return kb.as_markup(resize_keyboard=True)


# =========================================================
# START
# =========================================================
@dp.message(CommandStart())
async def start(message: Message):
    add_or_update_user_basic(
        message.from_user.id,
        message.from_user.full_name,
        message.from_user.username or ""
    )

    user = get_user(message.from_user.id)

    if is_admin(message.from_user.id):
        await message.answer("👑 Админ панель", reply_markup=admin_menu())
        return

    if not user or not user["language"]:
        await message.answer(
            "Пожалуйста, выберите язык:\n\nIltimos, tilni tanlang:",
            reply_markup=language_keyboard()
        )
        return

    lang = user["language"]

    if not user["phone"]:
        await message.answer(get_text(lang, "welcome_phone"), reply_markup=phone_request_keyboard(lang))
        return

    await message.answer(get_text(lang, "welcome_back"), reply_markup=user_menu(lang))


# =========================================================
# ЯЗЫК
# =========================================================
@dp.message(F.text == "🇷🇺 Русский")
async def choose_russian(message: Message):
    if is_admin(message.from_user.id):
        return

    add_or_update_user_basic(message.from_user.id, message.from_user.full_name, message.from_user.username or "")
    save_user_language(message.from_user.id, "ru")

    user = get_user(message.from_user.id)
    if user and user["phone"]:
        await message.answer(get_text("ru", "language_changed"), reply_markup=user_menu("ru"))
    else:
        await message.answer(get_text("ru", "welcome_phone"), reply_markup=phone_request_keyboard("ru"))


@dp.message(F.text == "🇺🇿 O‘zbek tili")
async def choose_uzbek(message: Message):
    if is_admin(message.from_user.id):
        return

    add_or_update_user_basic(message.from_user.id, message.from_user.full_name, message.from_user.username or "")
    save_user_language(message.from_user.id, "uz")

    user = get_user(message.from_user.id)
    if user and user["phone"]:
        await message.answer(get_text("uz", "language_changed"), reply_markup=user_menu("uz"))
    else:
        await message.answer(get_text("uz", "welcome_phone"), reply_markup=phone_request_keyboard("uz"))


@dp.message(F.text == "⚙️ Настройки")
@dp.message(F.text == "⚙️ Sozlamalar")
async def settings_menu(message: Message):
    if is_admin(message.from_user.id):
        return

    await message.answer("Выберите язык:\n\nTilni tanlang:", reply_markup=language_keyboard())


# =========================================================
# СОХРАНЕНИЕ НОМЕРА
# =========================================================
@dp.message(F.contact)
async def save_contact(message: Message, bot: Bot):
    if not message.contact:
        return

    user_lang = get_user_language(message.from_user.id)

    if message.contact.user_id and message.contact.user_id != message.from_user.id:
        await message.answer(get_text(user_lang, "send_own_phone"))
        return

    add_or_update_user_basic(message.from_user.id, message.from_user.full_name, message.from_user.username or "")

    phone = message.contact.phone_number
    save_user_phone(message.from_user.id, phone)

    await message.answer(get_text(user_lang, "registration_done"), reply_markup=user_menu(user_lang))

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                "🆕 Новый клиент зарегистрировался\n\n"
                f"Имя: {message.from_user.full_name}\n"
                f"ID: <code>{message.from_user.id}</code>\n"
                f"Username: @{message.from_user.username if message.from_user.username else '-'}\n"
                f"Телефон: <b>{phone}</b>\n"
                f"Язык: <b>{user_lang}</b>"
            )
        except Exception as e:
            logging.warning("Не удалось отправить уведомление админу %s: %s", admin_id, e)


# =========================================================
# БАЛАНС
# =========================================================
@dp.message(F.text == "💰 Баланс")
@dp.message(F.text == "💰 Balans")
async def balance(message: Message):
    if is_admin(message.from_user.id):
        return

    user = get_user(message.from_user.id)
    lang = get_user_language(message.from_user.id)

    if not user or not user["phone"]:
        await message.answer(get_text(lang, "need_phone_first"), reply_markup=phone_request_keyboard(lang))
        return

    full_name = user["full_name"] or message.from_user.full_name or "Client"
    card_number = str(message.from_user.id)
    balance_value = get_balance(message.from_user.id)

    img_bytes = create_balance_card_image(full_name, card_number, balance_value, lang)
    photo = BufferedInputFile(img_bytes, filename="balance_card.png")

    await message.answer_photo(photo=photo)


# =========================================================
# НОВОСТИ / INSTAGRAM
# =========================================================
@dp.message(F.text == "📸 Новости")
@dp.message(F.text == "📸 Yangiliklar")
async def show_instagram(message: Message):
    if is_admin(message.from_user.id):
        return

    lang = get_user_language(message.from_user.id)

    if lang == "uz":
        text = "📸 <b>Yangiliklar</b>\n\nInstagram sahifamizga o‘tish uchun tugmani bosing:"
        button_text = "📸 Instagramni ochish"
    else:
        text = "📸 <b>Новости</b>\n\nНажмите кнопку ниже, чтобы перейти в Instagram:"
        button_text = "📸 Открыть Instagram"

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=button_text, url=INSTAGRAM_LINK)]
        ]
    )

    await message.answer(text, reply_markup=keyboard)


# =========================================================
# ПРЕДЛОЖЕНИЯ И ЖАЛОБЫ -> КОНТАКТ АДМИНА
# =========================================================
@dp.message(F.text == "📩 Предложения и жалобы")
@dp.message(F.text == "📩 Taklif va shikoyatlar")
async def show_contacts(message: Message):
    if is_admin(message.from_user.id):
        return

    lang = get_user_language(message.from_user.id)
    await message.answer(get_text(lang, "contacts_title").format(admin=ADMIN_LINK))


# =========================================================
# ПОМОЩЬ
# =========================================================
@dp.message(F.text == "ℹ️ Помощь")
@dp.message(F.text == "ℹ️ Yordam")
async def help_user(message: Message):
    if is_admin(message.from_user.id):
        return

    user = get_user(message.from_user.id)
    lang = get_user_language(message.from_user.id)

    if not user or not user["phone"]:
        await message.answer(get_text(lang, "need_phone_first"), reply_markup=phone_request_keyboard(lang))
        return

    await message.answer(get_text(lang, "help"))


# =========================================================
# АДМИН: НАЧИСЛИТЬ
# =========================================================
@dp.message(F.text == "➕ Начислить")
async def add_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.set_state(AddState.waiting_phone)
    await message.answer(get_text("ru", "enter_client_phone"))


@dp.message(AddState.waiting_phone)
async def get_phone_for_add(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    if not message.text:
        await message.answer(get_text("ru", "enter_client_phone"))
        return

    phone = message.text.strip()
    user = get_user_by_phone(phone)

    if not user:
        await message.answer(get_text("ru", "client_not_found"))
        return

    user_id = user["user_id"]
    await state.update_data(user_id=user_id, phone=phone)
    await state.set_state(AddState.waiting_amount)

    await message.answer(get_text("ru", "client_found_add").format(phone=phone))


@dp.message(AddState.waiting_amount)
async def get_amount_for_add(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    if not message.text:
        await message.answer(get_text("ru", "enter_amount_add"))
        return

    try:
        amount = float(message.text.replace(",", "."))
    except ValueError:
        await message.answer(get_text("ru", "invalid_sum"))
        return

    if amount <= 0:
        await message.answer(get_text("ru", "sum_positive"))
        return

    data = await state.get_data()
    user_id = data["user_id"]
    phone = data["phone"]

    cashback = add_cashback(user_id, amount)
    new_balance = get_balance(user_id)
    user_lang = get_user_language(user_id)

    await message.answer(
        get_text("ru", "added_done").format(
            phone=phone,
            amount=amount,
            cashback=cashback,
            new_balance=new_balance
        ),
        reply_markup=admin_menu()
    )

    client_text = (
        "<b>AKES Style</b>\n\n"
        + (
            f"Xarid summasi: <b>{amount:.2f}</b>\n"
            f"Hisoblangan cashback: <b>{cashback:.2f}</b>\n"
            f"Sizning balansingiz: <b>{new_balance:.2f}</b>"
            if user_lang == "uz" else
            f"Сумма покупки: <b>{amount:.2f}</b>\n"
            f"Начислено: <b>{cashback:.2f}</b>\n"
            f"Ваш баланс: <b>{new_balance:.2f}</b>"
        )
    )

    try:
        await bot.send_message(user_id, client_text)
    except Exception as e:
        logging.warning("Не удалось отправить сообщение клиенту: %s", e)

    await state.clear()


# =========================================================
# АДМИН: СПИСАТЬ
# =========================================================
@dp.message(F.text == "➖ Списать")
async def spend_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.set_state(SpendState.waiting_phone)
    await message.answer(get_text("ru", "enter_client_phone"))


@dp.message(SpendState.waiting_phone)
async def get_phone_for_spend(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    if not message.text:
        await message.answer(get_text("ru", "enter_client_phone"))
        return

    phone = message.text.strip()
    user = get_user_by_phone(phone)

    if not user:
        await message.answer(get_text("ru", "client_not_found"))
        return

    user_id = user["user_id"]
    balance_value = get_balance(user_id)

    await state.update_data(user_id=user_id, phone=phone, current_balance=balance_value)
    await state.set_state(SpendState.waiting_amount)

    await message.answer(get_text("ru", "client_found").format(phone=phone, balance=balance_value))


@dp.message(SpendState.waiting_amount)
async def get_amount_for_spend(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    if not message.text:
        await message.answer(get_text("ru", "enter_sum"))
        return

    try:
        amount = float(message.text.replace(",", "."))
    except ValueError:
        await message.answer(get_text("ru", "invalid_sum"))
        return

    if amount <= 0:
        await message.answer(get_text("ru", "sum_positive"))
        return

    data = await state.get_data()
    user_id = data["user_id"]
    phone = data["phone"]
    old_balance = float(data["current_balance"])

    if amount > old_balance:
        await message.answer(get_text("ru", "not_enough").format(balance=old_balance))
        return

    spend_cashback(user_id, amount)
    new_balance = get_balance(user_id)

    await message.answer(
        get_text("ru", "spent_done").format(
            phone=phone,
            old_balance=old_balance,
            amount=amount,
            new_balance=new_balance
        ),
        reply_markup=admin_menu()
    )

    user_lang = get_user_language(user_id)
    client_text = (
        "<b>AKES Style</b>\n\n"
        + (
            f"Sizning bonus hisobingizdan yechildi: <b>{amount:.2f}</b>\n"
            f"Qolgan cashback: <b>{new_balance:.2f}</b>"
            if user_lang == "uz" else
            f"С вашего бонусного счёта списано: <b>{amount:.2f}</b>\n"
            f"Остаток кэшбека: <b>{new_balance:.2f}</b>"
        )
    )

    try:
        await bot.send_message(user_id, client_text)
    except Exception as e:
        logging.warning("Не удалось отправить сообщение клиенту: %s", e)

    await state.clear()


# =========================================================
# АДМИН: СПИСОК КЛИЕНТОВ
# =========================================================
@dp.message(F.text == "👤 Баланс клиента")
async def check_info(message: Message):
    if not is_admin(message.from_user.id):
        return

    rows = get_all_users_sorted()

    if not rows:
        await message.answer(get_text("ru", "clients_empty"))
        return

    lines = [get_text("ru", "clients_title")]

    for idx, row in enumerate(rows, start=1):
        full_name = row["full_name"] if row["full_name"] else "Без имени"
        username = f"@{row['username']}" if row["username"] else "-"
        phone = row["phone"] if row["phone"] else "-"
        balance_value = float(row["balance"])
        language = row["language"] if row["language"] else "-"

        lines.append(
            f"{idx}. {full_name}\n"
            f"ID: <code>{row['user_id']}</code>\n"
            f"Username: {username}\n"
            f"Телефон: {phone}\n"
            f"Язык: {language}\n"
            f"Кэшбек: <b>{balance_value:.2f}</b>\n"
        )

    text = "\n".join(lines)

    if len(text) <= 4000:
        await message.answer(text)
    else:
        chunk = ""
        for line in lines:
            if len(chunk) + len(line) + 1 > 4000:
                await message.answer(chunk)
                chunk = line + "\n"
            else:
                chunk += line + "\n"
        if chunk:
            await message.answer(chunk)


# =========================================================
# АДМИН: РАССЫЛКА
# =========================================================
@dp.message(F.text == "📢 Рассылка")
async def broadcast_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.set_state(BroadcastState.waiting_content)
    await message.answer(get_text("ru", "broadcast_prompt"))


@dp.message(BroadcastState.waiting_content)
async def broadcast_send(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    has_text = bool(message.text and message.text.strip())
    has_photo = bool(message.photo)
    has_video = bool(message.video)

    if not (has_text or has_photo or has_video):
        await message.answer(get_text("ru", "broadcast_prompt"))
        return

    clients = get_all_clients()

    if not clients:
        await message.answer(get_text("ru", "no_clients"), reply_markup=admin_menu())
        await state.clear()
        return

    sent_count = 0
    failed_count = 0
    broadcast_id = str(uuid.uuid4())

    for client in clients:
        user_id = client["user_id"]

        if is_admin(user_id):
            continue

        try:
            if has_text and not has_photo and not has_video:
                sent_msg = await bot.send_message(user_id, f"<b>AKES Style</b>\n\n{message.text}")
            else:
                sent_msg = await bot.copy_message(
                    chat_id=user_id,
                    from_chat_id=message.chat.id,
                    message_id=message.message_id
                )

            save_broadcast_message(broadcast_id, user_id, sent_msg.message_id)
            sent_count += 1
        except Exception as e:
            failed_count += 1
            logging.warning("Не удалось отправить рассылку пользователю %s: %s", user_id, e)

    await message.answer(
        get_text("ru", "broadcast_done").format(sent=sent_count, failed=failed_count),
        reply_markup=admin_menu()
    )

    await state.clear()


@dp.message(F.text == "🗑 Удалить рассылку")
async def delete_last_broadcast(message: Message, bot: Bot):
    if not is_admin(message.from_user.id):
        return

    broadcast_id = get_last_broadcast_id()

    if not broadcast_id:
        await message.answer(get_text("ru", "delete_broadcast_empty"), reply_markup=admin_menu())
        return

    rows = get_broadcast_messages(broadcast_id)

    deleted = 0
    failed = 0

    for row in rows:
        try:
            await bot.delete_message(chat_id=row["user_id"], message_id=row["message_id"])
            deleted += 1
        except Exception as e:
            failed += 1
            logging.warning("Не удалось удалить сообщение у %s: %s", row["user_id"], e)

    clear_broadcast_log(broadcast_id)

    await message.answer(
        get_text("ru", "delete_broadcast_done").format(deleted=deleted, failed=failed),
        reply_markup=admin_menu()
    )


# =========================================================
# ОБЩАЯ ОБРАБОТКА
# =========================================================
@dp.message()
async def handle(message: Message):
    add_or_update_user_basic(
        message.from_user.id,
        message.from_user.full_name,
        message.from_user.username or ""
    )

    if is_admin(message.from_user.id):
        return

    user = get_user(message.from_user.id)
    lang = get_user_language(message.from_user.id)

    if not user or not user["language"]:
        await message.answer(
            "Пожалуйста, выберите язык:\n\nIltimos, tilni tanlang:",
            reply_markup=language_keyboard()
        )
        return

    if not user["phone"]:
        await message.answer(get_text(lang, "continue_send_phone"), reply_markup=phone_request_keyboard(lang))
        return

    await message.answer(get_text(lang, "use_buttons"), reply_markup=user_menu(lang))


# =========================================================
# ЗАПУСК
# =========================================================
async def main():
    if not BOT_TOKEN or BOT_TOKEN == "PASTE_YOUR_NEW_BOT_TOKEN_HERE":
        raise ValueError("Вставь свой новый BOT_TOKEN")

    if not ADMIN_IDS:
        raise ValueError("Укажи ADMIN_IDS")

    init_db()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    asyncio.create_task(backup_db_daily(bot))

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
