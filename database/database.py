import aiosqlite
import logging

DB_PATH = "database.sqlite"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        # Create tables without dropping them to preserve data
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bands (
                guild_id INTEGER NOT NULL,
                id TEXT,
                name TEXT NOT NULL,
                color TEXT NOT NULL,
                PRIMARY KEY (guild_id, id)
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS regions (
                guild_id INTEGER NOT NULL,
                region_id TEXT,
                owner_band_id TEXT,
                PRIMARY KEY (guild_id, region_id),
                FOREIGN KEY(guild_id, owner_band_id) REFERENCES bands(guild_id, id) ON DELETE SET NULL
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS map_message (
                guild_id INTEGER PRIMARY KEY,
                channel_id INTEGER,
                message_id INTEGER
            )
        """)
        
        await db.commit()

        # Migrate existing regions table for conflict tracking
        try:
            await db.execute("ALTER TABLE regions ADD COLUMN conflict_attacker_id TEXT")
        except aiosqlite.OperationalError:
            pass # Column exists

        try:
            await db.execute("ALTER TABLE regions ADD COLUMN conflict_defender_id TEXT")
        except aiosqlite.OperationalError:
            pass # Column exists

        logging.info("Database initialized successfully with server-isolated schema.")

def get_db_connection():
    return aiosqlite.connect(DB_PATH)
