# ================== IMPORTS ==================
import asyncio
import aiosqlite
from datetime import datetime, date
from html import escape
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

# ================== CONFIG ==================
TOKEN = "8277489723:AAEVFV83YmD40OU3_lBzKfpVAMHlaneAW08"
ADMIN_ID = 1865227485  # твой Telegram ID
DB = "vexrxge.db"

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ================== FSM ==================
class AdminFSM(StatesGroup):
    add_title = State()
    add_date = State()
    add_link = State()
    delete_release = State()
    edit_bio = State()
    broadcast = State()
    listen_add_name = State()
    listen_add_url = State()
    listen_delete = State()
    ai_add_type = State()
    ai_add_text = State()

# ================== DB INIT ==================
async def init_db():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            joined TEXT
        );

        CREATE TABLE IF NOT EXISTS releases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            date TEXT,
            link TEXT,
            posted INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS listen_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            url TEXT
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );

        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT,
            meta TEXT,
            created TEXT
        );

        CREATE TABLE IF NOT EXISTS secrets (
            code TEXT PRIMARY KEY,
            text TEXT
        );

        CREATE TABLE IF NOT EXISTS ai_texts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            text TEXT,
            created TEXT
        );
        """)

        await db.execute("""
        INSERT OR IGNORE INTO settings VALUES
        ('bio_ru','🖤 VexRxge\\n\\nDark trap / phonk артист.'),
        ('bio_en','🖤 VexRxge\\n\\nDark trap / phonk artist.')
        """)

        await db.execute("""
        INSERT OR IGNORE INTO secrets VALUES
        ('void','Ты нашёл скрытый сигнал.'),
        ('blackstatic','Холодный импульс принят.')
        """)

        await db.commit()

# ================== HELPERS ==================
def is_admin(uid): return uid == ADMIN_ID
def is_ru(user): return user.language_code and user.language_code.startswith("ru")

async def log_event(uid, action, meta=""):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO events VALUES(NULL,?,?,?,?)",
            (uid, action, meta, datetime.now().isoformat())
        )
        await db.commit()

async def get_setting(key):
    async with aiosqlite.connect(DB) as db:
        r = await (await db.execute(
            "SELECT value FROM settings WHERE key=?", (key,)
        )).fetchone()
        return r[0]

async def set_setting(key, value):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "UPDATE settings SET value=? WHERE key=?", (value, key)
        )
        await db.commit()

# ================== KEYBOARDS ==================
def main_kb(admin=False):
    kb = [
        [InlineKeyboardButton(text="🧬 Биография", callback_data="bio")],
        [InlineKeyboardButton(text="🔥 Релизы", callback_data="releases")],
        [InlineKeyboardButton(text="🎧 Слушать", callback_data="listen")]
    ]
    if admin:
        kb.append([InlineKeyboardButton(text="🛠 Админка", callback_data="admin")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def back_kb(admin=False):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back")]
    ])

def listen_kb(rows):
    kb = [[InlineKeyboardButton(text=n, url=u)] for n,u in rows]
    kb.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

admin_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="➕ Релиз", callback_data="add_release")],
    [InlineKeyboardButton(text="🗑 Релиз", callback_data="delete_release")],
    [InlineKeyboardButton(text="🎧 Кнопки", callback_data="manage_listen")],
    [InlineKeyboardButton(text="✏️ BIO", callback_data="edit_bio")],
    [InlineKeyboardButton(text="📢 Рассылка", callback_data="broadcast")],
    [InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
    [InlineKeyboardButton(text="📈 График", callback_data="chart")],
    [InlineKeyboardButton(text="🤖 AI тексты", callback_data="ai")],
    [InlineKeyboardButton(text="⬅️ Назад", callback_data="back")]
])

# ================== START ==================
@dp.message(CommandStart())
async def start(msg: types.Message):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users VALUES(?,?)",
            (msg.from_user.id, datetime.now().isoformat())
        )
        await db.commit()

    await msg.answer(
        "⚡ VexRxge bot",
        reply_markup=main_kb(is_admin(msg.from_user.id))
    )

# ================== CALLBACKS ==================
@dp.callback_query()
async def callbacks(call: types.CallbackQuery, state: FSMContext):
    uid = call.from_user.id
    admin = is_admin(uid)

    if call.data == "back":
        await call.message.edit_text(
            "⚡ VexRxge bot",
            reply_markup=main_kb(admin)
        )

    elif call.data == "bio":
        key = "bio_ru" if is_ru(call.from_user) else "bio_en"
        await call.message.edit_text(
            await get_setting(key),
            reply_markup=main_kb(admin)
        )
        await log_event(uid,"bio")

    elif call.data == "releases":
        async with aiosqlite.connect(DB) as db:
            rows = await (await db.execute(
                "SELECT title,date,link FROM releases ORDER BY date DESC"
            )).fetchall()

        text = "🔥 Релизы:\n\n" if rows else "Релизов нет."
        for t,d,l in rows:
            text += f"• <a href=\"{l}\">{escape(t)}</a> — {d}\n"

        await call.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=main_kb(admin)
        )
        await log_event(uid,"releases")

    elif call.data == "listen":
        async with aiosqlite.connect(DB) as db:
            rows = await (await db.execute(
                "SELECT name,url FROM listen_links"
            )).fetchall()

        if not rows:
            await call.message.edit_text("Платформ нет.", reply_markup=main_kb(admin))
        else:
            await call.message.edit_text(
                "🎧 Слушать:",
                reply_markup=listen_kb(rows)
            )
        await log_event(uid,"listen")

    elif call.data == "admin" and admin:
        await call.message.edit_text("🛠 Админка", reply_markup=admin_kb)

    elif call.data == "stats" and admin:
        async with aiosqlite.connect(DB) as db:
            u = await (await db.execute("SELECT COUNT(*) FROM users")).fetchone()
            r = await (await db.execute("SELECT COUNT(*) FROM releases")).fetchone()
            e = await (await db.execute("SELECT COUNT(*) FROM events")).fetchone()
        await call.message.answer(
            f"📊 Статистика\n\n👥 {u[0]}\n🎵 {r[0]}\n⚡ {e[0]}"
        )

    elif call.data == "chart" and admin:
        await make_chart(call.message)

# ================== PASCHALKI ==================
@dp.message()
async def secrets(msg: types.Message):
    text = msg.text.lower().strip()
    async with aiosqlite.connect(DB) as db:
        row = await (await db.execute(
            "SELECT text FROM secrets WHERE code=?",(text,)
        )).fetchone()
    if row:
        await msg.answer(row[0])

# ================== CHART ==================
async def make_chart(msg):
    async with aiosqlite.connect(DB) as db:
        rows = await (await db.execute(
            "SELECT created FROM events"
        )).fetchall()

    if not rows:
        await msg.answer("Нет данных")
        return

    days={}
    for (d,) in rows:
        k=d[:10]
        days[k]=days.get(k,0)+1

    plt.figure()
    plt.plot(days.keys(),days.values())
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig("stats.png")
    plt.close()

    await msg.answer_photo(FSInputFile("stats.png"))

# ================== AUTOPOST ==================
async def autopost():
    while True:
        try:
            today=date.today().strftime("%d.%m.%Y")
            async with aiosqlite.connect(DB) as db:
                rows=await (await db.execute(
                    "SELECT id,title,link FROM releases WHERE date=? AND posted=0",
                    (today,)
                )).fetchall()

                users=await (await db.execute(
                    "SELECT id FROM users"
                )).fetchall()

                for rid,t,l in rows:
                    for (uid,) in users:
                        try:
                            await bot.send_message(
                                uid,
                                f"🔥 Новый релиз!\n\n<a href=\"{l}\">{escape(t)}</a>",
                                parse_mode="HTML"
                            )
                        except: pass
                    await db.execute(
                        "UPDATE releases SET posted=1 WHERE id=?",(rid,)
                    )
                    await db.commit()
        except Exception as e:
            print("AUTPOST ERROR:",e)
        await asyncio.sleep(60)

# ================== MAIN ==================
async def main():
    await init_db()
    asyncio.create_task(autopost())
    await dp.start_polling(bot)

if __name__=="__main__":
    asyncio.run(main())
