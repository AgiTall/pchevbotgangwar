import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
from services.band_service import rename_band
from services.updater import update_map_message

class RenameBand(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="rename", description="Переименовать банду")
    @app_commands.describe(
        band_id="Уникальный ID банды",
        new_name="Новое название банды"
    )
    @app_commands.guild_only()
    async def rename_band_command(self, interaction: discord.Interaction, band_id: str, new_name: str):
        await interaction.response.defer()
        
        success = await rename_band(interaction.guild_id, band_id, new_name)
        
        if success:
            embed = discord.Embed(
                title="✅ Банда переименована",
                description=f"Банда с ID `{band_id}` теперь называется **{new_name}**.",
                color=discord.Color.green(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)
            
            # Update map since name changed
            await update_map_message(self.bot, interaction.guild_id)
        else:
            embed = discord.Embed(
                title="❌ Ошибка",
                description=f"Банда с ID `{band_id}` не найдена.",
                color=discord.Color.red(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(RenameBand(bot))
