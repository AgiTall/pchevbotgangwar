import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
from services.band_service import recolor_band
from services.updater import update_map_message

class RecolorBand(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="recolor", description="Изменить цвет банды")
    @app_commands.describe(
        band_id="Уникальный ID банды",
        new_color="Новый HEX цвет (например, FF0000 или #FF0000)"
    )
    @app_commands.guild_only()
    async def recolor_band_command(self, interaction: discord.Interaction, band_id: str, new_color: str):
        await interaction.response.defer()
        
        # Ensure it starts with # if we strictly want it, though our renderer handles without
        if not new_color.startswith('#'):
            new_color = '#' + new_color
            
        success = await recolor_band(interaction.guild_id, band_id, new_color)
        
        if success:
            embed = discord.Embed(
                title="✅ Цвет банды изменен",
                description=f"Банде с ID `{band_id}` установлен новый цвет: **{new_color}**.",
                color=discord.Color.green(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)
            
            # Update map since color changed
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
    await bot.add_cog(RecolorBand(bot))
