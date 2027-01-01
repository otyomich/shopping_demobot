import os
import telebot
from telebot import types

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_CHAT_ID_RAW = os.getenv("ADMIN_CHAT_ID", "").strip()

if not BOT_TOKEN or not ADMIN_CHAT_ID_RAW:
    raise RuntimeError("Set BOT_TOKEN and ADMIN_CHAT_ID before running.")

ADMIN_CHAT_ID = int(ADMIN_CHAT_ID_RAW)
bot = telebot.TeleBot(BOT_TOKEN)

# Sample catalog: item_id -> (title, price_rub)
CATALOG: dict[str, tuple[str, int]] = {
    "esp": ("Espresso", 180),
    "lat": ("Latte", 260),
    "cro": ("Butter Croissant", 210),
    "che": ("Cheesecake Slice", 320),
}

# In-memory carts: {user_id: {item_id: qty}}
carts: dict[int, dict[str, int]] = {}


def cart_summary(user_id: int) -> tuple[str, int]:
    cart = carts.get(user_id, {})
    if not cart:
        return "Cart is empty.", 0

    lines = []
    total = 0
    for item_id, qty in cart.items():
        title, price = CATALOG[item_id]
        subtotal = price * qty
        total += subtotal
        lines.append(f"• {title} x{qty} — {subtotal} ₽")
    return "\n".join(lines), total


def build_menu_markup(user_id: int) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup(row_width=2)
    cart = carts.get(user_id, {})

    buttons = []
    for item_id, (title, price) in CATALOG.items():
        qty = cart.get(item_id, 0)
        label = f"{title} ({price}₽)" + (f" [{qty}]" if qty else "")
        buttons.append(types.InlineKeyboardButton(label, callback_data=f"add:{item_id}"))

    # Add buttons in pairs
    for i in range(0, len(buttons), 2):
        markup.row(*buttons[i : i + 2])

    _, total = cart_summary(user_id)
    markup.row(
        types.InlineKeyboardButton(f"🛒 Cart ({total}₽)", callback_data="cart:view"),
        types.InlineKeyboardButton("🧹 Clear", callback_data="cart:clear"),
    )
    markup.row(types.InlineKeyboardButton("✅ Checkout", callback_data="cart:checkout"))
    return markup


@bot.message_handler(commands=["start", "menu"])
def cmd_menu(message) -> None:
    user_id = message.from_user.id
    carts.setdefault(user_id, {})
    bot.send_message(
        message.chat.id,
        "☕ Demo Cafe Menu\nTap items to add them to your cart:",
        reply_markup=build_menu_markup(user_id),
    )


@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call) -> None:
    user_id = call.from_user.id
    data = call.data or ""
    carts.setdefault(user_id, {})

    if data.startswith("add:"):
        item_id = data.split(":", 1)[1]
        if item_id in CATALOG:
            carts[user_id][item_id] = carts[user_id].get(item_id, 0) + 1
            title, _ = CATALOG[item_id]
            bot.answer_callback_query(call.id, f"Added {title}")
        bot.edit_message_reply_markup(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=build_menu_markup(user_id),
        )
        return

    if data == "cart:view":
        summary, total = cart_summary(user_id)
        bot.answer_callback_query(call.id)
        bot.send_message(
            call.message.chat.id,
            f"🛒 Your Cart\n\n{summary}\n\nTotal: {total} ₽",
        )
        return

    if data == "cart:clear":
        carts[user_id].clear()
        bot.answer_callback_query(call.id, "Cart cleared")
        bot.edit_message_reply_markup(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=build_menu_markup(user_id),
        )
        return

    if data == "cart:checkout":
        summary, total = cart_summary(user_id)
        if total == 0:
            bot.answer_callback_query(call.id, "Your cart is empty!", show_alert=True)
            return

        username = f"@{call.from_user.username}" if call.from_user.username else "none"
        admin_msg = (
            "🧾 New Shop Order\n\n"
            f"{summary}\n\n"
            f"Total: {total} ₽\n"
            f"Customer: {username} ({user_id})"
        )
        bot.send_message(ADMIN_CHAT_ID, admin_msg)
        carts[user_id].clear()

        bot.answer_callback_query(call.id, "Order sent!")
        bot.send_message(
            call.message.chat.id,
            "✅ Order sent to the shop! Send /menu to order again.",
        )
        bot.edit_message_reply_markup(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=build_menu_markup(user_id),
        )


print("Menu bot is running...")
bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
