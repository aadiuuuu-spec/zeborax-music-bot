# Copyright (c) 2026
# Vote-based skip for ˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼ ♪.

from pyrogram import filters, types
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from anony import anon, app, db, queue
from anony.helpers import buttons


_votes: dict[int, set[int]] = {}


def _markup(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🗳 Vote to skip", callback_data=f"vskip:{chat_id}")]]
    )


@app.on_message(filters.command("voteskip") & filters.group & ~app.bl_users)
async def vote_skip_command(_, message: types.Message):
    chat_id = message.chat.id
    if not await db.get_call(chat_id) or not queue.get_current(chat_id):
        return await buttons.rich_reply(message, "Nothing is playing right now.")
    await buttons.rich_reply(message, 
        "Vote to skip the current track. One vote per user.",
        reply_markup=_markup(chat_id),
    )


@app.on_callback_query(filters.regex(r"^vskip:-?\d+$") & ~app.bl_users)
async def vote_skip_callback(_, query: types.CallbackQuery):
    chat_id = int(query.data.split(":", 1)[1])
    if query.message.chat.id != chat_id:
        return await query.answer("This vote belongs to another chat.", show_alert=True)
    if not await db.get_call(chat_id) or not queue.get_current(chat_id):
        _votes.pop(chat_id, None)
        return await query.answer("Playback has already ended.", show_alert=True)

    user_id = query.from_user.id
    votes = _votes.setdefault(chat_id, set())
    if user_id in votes:
        return await query.answer("Your vote is already counted.", show_alert=True)
    votes.add(user_id)

    try:
        client = await db.get_assistant(chat_id)
        participants = await client.get_participants(chat_id)
        eligible = max(1, sum(1 for item in participants if not getattr(item, "is_bot", False)))
    except Exception:
        eligible = 3

    required = max(2, (eligible // 2) + 1)
    count = len(votes)
    if count >= required:
        _votes.pop(chat_id, None)
        await query.answer("Vote passed. Skipping track.")
        await anon.play_next(chat_id)
        try:
            await query.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        return

    await query.answer(f"Vote counted: {count}/{required}")
