
import os
import asyncio
import sqlite3
import threading
import aiohttp
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

API_URL = os.environ.get("API_URL", "https://ff-likes-api-flbe.onrender.com")
ENCODED_KEY = os.environ.get("ENCODED_KEY", "Solayman")

ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip()]

# ============ AUTO LIKE DASHBOARD DB ============
AUTO_LIKE_DB_FILE = os.environ.get(
    "AUTO_LIKE_DB_FILE",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "group_management.db"),
)
GROUP_DB_LOCK = threading.Lock()


def get_auto_like_stats():
    """Get overall statistics for all auto like tasks."""
    empty = {
        'total': 0, 'scheduled': 0, 'running': 0, 'completed': 0,
        'paused': 0, 'failed': 0, 'stopped': 0,
        'total_target': 0, 'total_delivered': 0,
    }
    try:
        with GROUP_DB_LOCK:
            conn = sqlite3.connect(AUTO_LIKE_DB_FILE)
            cur = conn.cursor()

            cur.execute("SELECT COUNT(*) FROM auto_like_tasks")
            total = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM auto_like_tasks WHERE status = 'scheduled'")
            scheduled = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM auto_like_tasks WHERE status = 'running'")
            running = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM auto_like_tasks WHERE status = 'completed'")
            completed = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM auto_like_tasks WHERE status = 'paused'")
            paused = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM auto_like_tasks WHERE status = 'failed'")
            failed = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM auto_like_tasks WHERE status = 'stopped'")
            stopped = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(SUM(target_likes), 0) FROM auto_like_tasks")
            total_target = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(SUM(delivered_likes), 0) FROM auto_like_tasks")
            total_delivered = cur.fetchone()[0]

            conn.close()

        return {
            'total': total, 'scheduled': scheduled, 'running': running,
            'completed': completed, 'paused': paused, 'failed': failed,
            'stopped': stopped, 'total_target': total_target,
            'total_delivered': total_delivered,
        }
    except Exception as e:
        print(f"⚠️ get_auto_like_stats failed: {e}", flush=True)
        return empty


def get_auto_like_tasks():
    """Get all auto like tasks, newest first."""
    try:
        with GROUP_DB_LOCK:
            conn = sqlite3.connect(AUTO_LIKE_DB_FILE)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT * FROM auto_like_tasks ORDER BY created_at DESC")
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
        return rows
    except Exception as e:
        print(f"⚠️ get_auto_like_tasks failed: {e}", flush=True)
        return []


async def like_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await update.message.reply_text('❌ Usage: /like <UID>\n💡 Example: /like 7666770237')
        return

    uid = context.args[0].strip()
    if not uid.isdigit():
        await update.message.reply_text('❌ UID must contain only numbers!')
        return

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{API_URL}/like",
                params={"uid": uid, "server_name": "BD", "key": ENCODED_KEY, "limit": "100"},
                timeout=30
            ) as resp:
                if response.status == 200:
                    data = await response.json()
                    likes_given = data.get('SuccessfulSends', 0)
                    before = data.get('LikesbeforeCommand', 0)
                    after = data.get('LikesafterCommand', 0)
                    nickname = data.get('PlayerNickname', 'N/A')
                    level = data.get('Level', 'N/A')

                    await update.message.reply_text(
                        f"💎 𝗨𝗟𝗧𝗥𝗔 𝗣𝗥𝗢 𝗟𝗜𝗞𝗘𝗦 💎\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
                        f"🆔 UID: {uid}\\n"
                        f"🌐 Region: BD\\n\\n"
                        f"✅ LIKE SENT ✅\\n\\n"
                        f"👤 Player: {nickname}\\n"
                        f"⭐ Level: {level}\\n\\n"
                        f"❤️ Previous Likes: {before}\\n"
                        f"💖 Current Likes: {after}\\n"
                        f"➕ Likes Added: +{likes_given}\\n\\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\\n"
                        f"POWERED BY FF LIKES PRO"
                    )
                else:
                    await update.message.reply_text(f"❌ API error: HTTP {response.status}")
    except asyncio.TimeoutError:
        await update.message.reply_text("⏰ API timeout. Please try again.")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def autolikestatus_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show global auto like status dashboard (admin only)."""
    if not ADMIN_IDS or update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ Admin only!")
        return

    stats = get_auto_like_stats()
    tasks = get_auto_like_tasks()

    msg = (
        "📊 *AUTO LIKE STATUS DASHBOARD*\n\n"
        f"📦 Total Tasks: {stats['total']}\n"
        f"🟢 Active: {stats['running'] + stats['scheduled']}\n"
        f"✅ Completed: {stats['completed']}\n"
        f"⏸️ Paused: {stats['paused']}\n"
        f"❌ Failed: {stats['failed']}\n"
        f"🛑 Stopped: {stats['stopped']}\n"
        f"────────────────────\n"
        f"🎯 Total Target: {stats['total_target']:,}\n"
        f"❤️ Total Delivered: {stats['total_delivered']:,}\n"
        f"📉 Total Remaining: {stats['total_target'] - stats['total_delivered']:,}\n"
    )

    if tasks:
        msg += "\n📋 *ALL TASKS:*\n"
        for t in tasks:
            uid = t['uid']
            target = t['target_likes']
            delivered = t.get('delivered_likes', 0) or 0
            status = t.get('status', 'unknown')
            if status == 'completed':
                icon = "✅"
            elif status == 'running':
                icon = "🔵"
            elif status == 'paused':
                icon = "⏸️"
            elif status == 'failed':
                icon = "❌"
            elif status == 'stopped':
                icon = "🛑"
            else:
                icon = "🟢"
            msg += f"{icon} UID `{uid}` - {delivered:,}/{target:,} ({status})\n"

    await update.message.reply_text(msg, parse_mode="Markdown")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "💎 𝗨𝗟𝗧𝗥𝗔 𝗣𝗥𝗢 𝗟𝗜𝗞𝗘𝗦 💎\n\n"
        "Use /like <UID> to send likes.\n\n"
        "Example: /like 7666770237"
    )

def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        print("ERROR: BOT_TOKEN not set")
        return

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("like", like_command))
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("autolikestatus", autolikestatus_cmd))

    print("🤖 Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
