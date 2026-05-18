"""
Inferno Bot - Hidaya Gateway Version
Main bot file that integrates all handlers and database management
"""

import telebot
import sqlite3
import os
import time
from hidaya_gate import register_hidaya_handler
from config import BOT_TOKEN, ADMIN_ID, OWNER_USERNAME, DB_PATH

# Initialize bot
bot = telebot.TeleBot(BOT_TOKEN)


def init_database():
    """Initialize SQLite database with required tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            plan TEXT DEFAULT 'basic',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Approved groups table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS approved_groups (
            chat_id INTEGER PRIMARY KEY,
            group_name TEXT,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Command logs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS command_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            command TEXT,
            card_bin TEXT,
            status TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()


def get_cursor():
    """Get database cursor connection"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    return cursor, conn


def is_group_approved(chat_id):
    """Check if a group is approved"""
    cursor, conn = get_cursor()
    cursor.execute("SELECT chat_id FROM approved_groups WHERE chat_id=?", (chat_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None


# Register handlers
register_hidaya_handler(bot, get_cursor, is_group_approved)


# Basic commands
@bot.message_handler(commands=["start"])
def start_command(message):
    """Handle /start command"""
    user_id = message.from_user.id
    username = message.from_user.username or "Unknown"
    
    # Register user if not exists
    cursor, conn = get_cursor()
    cursor.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
        conn.commit()
    conn.close()
    
    # Escape owner username for Markdown
    escaped_owner = OWNER_USERNAME.replace("_", "\\_")
    
    welcome_msg = f"""
```
╔════════════════════════════════════════╗
║     🔥 INFERNO BOT - HIDAYA GATEWAY 🔥 ║
║                                        ║
║  Welcome to the Card Checker Bot!      ║
╚════════════════════════════════════════╝
```

*Available Commands:*
• `/hidaya <cc|mm|yy|cvv>` - Check card via Hidaya Gateway
• `/register` - Register yourself
• `/plan` - View your current plan
• `/help` - Show help message

*Format:* `cc|mm|yy|cvv`
Example: `/hidaya 4532123456789012|12|25|123`

*Owner:* {escaped_owner}
"""
    try:
        bot.reply_to(message, welcome_msg, parse_mode="Markdown")
    except Exception as e:
        print(f"Error sending Markdown message: {e}")
        # Fallback to plain text if Markdown fails
        bot.reply_to(message, welcome_msg.replace("`", "").replace("*", ""))


@bot.message_handler(commands=["register"])
def register_command(message):
    """Handle /register command"""
    user_id = message.from_user.id
    username = message.from_user.username or "Unknown"
    
    cursor, conn = get_cursor()
    cursor.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    
    if cursor.fetchone():
        conn.close()
        bot.reply_to(message, "```\n ✅ You are already registered!\n```", parse_mode="Markdown")
    else:
        cursor.execute("INSERT INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
        conn.commit()
        conn.close()
        bot.reply_to(message, "```\n ✅ Registration successful!\n``` You can now use the bot commands.", parse_mode="Markdown")


@bot.message_handler(commands=["plan"])
def plan_command(message):
    """Handle /plan command"""
    user_id = message.from_user.id
    
    cursor, conn = get_cursor()
    cursor.execute("SELECT plan FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        plan = user[0]
        plan_info = {
            "basic": "Basic - Limited access, 60s cooldown",
            "premium": "Premium - Full access, 0s cooldown",
            "v1": "V1 Plan - Full access, 0s cooldown",
            "v2": "V2 Plan - Full access, 0s cooldown",
            "v3": "V3 Plan - Full access, 0s cooldown",
            "custom": "Custom Plan - Full access, 0s cooldown",
            "lifetime": "Lifetime - Full access, 0s cooldown"
        }
        bot.reply_to(message, f"```\n📋 Your Plan: {plan_info.get(plan, 'Unknown')}\n```", parse_mode="Markdown")
    else:
        bot.reply_to(message, "```\n ❌ You are not registered!\n``` Use `/register` first.", parse_mode="Markdown")


@bot.message_handler(commands=["help"])
def help_command(message):
    """Handle /help command"""
    # Escape owner username for Markdown
    escaped_owner = OWNER_USERNAME.replace("_", "\\_")
    
    help_msg = f"""
```
╔════════════════════════════════════════╗
║            📖 HELP GUIDE               ║
╚════════════════════════════════════════╝
```

*Command Usage:*

1. *Card Check Command:*
   `/hidaya <cc|mm|yy|cvv>`
   
   Example: `/hidaya 4532123456789012|12|25|123`
   
2. *Response Meanings:*
   • ✅ Approved - Card passed the check
   • ❌ Declined - Card was declined
   • ⚠️ CCN - Card details verification failed
   • ❓ Unknown - Unable to determine status

3. *Admin Commands (Owner Only):*
   • `/add_group <chat_id>` - Approve a group
   • `/add_premium <user_id>` - Give premium access
   • `/stats` - View bot statistics
   • `/broadcast <message>` - Send message to all users

*Support:* {escaped_owner}
"""
    try:
        bot.reply_to(message, help_msg, parse_mode="Markdown")
    except Exception as e:
        print(f"Error sending Markdown message: {e}")
        bot.reply_to(message, help_msg.replace("`", "").replace("*", ""))


# --- ADMIN COMMANDS ---

@bot.message_handler(commands=["add_group"])
def add_group_command(message):
    """Admin command to approve a group"""
    if message.from_user.id != ADMIN_ID:
        return bot.reply_to(message, "❌ Access Denied: Owner Only.")
    
    try:
        args = message.text.split()
        if len(args) < 2:
            return bot.reply_to(message, "Usage: `/add_group <chat_id>`")
        
        chat_id = int(args[1])
        cursor, conn = get_cursor()
        cursor.execute("INSERT OR REPLACE INTO approved_groups (chat_id, group_name) VALUES (?, ?)", (chat_id, "Approved Group"))
        conn.commit()
        conn.close()
        bot.reply_to(message, f"✅ Group `{chat_id}` has been approved!", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {str(e)}")


@bot.message_handler(commands=["add_premium"])
def add_premium_command(message):
    """Admin command to give premium access"""
    if message.from_user.id != ADMIN_ID:
        return bot.reply_to(message, "❌ Access Denied: Owner Only.")
    
    try:
        args = message.text.split()
        if len(args) < 2:
            return bot.reply_to(message, "Usage: `/add_premium <user_id>`")
        
        user_id = int(args[1])
        cursor, conn = get_cursor()
        cursor.execute("UPDATE users SET plan='premium' WHERE user_id=?", (user_id,))
        conn.commit()
        conn.close()
        bot.reply_to(message, f"✅ User `{user_id}` is now a Premium member!", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {str(e)}")


@bot.message_handler(commands=["stats"])
def stats_command(message):
    """Admin command to view statistics"""
    if message.from_user.id != ADMIN_ID:
        return bot.reply_to(message, "❌ Access Denied: Owner Only.")
    
    cursor, conn = get_cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM approved_groups")
    total_groups = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM command_logs")
    total_checks = cursor.fetchone()[0]
    
    conn.close()
    
    stats_msg = f"""
```
📊 BOT STATISTICS
══════════════════════
👥 Total Users: {total_users}
🏢 Total Groups: {total_groups}
💳 Total Checks: {total_checks}
══════════════════════
```
"""
    bot.reply_to(message, stats_msg, parse_mode="Markdown")


@bot.message_handler(commands=["broadcast"])
def broadcast_command(message):
    """Admin command to broadcast message to all users"""
    if message.from_user.id != ADMIN_ID:
        return bot.reply_to(message, "❌ Access Denied: Owner Only.")
    
    msg_text = message.text.replace("/broadcast", "").strip()
    if not msg_text:
        return bot.reply_to(message, "Usage: `/broadcast <message>`")
    
    cursor, conn = get_cursor()
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    conn.close()
    
    success_count = 0
    for user in users:
        try:
            bot.send_message(user[0], f"📢 **BROADCAST MESSAGE**\n\n{msg_text}", parse_mode="Markdown")
            success_count += 1
        except:
            continue
            
    bot.reply_to(message, f"✅ Broadcast sent to {success_count} users.")


@bot.message_handler(func=lambda message: True)
def default_handler(message):
    """Handle any other message"""
    bot.reply_to(message, "```\n ❓ Unknown command!\n``` Use `/help` for available commands.", parse_mode="Markdown")


def main():
    """Main bot function"""
    print("Initializing database...")
    init_database()
    
    print("Starting Inferno Bot - Hidaya Gateway Version...")
    print(f"Admin ID: {ADMIN_ID}")
    print(f"Owner: {OWNER_USERNAME}")
    print("Bot is running. Press Ctrl+C to stop.")
    
    while True:
        try:
            print("Bot polling started...")
            bot.infinity_polling(timeout=60, long_polling_timeout=60)
        except Exception as e:
            print(f"Polling error: {e}")
            time.sleep(5)  # Wait before retrying


if __name__ == "__main__":
    main()
