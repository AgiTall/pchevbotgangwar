import discord
from discord.ext import commands
import os
import logging
from dotenv import load_dotenv
from database.database import init_db
from keep_alive import keep_alive

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("discord_bot")

load_dotenv()

class TerritoryBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        # Initialize database
        await init_db()
        
        # Load extensions/cogs
        cogs = [
            "commands.help_command",
            "commands.create_band",
            "commands.delete_band",
            "commands.paint_country",
            "commands.unpaint_country",
            "commands.conflict_country",
            "commands.send_map_message",
            "commands.clear_map",
            "commands.rename_band",
            "commands.band_list",
            "commands.recolor_band"
        ]
        
        for cog in cogs:
            try:
                await self.load_extension(cog)
                logger.info(f"Loaded extension {cog}")
            except Exception as e:
                logger.error(f"Failed to load extension {cog}: {e}")
                
        # Sync slash commands
        try:
            synced = await self.tree.sync()
            logger.info(f"Synced {len(synced)} command(s)")
        except Exception as e:
            logger.error(f"Failed to sync commands: {e}")

bot = TerritoryBot()

@bot.event
async def on_ready():
    logger.info(f"Logged in as {bot.user} (ID: {bot.user.id})")
    logger.info("------")

if __name__ == "__main__":
    TOKEN = os.environ.get("DISCORD_TOKEN")
    if not TOKEN or TOKEN == "ВАШ_ТОКЕН_БОТА":
        logger.warning("Please set your DISCORD_TOKEN in the .env file or environment variables.")
    else:
        keep_alive()
        bot.run(TOKEN)
