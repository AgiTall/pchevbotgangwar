from typing import List, Optional
from models.band import Band
from database.database import get_db_connection

async def create_band(guild_id: int, band_id: str, name: str, color: str) -> bool:
    """Create a new band for a guild. Returns True if successful, False if ID already exists."""
    async with get_db_connection() as db:
        try:
            await db.execute(
                "INSERT INTO bands (guild_id, id, name, color) VALUES (?, ?, ?, ?)",
                (guild_id, band_id, name, color)
            )
            await db.commit()
            return True
        except Exception:
            return False

async def delete_band(guild_id: int, band_id: str) -> bool:
    """Delete a band in a guild. The regions will be automatically set to neutral due to ON DELETE SET NULL."""
    async with get_db_connection() as db:
        cursor = await db.execute("DELETE FROM bands WHERE guild_id = ? AND id = ?", (guild_id, band_id))
        await db.commit()
        return cursor.rowcount > 0

async def rename_band(guild_id: int, band_id: str, new_name: str) -> bool:
    """Rename a band in a guild."""
    async with get_db_connection() as db:
        cursor = await db.execute("UPDATE bands SET name = ? WHERE guild_id = ? AND id = ?", (new_name, guild_id, band_id))
        await db.commit()
        return cursor.rowcount > 0

async def recolor_band(guild_id: int, band_id: str, new_color: str) -> bool:
    """Change the color of a band in a guild."""
    async with get_db_connection() as db:
        cursor = await db.execute("UPDATE bands SET color = ? WHERE guild_id = ? AND id = ?", (new_color, guild_id, band_id))
        await db.commit()
        return cursor.rowcount > 0

async def get_band(guild_id: int, band_id: str) -> Optional[Band]:
    """Get a band by ID in a guild."""
    async with get_db_connection() as db:
        async with db.execute("SELECT id, name, color FROM bands WHERE guild_id = ? AND id = ?", (guild_id, band_id)) as cursor:
            row = await cursor.fetchone()
            if row:
                return Band(guild_id=guild_id, id=row[0], name=row[1], color=row[2])
            return None

async def get_all_bands(guild_id: int) -> List[Band]:
    """Get all bands for a guild."""
    async with get_db_connection() as db:
        async with db.execute("SELECT id, name, color FROM bands WHERE guild_id = ?", (guild_id,)) as cursor:
            rows = await cursor.fetchall()
            return [Band(guild_id=guild_id, id=row[0], name=row[1], color=row[2]) for row in rows]
