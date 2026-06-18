import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
from services.region_service import clear_all_regions
from services.updater import update_map_message

class ClearMap(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="clear-map", description="Очистить карту от всех владельцев (сделать все регионы нейтральными)")
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def clear_map_command(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        await clear_all_regions(interaction.guild_id)
        
        embed = discord.Embed(
            title="🧹 Карта очищена",
            description="Все регионы теперь нейтральны.",
            color=discord.Color.green(),
            timestamp=datetime.now()
        )
        embed.set_footer(text="Система управления территориями")
        await interaction.followup.send(embed=embed, ephemeral=True)
        
        # Automatically update map
        await update_map_message(self.bot, interaction.guild_id)

async def setup(bot: commands.Bot):
    await bot.add_cog(ClearMap(bot))
