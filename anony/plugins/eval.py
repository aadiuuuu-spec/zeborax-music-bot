# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic

from html import escape

from pyrogram import filters, types

from anony import app, lang
from anony.helpers._exec import safe_eval_expression
from anony.helpers.sandbox import SandboxError, execute_python


_OWNER_ONLY = filters.user(app.owner)


@app.on_message(filters.command("eval") & _OWNER_ONLY)
@app.on_edited_message(filters.command("eval") & _OWNER_ONLY)
@lang.language()
async def eval_handler(_, message: types.Message):
    """Evaluate a bounded arithmetic expression; never execute Python statements."""
    if not message.from_user or message.from_user.id != app.owner:
        return await message.reply_text("⛔ This command is available to the bot owner only.")
    if len(message.command) < 2:
        return await message.reply_text(
            "Usage: /eval EXPRESSION\\nExample: /eval (12 + 8) * 3"
        )

    expression = message.text.split(None, 1)[1]
    try:
        result = safe_eval_expression(expression)
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError, OverflowError) as exc:
        return await message.reply_text(
            f"❌ <b>Invalid expression:</b> <code>{escape(str(exc))}</code>"
        )

    await message.reply_text(
        f"🧮 <b>Result</b>\\n<code>{escape(str(result))}</code>"
    )


@app.on_message(filters.command("exec") & _OWNER_ONLY)
@app.on_edited_message(filters.command("exec") & _OWNER_ONLY)
@lang.language()
async def exec_handler(_, message: types.Message):
    """Run owner-supplied Python only in the separately hosted sandbox service."""
    if not message.from_user or message.from_user.id != app.owner:
        return await message.reply_text("⛔ This command is available to the bot owner only.")

    raw_text = message.text or message.caption or ""
    source = raw_text.split(None, 1)[1] if len(message.command) > 1 else ""
    if not source and message.reply_to_message:
        source = message.reply_to_message.text or message.reply_to_message.caption or ""

    try:
        result = await execute_python(source)
    except (SandboxError, ValueError) as exc:
        return await message.reply_text(f"⚠️ <b>/exec:</b> {escape(str(exc))}")

    await message.reply_text(f"🐍 <b>Python sandbox</b>\\n<pre>{escape(result[:3500])}</pre>")
