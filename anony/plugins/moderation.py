"""Group moderation utilities with explicit admin checks."""

from pyrogram import enums, filters, types

from anony import app
from anony.helpers import admin_check, buttons, utils, user_mention


@app.on_message(filters.command(["purge", "del"]) & filters.group & ~app.bl_users)
@admin_check
async def purge_messages(_, message: types.Message):
    if not message.reply_to_message:
        return await buttons.rich_reply(message, "Reply to the first message you want to delete with <code>/purge</code>.")
    start_id = message.reply_to_message.id
    message_ids = list(range(start_id, message.id + 1))[-100:]
    try:
        deleted = await app.delete_messages(message.chat.id, message_ids)
        await message.reply_text(f"Deleted {deleted} messages.", quote=False)
    except Exception as exc:
        await buttons.rich_reply(
            message,
            f"Could not purge messages. Check my delete permission. <code>{type(exc).__name__}</code>",
        )


@app.on_message(filters.command(["ban", "unban"]) & filters.group & ~app.bl_users)
@admin_check
async def ban_member(_, message: types.Message):
    user = await utils.extract_user(message)
    if not user:
        return await buttons.rich_reply(
            message,
            f"Usage: <code>/{message.command[0]} @username</code> or reply to a member.",
        )
    if user.id == app.owner or user.id == app.id:
        return await buttons.rich_reply(message, "That account cannot be moderated by this command.")
    try:
        if message.command[0] == "ban":
            await app.ban_chat_member(message.chat.id, user.id)
            await buttons.rich_reply(message, f"Banned {user_mention(user)}.")
        else:
            await app.unban_chat_member(message.chat.id, user.id, only_if_banned=True)
            await buttons.rich_reply(message, f"Unbanned {user_mention(user)}.")
    except Exception as exc:
        await buttons.rich_reply(
            message,
            f"Action failed. Check my ban/restrict permissions. <code>{type(exc).__name__}</code>",
        )


@app.on_message(filters.command(["promote", "demote"]) & filters.group & ~app.bl_users)
@admin_check
async def promote_member(_, message: types.Message):
    user = await utils.extract_user(message)
    if not user:
        return await buttons.rich_reply(
            message,
            f"Reply to a member or use <code>/{message.command[0]} @username</code>.",
        )
    if user.id in {app.owner, app.id}:
        return await buttons.rich_reply(message, "That account cannot be changed by this command.")
    try:
        if message.command[0] == "promote":
            privileges = types.ChatPrivileges(
                can_manage_chat=True,
                can_delete_messages=True,
                can_manage_video_chats=True,
                can_restrict_members=True,
                can_invite_users=True,
                can_pin_messages=True,
                can_manage_topics=True,
            )
            await app.promote_chat_member(message.chat.id, user.id, privileges=privileges)
            await buttons.rich_reply(
                message,
                f"Promoted {user_mention(user)} with moderation and group-management permissions.",
            )
        else:
            privileges = types.ChatPrivileges(
                can_manage_chat=False,
                can_delete_messages=False,
                can_manage_video_chats=False,
                can_restrict_members=False,
                can_promote_members=False,
                can_change_info=False,
                can_invite_users=False,
                can_post_messages=False,
                can_edit_messages=False,
                can_pin_messages=False,
                can_manage_topics=False,
            )
            await app.promote_chat_member(message.chat.id, user.id, privileges=privileges)
            await buttons.rich_reply(message, f"Demoted {user_mention(user)}.")
    except Exception as exc:
        await buttons.rich_reply(
            message,
            f"Action failed. Check my promote-admin permission. <code>{type(exc).__name__}</code>",
        )


@app.on_message(filters.command("id") & ~app.bl_users)
async def id_command(_, message: types.Message):
    """Show chat and sender identifiers in a clean, copyable layout."""
    target_message = message.reply_to_message
    target = target_message.from_user if target_message else message.from_user

    sections = [
        "<b>CHAT INFORMATION</b>",
        f"<blockquote>Chat ID: <code>{message.chat.id}</code></blockquote>",
    ]

    if target:
        user_lines = [
            f"Name: {user_mention(target)}",
            f"User ID: <code>{target.id}</code>",
        ]
        if target.username:
            user_lines.append(f"Username: <code>@{target.username}</code>")
        sections.extend([
            "<b>USER INFORMATION</b>",
            f"<blockquote>{chr(10).join(user_lines)}</blockquote>",
        ])
    elif target_message and target_message.sender_chat:
        sender_chat = target_message.sender_chat
        sections.extend([
            "<b>SENDER CHAT</b>",
            f"<blockquote>Chat ID: <code>{sender_chat.id}</code></blockquote>",
        ])

    await buttons.rich_reply(message, "\n".join(sections), expandable=False)


@app.on_message(filters.command("groupinfo") & filters.group & ~app.bl_users)
async def group_info(_, message: types.Message):
    chat = await app.get_chat(message.chat.id)
    member_count = getattr(chat, "members_count", None)
    description = (getattr(chat, "description", None) or "").strip()
    text = (
        f"<b>{chat.title}</b>\n"
        f"ID: <code>{chat.id}</code>\n"
        f"Members: <b>{member_count if member_count is not None else 'Unavailable'}</b>\n"
        f"Username: <code>@{chat.username}</code>" if chat.username else
        f"<b>{chat.title}</b>\nID: <code>{chat.id}</code>\n"
        f"Members: <b>{member_count if member_count is not None else 'Unavailable'}</b>\n"
        "Username: <i>Private group</i>"
    )
    if description:
        text += f"\n\n{description[:500]}"
    await buttons.rich_reply(message, text, expandable=False)


@app.on_message(filters.command(["admins", "adminlist"]) & filters.group & ~app.bl_users)
async def group_admins(_, message: types.Message):
    try:
        members = [
            member async for member in app.get_chat_members(
                message.chat.id,
                filter=enums.ChatMembersFilter.ADMINISTRATORS,
            )
        ]
    except Exception as exc:
        return await buttons.rich_reply(
            message, f"Could not fetch admins: <code>{type(exc).__name__}</code>"
        )
    rows = []
    for member in members[:50]:
        user = member.user
        role = "Owner" if member.status == enums.ChatMemberStatus.OWNER else "Admin"
        rows.append(f"• {user_mention(user)} — <i>{role}</i>")
    await buttons.rich_reply(
        message,
        "<b>GROUP ADMINS</b>\n" + ("\n".join(rows) if rows else "No admins found."),
        expandable=False,
    )
