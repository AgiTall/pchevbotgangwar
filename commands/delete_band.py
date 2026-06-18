import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
from services.band_service import delete_band
from services.updater import update_map_message

class DeleteBand(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="delete-band", description="Удалить банду (все её территории станут нейтральными)")
    @app_commands.describe(band_id="Уникальный ID банды")
    @app_commands.guild_only()
    async def delete_band_command(self, interaction: discord.Interaction, band_id: str):
        await interaction.response.defer()
        
        success = await delete_band(interaction.guild_id, band_id)
        
        if success:
            embed = discord.Embed(
                title="✅ Банда удалена",
                description=f"Банда с ID `{band_id}` была удалена. Все её территории стали нейтральными.",
                color=discord.Color.green(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)
            
            # Update map since territories became neutral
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
    await bot.add_cog(DeleteBand(bot))
