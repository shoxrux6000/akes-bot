import asyncio
import logging
import sqlite3

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message, KeyboardButton, ReplyKeyboardMarkup
from aiogram.client.default import DefaultBotProperties
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

# =========================================================
# ВСТАВЬ СВОЙ ТОКЕН
# =========================================================
BOT_TOKEN = "8759423610:AAG79DzhK6NzbCalLJQytMK1kxuHIAQaGMQ"

# =========================================================
# ВСТАВЬ ID ВСЕХ АДМИНОВ
# =========================================================
ADMIN_IDS = [163093934, 7033557236]

# =========================================================
# КОНТАКТЫ ДЛЯ КНОПКИ "ПОМОЩЬ"
# =========================================================
ADMIN_PHONE = "+998885900757"
ADMIN_LINK = "@progamer_samarkand"

# =========================================================
# ПРОЦЕНТ КЭШБЕКА
# =========================================================
CASHBACK_PERCENT = 0.01

logging.basicConfig(level=logging.INFO)
dp = Dispatcher(storage=MemoryStorage())

db = sqlite3.connect("cashback.db")
db.row_factory = sqlite3.Row


# =========================================================
# СОСТОЯНИЯ
# =========================================================
class SpendState(StatesGroup):
    waiting_phone = State()
    waiting_amount = State()


class BroadcastState(StatesGroup):
    waiting_text = State()


# =========================================================
# ПОМОЩНИКИ
# =========================================================
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def get_text(lang: str, key: str) -> str:
    texts = {
        "ru": {
            "choose_language": "Пожалуйста, выберите язык:",
            "welcome_phone": "Добро пожаловать 👋\n\nДля регистрации отправьте ваш номер телефона:",
            "welcome_back": "Добро пожаловать 👋",
            "registration_done": "✅ Регистрация завершена.\nВаш номер сохранён.",
            "send_own_phone": "Пожалуйста, отправьте свой собственный номер.",
            "need_phone_first": "Сначала завершите регистрацию и отправьте номер телефона.",
            "balance": "💰 Ваш баланс: <b>{balance:.2f}</b>",
            "help": f"📞 Телефон: {ADMIN_PHONE}\n💬 Telegram: {ADMIN_LINK}",
            "continue_send_phone": "Для продолжения отправьте номер телефона.",
            "use_buttons": "Используйте кнопки ниже 👇",
            "language_changed": "✅ Язык изменён на русский.",
            "language_button": "🌐 Язык",
        },
        "uz": {
            "choose_language": "Iltimos, tilni tanlang:",
            "welcome_phone": "Xush kelibsiz 👋\n\nRo‘yxatdan o‘tish uchun telefon raqamingizni yuboring:",
            "welcome_back": "Xush kelibsiz 👋",
            "registration_done": "✅ Ro‘yxatdan o‘tish yakunlandi.\nTelefon raqamingiz saqlandi.",
            "send_own_phone": "Iltimos, o‘zingizning telefon raqamingizni yuboring.",
            "need_phone_first": "Avval ro‘yxatdan o‘ting va telefon raqamingizni yuboring.",
            "balance": "💰 Sizning balansingiz: <b>{balance:.2f}</b>",
            "help": f"📞 Telefon: {ADMIN_PHONE}\n💬 Telegram: {ADMIN_LINK}",
            "continue_send_phone": "Davom etish uchun telefon raqamingizni yuboring.",
            "use_buttons": "Quyidagi tugmalardan foydalaning 👇",
            "language_changed": "✅ Til o‘zbek tiliga o‘zgartirildi.",
            "language_button": "🌐 Til",
        }
    }
    return texts.get(lang, texts["ru"]).get(key, "")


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
        keyboard=[
            [KeyboardButton(text=button_text, request_contact=True)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def user_menu(lang: str):
    kb = ReplyKeyboardBuilder()
    if lang == "uz":
        kb.button(text="💰 Balans")
        kb.button(text="ℹ️ Yordam")
        kb.button(text="🌐 Til")
    else:
        kb.button(text="💰 Баланс")
        kb.button(text="ℹ️ Помощь")
        kb.button(text="🌐 Язык")
    kb.adjust(2, 1)
    return kb.as_markup(resize_keyboard=True)


def admin_menu():
    kb = ReplyKeyboardBuilder()
    kb.button(text="➕ Начислить")
    kb.button(text="➖ Списать")
    kb.button(text="👤 Баланс клиента")
    kb.button(text="📢 Рассылка")
    kb.adjust(2)
    return kb.as_markup(resize_keyboard=True)


# =========================================================
# /start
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
        await message.answer(
            get_text(lang, "welcome_phone"),
            reply_markup=phone_request_keyboard(lang)
        )
        return

    await message.answer(
        get_text(lang, "welcome_back"),
        reply_markup=user_menu(lang)
    )


# =========================================================
# ВЫБОР ЯЗЫКА
# =========================================================
@dp.message(F.text == "🇷🇺 Русский")
async def choose_russian(message: Message):
    if is_admin(message.from_user.id):
        return

    add_or_update_user_basic(
        message.from_user.id,
        message.from_user.full_name,
        message.from_user.username or ""
    )
    save_user_language(message.from_user.id, "ru")

    user = get_user(message.from_user.id)
    if user and user["phone"]:
        await message.answer(
            get_text("ru", "language_changed"),
            reply_markup=user_menu("ru")
        )
    else:
        await message.answer(
            get_text("ru", "welcome_phone"),
            reply_markup=phone_request_keyboard("ru")
        )


@dp.message(F.text == "🇺🇿 O‘zbek tili")
async def choose_uzbek(message: Message):
    if is_admin(message.from_user.id):
        return

    add_or_update_user_basic(
        message.from_user.id,
        message.from_user.full_name,
        message.from_user.username or ""
    )
    save_user_language(message.from_user.id, "uz")

    user = get_user(message.from_user.id)
    if user and user["phone"]:
        await message.answer(
            get_text("uz", "language_changed"),
            reply_markup=user_menu("uz")
        )
    else:
        await message.answer(
            get_text("uz", "welcome_phone"),
            reply_markup=phone_request_keyboard("uz")
        )


# =========================================================
# СМЕНА ЯЗЫКА ИЗ МЕНЮ
# =========================================================
@dp.message(F.text == "🌐 Язык")
@dp.message(F.text == "🌐 Til")
async def language_settings(message: Message):
    if is_admin(message.from_user.id):
        return

    await message.answer(
        "Пожалуйста, выберите язык:\n\nIltimos, tilni tanlang:",
        reply_markup=language_keyboard()
    )


# =========================================================
# СОХРАНЕНИЕ КОНТАКТА
# =========================================================
@dp.message(F.contact)
async def save_contact(message: Message, bot: Bot):
    if not message.contact:
        return

    user_lang = get_user_language(message.from_user.id)

    if message.contact.user_id and message.contact.user_id != message.from_user.id:
        await message.answer(get_text(user_lang, "send_own_phone"))
        return

    add_or_update_user_basic(
        message.from_user.id,
        message.from_user.full_name,
        message.from_user.username or ""
    )

    phone = message.contact.phone_number
    save_user_phone(message.from_user.id, phone)

    await message.answer(
        get_text(user_lang, "registration_done"),
        reply_markup=user_menu(user_lang)
    )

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
# КЛИЕНТ
# =========================================================
@dp.message(F.text == "💰 Баланс")
@dp.message(F.text == "💰 Balans")
async def balance(message: Message):
    if is_admin(message.from_user.id):
        return

    user = get_user(message.from_user.id)
    lang = get_user_language(message.from_user.id)

    if not user or not user["phone"]:
        await message.answer(
            get_text(lang, "need_phone_first"),
            reply_markup=phone_request_keyboard(lang)
        )
        return

    bal = get_balance(message.from_user.id)
    await message.answer(get_text(lang, "balance").format(balance=bal))


@dp.message(F.text == "ℹ️ Помощь")
@dp.message(F.text == "ℹ️ Yordam")
async def help_user(message: Message):
    if is_admin(message.from_user.id):
        return

    user = get_user(message.from_user.id)
    lang = get_user_language(message.from_user.id)

    if not user or not user["phone"]:
        await message.answer(
            get_text(lang, "need_phone_first"),
            reply_markup=phone_request_keyboard(lang)
        )
        return

    await message.answer(get_text(lang, "help"))


# =========================================================
# АДМИН КНОПКИ
# =========================================================
@dp.message(F.text == "➕ Начислить")
async def add_info(message: Message):
    if not is_admin(message.from_user.id):
        return

    await message.answer(
        "Напиши:\n"
        "<code>НОМЕР_ТЕЛЕФОНА СУММА</code>\n\n"
        "Пример:\n"
        "<code>+998901234567 100000</code>"
    )


@dp.message(F.text == "➖ Списать")
async def spend_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.set_state(SpendState.waiting_phone)
    await message.answer("Введите номер клиента:\nПример: +998901234567")


@dp.message(F.text == "👤 Баланс клиента")
async def check_info(message: Message):
    if not is_admin(message.from_user.id):
        return

    rows = get_all_users_sorted()

    if not rows:
        await message.answer("Пока нет зарегистрированных клиентов.")
        return

    lines = [
        "👤 Зарегистрированные клиенты\n",
        "Сортировка: от большего к меньшему кэшбеку\n"
    ]

    for idx, row in enumerate(rows, start=1):
        full_name = row["full_name"] if row["full_name"] else "Без имени"
        username = f"@{row['username']}" if row["username"] else "-"
        phone = row["phone"] if row["phone"] else "-"
        balance = float(row["balance"])
        language = row["language"] if row["language"] else "-"

        lines.append(
            f"{idx}. {full_name}\n"
            f"ID: <code>{row['user_id']}</code>\n"
            f"Username: {username}\n"
            f"Телефон: {phone}\n"
            f"Язык: {language}\n"
            f"Кэшбек: <b>{balance:.2f}</b>\n"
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


@dp.message(F.text == "📢 Рассылка")
async def broadcast_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.set_state(BroadcastState.waiting_text)
    await message.answer(
        "Введите сообщение для рассылки всем клиентам.\n\n"
        "Это сообщение получат все зарегистрированные клиенты."
    )


# =========================================================
# FSM СПИСАНИЕ
# =========================================================
@dp.message(SpendState.waiting_phone)
async def get_phone_for_spend(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    if not message.text:
        await message.answer("Введите номер клиента текстом.")
        return

    phone = message.text.strip()
    user = get_user_by_phone(phone)

    if not user:
        await message.answer("❌ Клиент не найден. Попробуйте снова.")
        return

    user_id = user["user_id"]
    balance = get_balance(user_id)

    await state.update_data(user_id=user_id, phone=phone, current_balance=balance)
    await state.set_state(SpendState.waiting_amount)

    await message.answer(
        f"Клиент найден ✅\n\n"
        f"Телефон: <b>{phone}</b>\n"
        f"Накопленный кэшбек: <b>{balance:.2f}</b>\n\n"
        f"Теперь введите сумму списания:"
    )


@dp.message(SpendState.waiting_amount)
async def get_amount_for_spend(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    if not message.text:
        await message.answer("Введите сумму текстом.")
        return

    try:
        amount = float(message.text.replace(",", "."))
    except ValueError:
        await message.answer("❌ Неверная сумма.")
        return

    if amount <= 0:
        await message.answer("❌ Сумма должна быть больше нуля.")
        return

    data = await state.get_data()
    user_id = data["user_id"]
    phone = data["phone"]
    balance = float(data["current_balance"])

    if amount > balance:
        await message.answer(
            f"❌ Недостаточно средств.\n"
            f"Накопленный кэшбек клиента: <b>{balance:.2f}</b>\n"
            f"Введите сумму меньше или равную балансу."
        )
        return

    spend_cashback(user_id, amount)
    new_balance = get_balance(user_id)

    await message.answer(
        f"✅ Списано\n\n"
        f"Телефон: <b>{phone}</b>\n"
        f"Было: <b>{balance:.2f}</b>\n"
        f"Списано: <b>{amount:.2f}</b>\n"
        f"Осталось: <b>{new_balance:.2f}</b>",
        reply_markup=admin_menu()
    )

    user_lang = get_user_language(user_id)
    client_text = (
        f"<b>AKES Style</b>\n\n"
        + (
            f"Sizning bonus hisobingizdan yechildi: <b>{amount:.2f}</b>\n"
            f"Qolgan keshbek: <b>{new_balance:.2f}</b>"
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
# FSM РАССЫЛКА
# =========================================================
@dp.message(BroadcastState.waiting_text)
async def broadcast_send(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    if not message.text:
        await message.answer("Отправьте текстовое сообщение для рассылки.")
        return

    clients = get_all_clients()

    if not clients:
        await message.answer("Нет клиентов для рассылки.", reply_markup=admin_menu())
        await state.clear()
        return

    sent_count = 0
    failed_count = 0

    broadcast_text = f"<b>AKES Style</b>\n\n{message.text}"

    for client in clients:
        user_id = client["user_id"]

        if is_admin(user_id):
            continue

        try:
            await bot.send_message(user_id, broadcast_text)
            sent_count += 1
        except Exception as e:
            failed_count += 1
            logging.warning("Не удалось отправить рассылку пользователю %s: %s", user_id, e)

    await message.answer(
        f"✅ Рассылка завершена\n\n"
        f"Отправлено: <b>{sent_count}</b>\n"
        f"Ошибок: <b>{failed_count}</b>",
        reply_markup=admin_menu()
    )

    await state.clear()


# =========================================================
# ОБЩАЯ ОБРАБОТКА
# =========================================================
@dp.message()
async def handle(message: Message, bot: Bot):
    add_or_update_user_basic(
        message.from_user.id,
        message.from_user.full_name,
        message.from_user.username or ""
    )

    if not message.text:
        return

    if is_admin(message.from_user.id):
        parts = message.text.split()

        if len(parts) == 2:
            phone = parts[0]

            try:
                amount = float(parts[1].replace(",", "."))
            except ValueError:
                await message.answer("Неверная сумма.")
                return

            if amount <= 0:
                await message.answer("Сумма должна быть больше нуля.")
                return

            user = get_user_by_phone(phone)
            if not user:
                await message.answer("❌ Клиент с таким номером не найден.")
                return

            user_id = user["user_id"]
            cashback = add_cashback(user_id, amount)

            if cashback is None:
                await message.answer("❌ Клиент не найден.")
                return

            new_balance = get_balance(user_id)
            user_lang = get_user_language(user_id)

            await message.answer(
                f"✅ Начислено\n"
                f"Телефон: <b>{phone}</b>\n"
                f"Покупка: <b>{amount:.2f}</b>\n"
                f"Кэшбек 1%: <b>{cashback:.2f}</b>\n"
                f"Новый баланс клиента: <b>{new_balance:.2f}</b>"
            )

            client_text = (
                f"<b>AKES Style</b>\n\n"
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
            return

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
        await message.answer(
            get_text(lang, "continue_send_phone"),
            reply_markup=phone_request_keyboard(lang)
        )
        return

    await message.answer(
        get_text(lang, "use_buttons"),
        reply_markup=user_menu(lang)
    )


# =========================================================
# ЗАПУСК
# =========================================================
async def main():
    if BOT_TOKEN == "PASTE_YOUR_BOT_TOKEN_HERE" or not BOT_TOKEN.strip():
        raise ValueError("Вставь свой BOT_TOKEN")

    if not ADMIN_IDS or ADMIN_IDS == [123456789, 987654321]:
        raise ValueError("Вставь свои ADMIN_IDS")

    init_db()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
