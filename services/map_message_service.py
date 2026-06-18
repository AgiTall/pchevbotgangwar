from typing import Optional, Tuple
from database.database import get_db_connection

async def set_map_message(guild_id: int, channel_id: int, message_id: int) -> None:
    """Save the channel and message IDs for the map message in a guild."""
    async with get_db_connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO map_message (guild_id, channel_id, message_id) VALUES (?, ?, ?)",
            (guild_id, channel_id, message_id)
        )
        await db.commit()

async def get_map_message(guild_id: int) -> Optional[Tuple[int, int]]:
    """Retrieve the channel and message IDs for the map message in a guild. Returns (channel_id, message_id) or None."""
    async with get_db_connection() as db:
        async with db.execute("SELECT channel_id, message_id FROM map_message WHERE guild_id = ?", (guild_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return (row[0], row[1])
            return None
