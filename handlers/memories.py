"""
Memories Vault Router.
Stores and replays event videos & photos grouped by Album / Title (e.g. Dubai, Turkey)
with optional short descriptions, search, and clean album management.
"""
from __future__ import annotations

import html
import logging
from typing import Any
from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from database import Database
from keyboards import (
    get_main_reply_keyboard,
    get_memories_albums_keyboard,
    get_memory_album_actions_keyboard,
    get_memory_delete_albums_keyboard,
    get_memory_manage_items_keyboard,
    get_memory_pick_title_keyboard,
    get_memory_skip_desc_keyboard,
    get_memory_upload_done_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="memories_router")

MEMORIES_TRIGGERS = {
    "🎞️ memories",
    "memories",
    "my memories",
    "memory",
    "videos",
    "my videos",
}

MAIN_MENU_BUTTONS = {
    "💸 Expenses",
    "📅 My Planner",
    "➕ Quick Todo",
    "📊 Today's Summary",
    "🎞️ Memories",
}


class MemoryStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_media = State()
    waiting_for_description = State()
    waiting_for_direct_title = State()
    waiting_for_search_query = State()


# =============================================================================
# Helpers
# =============================================================================

def extract_media_from_message(message: Message) -> tuple[str, str] | None:
    """Extract (media_type, file_id) from a video, photo, video_note, or media document."""
    if message.video:
        return "video", message.video.file_id
    if message.photo:
        return "photo", message.photo[-1].file_id
    if message.video_note:
        return "video_note", message.video_note.file_id
    if message.document:
        mime = (message.document.mime_type or "").lower()
        if mime.startswith("video/") or mime.startswith("image/"):
            return "document", message.document.file_id
    return None


async def build_memories_home_view(user_id: int, db: Database) -> tuple[str, Any]:
    """Build the Memories dashboard text and album-title buttons."""
    albums = await db.get_memory_albums(user_id)
    if not albums:
        text = (
            "🎞️ <b>Your Memories Vault</b>\n\n"
            "<i>No memories saved yet.</i>\n\n"
            "Tap <b>➕ Add Memory</b> below — or simply send any video or photo "
            "right here — to save trips, events, and moments by title "
            "(like <code>Dubai</code> or <code>Turkey</code>)."
        )
    else:
        total_items = sum(a["item_count"] for a in albums)
        text = (
            f"🎞️ <b>Your Memories Vault</b> ({len(albums)} titles, {total_items} items)\n\n"
            "Tap any title below to watch all saved videos &amp; photos from it:"
        )
    return text, get_memories_albums_keyboard(albums)


async def send_memory_item(
    target_message: Message,
    item: dict[str, Any],
    index: int | None = None,
    total: int | None = None,
) -> None:
    """Send a saved video/photo memory back to the user with its title and description."""
    safe_title = html.escape(item["title"])
    counter = f" ({index}/{total})" if (index is not None and total is not None) else ""
    lines = [f"🎞️ <b>{safe_title}</b>{counter}"]

    desc = (item.get("description") or "").strip()
    if desc:
        lines.append(f"📝 {html.escape(desc)}")

    date_part = (item.get("created_at") or "")[:16]
    if date_part:
        lines.append(f"📅 <code>{date_part}</code>")

    caption = "\n".join(lines)
    media_type = item["media_type"]
    file_id = item["file_id"]

    if media_type == "video":
        await target_message.answer_video(video=file_id, caption=caption, parse_mode="HTML")
    elif media_type == "photo":
        await target_message.answer_photo(photo=file_id, caption=caption, parse_mode="HTML")
    elif media_type == "video_note":
        await target_message.answer(caption, parse_mode="HTML")
        await target_message.answer_video_note(video_note=file_id)
    else:
        await target_message.answer_document(document=file_id, caption=caption, parse_mode="HTML")


async def handle_memory_breakout(message: Message, state: FSMContext, db: Database) -> bool:
    """Exit memory FSM state cleanly if the user taps a main menu button or command."""
    text = (message.text or "").strip()
    if text not in MAIN_MENU_BUTTONS and not text.startswith("/"):
        return False

    await state.clear()
    if text == "🎞️ Memories" or text == "/memories":
        home_text, keyboard = await build_memories_home_view(message.from_user.id, db)
        await message.answer(home_text, reply_markup=keyboard, parse_mode="HTML")
        return True
    if text == "📅 My Planner" or text == "/plan":
        from handlers.planner import build_planner_dashboard_message
        p_text, p_kb = await build_planner_dashboard_message(message.from_user.id, db)
        await message.answer(p_text, reply_markup=p_kb, parse_mode="HTML")
        return True
    if text == "💸 Expenses" or text == "/expenses":
        from handlers.expenses import show_expenses_menu
        await show_expenses_menu(message)
        return True
    if text == "📊 Today's Summary":
        from handlers.common import handle_todays_summary
        await handle_todays_summary(message, db)
        return True
    if text == "➕ Quick Todo":
        from handlers.planner import prompt_quick_todo_button
        await prompt_quick_todo_button(message, state)
        return True
    if text == "/cancel":
        await message.answer("❌ Action cancelled.", reply_markup=get_main_reply_keyboard())
        return True
    return False


async def finalize_and_save_memory(
    target_message: Message,
    state: FSMContext,
    db: Database,
    user_id: int,
    title: str,
    media_type: str,
    file_id: str,
    description: str,
    continue_album: bool,
) -> None:
    """Persist a memory to DB and send clear confirmation with next-step buttons."""
    mem_id = await db.add_memory(
        user_id=user_id,
        title=title,
        media_type=media_type,
        file_id=file_id,
        description=description,
    )
    items = await db.get_memories_by_title(user_id, title)
    album_id = items[0]["id"] if items else mem_id
    canonical_title = items[0]["title"] if items else title
    safe_title = html.escape(canonical_title)
    desc_line = f"\n📝 <i>{html.escape(description)}</i>" if description.strip() else ""

    if continue_album:
        await state.set_state(MemoryStates.waiting_for_media)
        await state.update_data(memory_title=canonical_title, pending_media=None)
        await target_message.answer(
            f"✅ <b>Saved to {safe_title}!</b> (Total in album: {len(items)}){desc_line}\n\n"
            f"Send another video/photo for <b>{safe_title}</b>, or tap <b>✅ Done</b>.",
            reply_markup=get_memory_upload_done_keyboard(album_id),
            parse_mode="HTML",
        )
    else:
        await state.clear()
        await target_message.answer(
            f"✅ <b>Saved to {safe_title}!</b> (Total in album: {len(items)}){desc_line}",
            reply_markup=get_memory_album_actions_keyboard(album_id),
            parse_mode="HTML",
        )


# =============================================================================
# Memories Home & Album Playback
# =============================================================================

@router.message(Command("memories"))
@router.message(
    StateFilter(None),
    F.text.func(lambda t: t and t.strip().lower() in MEMORIES_TRIGGERS),
)
async def show_memories_home(message: Message, db: Database) -> None:
    """Show all saved memory titles (e.g. Dubai, Turkey)."""
    text, keyboard = await build_memories_home_view(message.from_user.id, db)
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


@router.callback_query(F.data == "mem_home")
async def callback_memories_home(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    """Return to Memories title list and clear any active upload state."""
    await state.clear()
    text, keyboard = await build_memories_home_view(callback.from_user.id, db)
    if callback.message:
        try:
            await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
        except Exception:
            await callback.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("mem_album:"))
async def callback_open_memory_album(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    """Send all videos/photos saved under the tapped memory title."""
    await state.clear()
    parts = callback.data.split(":")
    if len(parts) != 2 or not parts[1].isdigit():
        await callback.answer("Invalid memory album.")
        return

    album_id = int(parts[1])
    user_id = callback.from_user.id
    anchor = await db.get_memory_by_id(album_id, user_id)
    if not anchor:
        await callback.answer("This memory album no longer exists.", show_alert=True)
        return

    title = anchor["title"]
    items = await db.get_memories_by_title(user_id, title)
    if not items:
        await callback.answer("No videos found in this album.", show_alert=True)
        return

    await callback.answer(f"Sending {len(items)} items from {title}...")

    if callback.message:
        safe_title = html.escape(title)
        await callback.message.answer(
            f"🎞️ <b>{safe_title}</b> — sending {len(items)} memory item(s)...",
            parse_mode="HTML",
        )
        total = len(items)
        for idx, item in enumerate(items, start=1):
            try:
                await send_memory_item(callback.message, item, index=idx, total=total)
            except Exception as e:
                logger.error(f"Failed sending memory id={item['id']}: {e}")
                await callback.message.answer(
                    f"⚠️ Could not load item #{idx} from <b>{safe_title}</b>.",
                    parse_mode="HTML",
                )

        await callback.message.answer(
            f"✅ Finished showing <b>{safe_title}</b> ({total} item(s)).",
            reply_markup=get_memory_album_actions_keyboard(items[0]["id"]),
            parse_mode="HTML",
        )


# =============================================================================
# Guided Add Memory Flow
# =============================================================================

@router.callback_query(F.data == "mem_add")
async def callback_start_add_memory(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    """Start adding a new memory by asking for the trip/event title."""
    user_id = callback.from_user.id
    albums = await db.get_memory_albums(user_id)
    await state.set_state(MemoryStates.waiting_for_title)
    await state.update_data(pending_media=None)

    prompt = (
        "🏷️ <b>Enter a Title / Place for this Memory:</b>\n"
        "<i>(e.g. <code>Dubai</code>, <code>Turkey</code>, <code>Birthday</code>)</i>"
    )
    if albums:
        prompt += "\n\nOr tap an existing memory title below to add to it:"

    if callback.message:
        await callback.message.edit_text(
            prompt,
            reply_markup=get_memory_pick_title_keyboard(albums),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("mem_add_to:"))
async def callback_add_to_existing_album(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    """Jump straight to uploading videos for a chosen existing memory title."""
    parts = callback.data.split(":")
    if len(parts) != 2 or not parts[1].isdigit():
        await callback.answer("Invalid album.")
        return

    album_id = int(parts[1])
    user_id = callback.from_user.id
    anchor = await db.get_memory_by_id(album_id, user_id)
    if not anchor:
        await callback.answer("Album not found.", show_alert=True)
        return

    title = anchor["title"]
    await state.set_state(MemoryStates.waiting_for_media)
    await state.update_data(memory_title=title, pending_media=None)

    safe_title = html.escape(title)
    if callback.message:
        await callback.message.answer(
            f"🎥 <b>Adding to: {safe_title}</b>\n\n"
            "Send your <b>video</b> (or photo) now!\n"
            "<i>💡 You can include a caption when sending, or send it first and type a short description after.</i>",
            reply_markup=get_memory_upload_done_keyboard(album_id),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("mem_pick_title:"))
async def callback_pick_memory_title(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    """Handle tapping an existing title either before or after sending a video."""
    parts = callback.data.split(":")
    if len(parts) != 2 or not parts[1].isdigit():
        await callback.answer("Invalid selection.")
        return

    album_id = int(parts[1])
    user_id = callback.from_user.id
    anchor = await db.get_memory_by_id(album_id, user_id)
    if not anchor:
        await callback.answer("Album not found.", show_alert=True)
        return

    title = anchor["title"]
    data = await state.get_data()
    pending = data.get("pending_media")

    if pending and callback.message:
        caption = (pending.get("caption") or "").strip()
        if caption:
            await finalize_and_save_memory(
                target_message=callback.message,
                state=state,
                db=db,
                user_id=user_id,
                title=title,
                media_type=pending["media_type"],
                file_id=pending["file_id"],
                description=caption,
                continue_album=False,
            )
            await callback.answer(f"Saved to {title}!")
            return

        # No caption yet: ask for short description
        await state.set_state(MemoryStates.waiting_for_description)
        await state.update_data(memory_title=title, continue_album=False)
        await callback.message.edit_text(
            f"✍️ Selected <b>{html.escape(title)}</b>!\n\n"
            "Now write a short description about this video/moment "
            "(or tap <b>Save Without Description</b>):",
            reply_markup=get_memory_skip_desc_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    # Guided flow: wait for media upload
    await state.set_state(MemoryStates.waiting_for_media)
    await state.update_data(memory_title=title, pending_media=None)
    if callback.message:
        await callback.message.edit_text(
            f"🎥 <b>Memory Title: {html.escape(title)}</b>\n\n"
            "Now send your <b>video</b> (or photo)!\n"
            "<i>💡 Add a caption if you want, or send it alone and I'll ask for a description.</i>",
            reply_markup=get_memory_upload_done_keyboard(album_id),
            parse_mode="HTML",
        )
    await callback.answer()


@router.message(MemoryStates.waiting_for_title, F.text)
async def receive_new_memory_title(
    message: Message, state: FSMContext, db: Database
) -> None:
    """Accept a typed memory title in the guided flow."""
    if await handle_memory_breakout(message, state, db):
        return

    title = " ".join((message.text or "").strip().split())
    if not title:
        await message.answer("⚠️ Please type a valid title (e.g. <code>Dubai</code>).", parse_mode="HTML")
        return

    await state.set_state(MemoryStates.waiting_for_media)
    await state.update_data(memory_title=title, pending_media=None)
    await message.answer(
        f"🎥 <b>Memory Title: {html.escape(title)}</b>\n\n"
        "Now send your <b>video</b> (or photo)!\n"
        "<i>💡 Add a caption with the video, or send the video first and write the description next.</i>",
        reply_markup=get_memory_upload_done_keyboard(),
        parse_mode="HTML",
    )


@router.message(MemoryStates.waiting_for_media)
async def receive_memory_media(
    message: Message, state: FSMContext, db: Database
) -> None:
    """Receive video/photo while inside a memory album upload session."""
    if message.text and await handle_memory_breakout(message, state, db):
        return

    media = extract_media_from_message(message)
    if not media:
        await message.answer(
            "🎥 Please send a <b>video</b> or <b>photo</b> to save, or tap <b>✅ Done</b>.",
            reply_markup=get_memory_upload_done_keyboard(),
            parse_mode="HTML",
        )
        return

    media_type, file_id = media
    data = await state.get_data()
    title = data.get("memory_title", "Untitled Memory")
    caption = (message.caption or "").strip()

    if caption:
        await finalize_and_save_memory(
            target_message=message,
            state=state,
            db=db,
            user_id=message.from_user.id,
            title=title,
            media_type=media_type,
            file_id=file_id,
            description=caption,
            continue_album=True,
        )
    else:
        await state.set_state(MemoryStates.waiting_for_description)
        await state.update_data(
            memory_title=title,
            continue_album=True,
            pending_media={"media_type": media_type, "file_id": file_id, "caption": ""},
        )
        await message.answer(
            f"✍️ Got your media for <b>{html.escape(title)}</b>!\n\n"
            "Write a short description about it (or tap <b>⏭️ Save Without Description</b>):",
            reply_markup=get_memory_skip_desc_keyboard(),
            parse_mode="HTML",
        )


@router.message(MemoryStates.waiting_for_description, F.text)
async def receive_memory_description(
    message: Message, state: FSMContext, db: Database
) -> None:
    """Save description for a pending video/photo memory."""
    if await handle_memory_breakout(message, state, db):
        return

    data = await state.get_data()
    pending = data.get("pending_media")
    title = data.get("memory_title")
    continue_album = bool(data.get("continue_album", True))

    if not pending or not title:
        await state.clear()
        await message.answer("⚠️ Session expired. Tap <b>🎞️ Memories</b> to start again.", parse_mode="HTML")
        return

    description = (message.text or "").strip()
    await finalize_and_save_memory(
        target_message=message,
        state=state,
        db=db,
        user_id=message.from_user.id,
        title=title,
        media_type=pending["media_type"],
        file_id=pending["file_id"],
        description=description,
        continue_album=continue_album,
    )


@router.callback_query(F.data == "mem_skip_desc")
async def callback_skip_description(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    """Save pending memory with an empty description."""
    data = await state.get_data()
    pending = data.get("pending_media")
    title = data.get("memory_title")
    continue_album = bool(data.get("continue_album", True))

    if not pending or not title or not callback.message:
        await state.clear()
        await callback.answer("Session expired.", show_alert=True)
        return

    await finalize_and_save_memory(
        target_message=callback.message,
        state=state,
        db=db,
        user_id=callback.from_user.id,
        title=title,
        media_type=pending["media_type"],
        file_id=pending["file_id"],
        description="",
        continue_album=continue_album,
    )
    await callback.answer("Memory saved!")


# =============================================================================
# Direct Video / Photo Drop (No Command Needed)
# =============================================================================

@router.message(
    StateFilter(None),
    F.video | F.photo | F.video_note | F.document,
)
async def handle_direct_media_drop(
    message: Message, state: FSMContext, db: Database
) -> None:
    """If user drops a video/photo directly in chat, ask which memory title to save it under."""
    media = extract_media_from_message(message)
    if not media:
        return

    media_type, file_id = media
    caption = (message.caption or "").strip()
    user_id = message.from_user.id
    albums = await db.get_memory_albums(user_id)

    await state.set_state(MemoryStates.waiting_for_direct_title)
    await state.update_data(
        pending_media={"media_type": media_type, "file_id": file_id, "caption": caption},
        continue_album=False,
    )

    desc_preview = f"\n📝 Caption: <i>{html.escape(caption)}</i>" if caption else ""
    prompt = (
        f"🎞️ <b>Save to Memories?</b>{desc_preview}\n\n"
        "Type a title/place (e.g. <code>Dubai</code>, <code>Turkey</code>)"
    )
    if albums:
        prompt += ", or tap an existing title below:"
    else:
        prompt += ":"

    await message.answer(
        prompt,
        reply_markup=get_memory_pick_title_keyboard(albums),
        parse_mode="HTML",
    )


@router.message(MemoryStates.waiting_for_direct_title, F.text)
async def receive_direct_media_title(
    message: Message, state: FSMContext, db: Database
) -> None:
    """Handle typed title after a direct video/photo drop."""
    if await handle_memory_breakout(message, state, db):
        return

    title = " ".join((message.text or "").strip().split())
    if not title:
        await message.answer("⚠️ Please type a title like <code>Dubai</code>.", parse_mode="HTML")
        return

    data = await state.get_data()
    pending = data.get("pending_media")
    if not pending:
        await state.clear()
        await message.answer("⚠️ Video session expired. Please send the video again.")
        return

    caption = (pending.get("caption") or "").strip()
    if caption:
        await finalize_and_save_memory(
            target_message=message,
            state=state,
            db=db,
            user_id=message.from_user.id,
            title=title,
            media_type=pending["media_type"],
            file_id=pending["file_id"],
            description=caption,
            continue_album=False,
        )
    else:
        await state.set_state(MemoryStates.waiting_for_description)
        await state.update_data(memory_title=title, continue_album=False)
        await message.answer(
            f"✍️ Saving to <b>{html.escape(title)}</b>!\n\n"
            "Now write a short description about it (or tap <b>⏭️ Save Without Description</b>):",
            reply_markup=get_memory_skip_desc_keyboard(),
            parse_mode="HTML",
        )


# =============================================================================
# Search & Delete / Manage
# =============================================================================

@router.callback_query(F.data == "mem_search")
async def callback_start_search(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt user for a search keyword."""
    await state.set_state(MemoryStates.waiting_for_search_query)
    if callback.message:
        await callback.message.answer(
            "🔍 <b>Search Memories</b>\n\n"
            "Type a word from a title or description (e.g. <code>Dubai</code>, <code>beach</code>):",
            parse_mode="HTML",
        )
    await callback.answer()


@router.message(MemoryStates.waiting_for_search_query, F.text)
async def receive_memory_search_query(
    message: Message, state: FSMContext, db: Database
) -> None:
    """Execute keyword search across titles and descriptions and send matches."""
    if await handle_memory_breakout(message, state, db):
        return

    query = (message.text or "").strip()
    await state.clear()
    if not query:
        await message.answer("⚠️ Empty search cancelled.")
        return

    user_id = message.from_user.id
    results = await db.search_memories(user_id, query)
    if not results:
        text, keyboard = await build_memories_home_view(user_id, db)
        await message.answer(
            f"🔍 No memories matched <b>\"{html.escape(query)}\"</b>.\n\n{text}",
            reply_markup=keyboard,
            parse_mode="HTML",
        )
        return

    await message.answer(
        f"🔍 Found <b>{len(results)}</b> memory item(s) matching <b>\"{html.escape(query)}\"</b>:",
        parse_mode="HTML",
    )
    for idx, item in enumerate(results, start=1):
        try:
            await send_memory_item(message, item, index=idx, total=len(results))
        except Exception as e:
            logger.error(f"Error sending search result {item['id']}: {e}")

    text, keyboard = await build_memories_home_view(user_id, db)
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


@router.callback_query(F.data.startswith("mem_manage:"))
async def callback_manage_album(callback: CallbackQuery, db: Database) -> None:
    """Show delete buttons for each item inside a memory album."""
    parts = callback.data.split(":")
    if len(parts) != 2 or not parts[1].isdigit():
        await callback.answer("Invalid album.")
        return

    album_id = int(parts[1])
    user_id = callback.from_user.id
    anchor = await db.get_memory_by_id(album_id, user_id)
    if not anchor:
        await callback.answer("Album not found.", show_alert=True)
        return

    title = anchor["title"]
    items = await db.get_memories_by_title(user_id, title)
    if not items:
        await callback.answer("Album is already empty.")
        return

    lines = [f"🗑️ <b>Manage: {html.escape(title)}</b>\n"]
    for idx, item in enumerate(items, start=1):
        icon = "🎥" if item["media_type"] in ("video", "video_note") else "🖼️"
        desc = html.escape((item.get("description") or "No description")[:60])
        lines.append(f"<b>#{idx}</b> {icon} {desc}")

    lines.append("\nTap a number below to delete that item:")
    if callback.message:
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=get_memory_manage_items_keyboard(items, items[0]["id"]),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("mem_del_item:"))
async def callback_delete_memory_item(callback: CallbackQuery, db: Database) -> None:
    """Delete a single video/photo from an album."""
    parts = callback.data.split(":")
    if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
        await callback.answer("Invalid item.")
        return

    mem_id = int(parts[1])
    album_id = int(parts[2])
    user_id = callback.from_user.id

    item = await db.get_memory_by_id(mem_id, user_id)
    if not item:
        await callback.answer("Item already deleted.", show_alert=True)
        return

    title = item["title"]
    await db.delete_memory(mem_id, user_id)
    await callback.answer("Memory item deleted.")

    remaining = await db.get_memories_by_title(user_id, title)
    if not remaining:
        text, keyboard = await build_memories_home_view(user_id, db)
        if callback.message:
            await callback.message.edit_text(
                f"🗑️ Deleted last item from <b>{html.escape(title)}</b>.\n\n{text}",
                reply_markup=keyboard,
                parse_mode="HTML",
            )
        return

    lines = [f"🗑️ <b>Manage: {html.escape(title)}</b>\n"]
    for idx, rem in enumerate(remaining, start=1):
        icon = "🎥" if rem["media_type"] in ("video", "video_note") else "🖼️"
        desc = html.escape((rem.get("description") or "No description")[:60])
        lines.append(f"<b>#{idx}</b> {icon} {desc}")
    lines.append("\nTap a number below to delete that item:")

    if callback.message:
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=get_memory_manage_items_keyboard(remaining, remaining[0]["id"]),
            parse_mode="HTML",
        )


@router.callback_query(F.data == "mem_del_menu")
async def callback_delete_albums_menu(callback: CallbackQuery, db: Database) -> None:
    """Show list of memory albums to delete."""
    albums = await db.get_memory_albums(callback.from_user.id)
    if not albums:
        await callback.answer("No memories to delete.")
        return
    if callback.message:
        await callback.message.edit_text(
            "🗑️ <b>Select a Memory Album to Delete:</b>",
            reply_markup=get_memory_delete_albums_keyboard(albums),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("mem_del_album:"))
async def callback_delete_memory_album(callback: CallbackQuery, db: Database) -> None:
    """Delete an entire memory album by anchor ID."""
    parts = callback.data.split(":")
    if len(parts) != 2 or not parts[1].isdigit():
        await callback.answer("Invalid album.")
        return

    album_id = int(parts[1])
    user_id = callback.from_user.id
    anchor = await db.get_memory_by_id(album_id, user_id)
    if not anchor:
        await callback.answer("Album already deleted.", show_alert=True)
        return

    title = anchor["title"]
    count = await db.delete_memory_album(user_id, title)
    await callback.answer(f"Deleted {title} ({count} items).")

    text, keyboard = await build_memories_home_view(user_id, db)
    if callback.message:
        await callback.message.edit_text(
            f"🗑️ Deleted <b>{html.escape(title)}</b> ({count} item(s)).\n\n{text}",
            reply_markup=keyboard,
            parse_mode="HTML",
        )


@router.callback_query(F.data == "mem_cancel")
async def callback_cancel_memory_flow(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    """Cancel active memory flow and return to Memories home."""
    await state.clear()
    text, keyboard = await build_memories_home_view(callback.from_user.id, db)
    if callback.message:
        try:
            await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
        except Exception:
            await callback.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer("Cancelled.")
