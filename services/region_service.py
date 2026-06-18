from typing import List, Optional
from models.region import Region
from database.database import get_db_connection

async def set_region_owner(guild_id: int, region_id: str, band_id: str) -> None:
    """Set the owner of a region in a guild, replacing if it already exists."""
    async with get_db_connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO regions (guild_id, region_id, owner_band_id, conflict_attacker_id, conflict_defender_id) VALUES (?, ?, ?, NULL, NULL)",
            (guild_id, region_id, band_id)
        )
        await db.commit()

async def clear_region_owner(guild_id: int, region_id: str) -> None:
    """Make a region neutral in a guild."""
    async with get_db_connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO regions (guild_id, region_id, owner_band_id, conflict_attacker_id, conflict_defender_id) VALUES (?, ?, NULL, NULL, NULL)",
            (guild_id, region_id)
        )
        await db.commit()

async def clear_all_regions(guild_id: int) -> None:
    """Make all regions neutral by clearing all owner assignments in a guild."""
    async with get_db_connection() as db:
        await db.execute("UPDATE regions SET owner_band_id = NULL, conflict_attacker_id = NULL, conflict_defender_id = NULL WHERE guild_id = ?", (guild_id,))
        await db.commit()

async def get_region_owner(guild_id: int, region_id: str) -> Optional[str]:
    """Get the band_id owning a region in a guild."""
    async with get_db_connection() as db:
        async with db.execute("SELECT owner_band_id FROM regions WHERE guild_id = ? AND region_id = ?", (guild_id, region_id)) as cursor:
            row = await cursor.fetchone()
            if row:
                return row[0]
            return None

async def get_all_regions(guild_id: int) -> List[Region]:
    """Get all regions that have records in the database for a guild."""
    async with get_db_connection() as db:
        async with db.execute("SELECT region_id, owner_band_id, conflict_attacker_id, conflict_defender_id FROM regions WHERE guild_id = ?", (guild_id,)) as cursor:
            rows = await cursor.fetchall()
            return [Region(guild_id=guild_id, region_id=row[0], owner_band_id=row[1], conflict_attacker_id=row[2], conflict_defender_id=row[3]) for row in rows]

async def set_conflict(guild_id: int, region_id: str, attacker_id: str, defender_id: str) -> None:
    """Set a conflict status on a region in a guild."""
    async with get_db_connection() as db:
        # First ensure the region exists, keeping the existing owner_band_id if present
        owner = await get_region_owner(guild_id, region_id)
        await db.execute(
            "INSERT OR REPLACE INTO regions (guild_id, region_id, owner_band_id, conflict_attacker_id, conflict_defender_id) VALUES (?, ?, ?, ?, ?)",
            (guild_id, region_id, owner, attacker_id, defender_id)
        )
        await db.commit()
