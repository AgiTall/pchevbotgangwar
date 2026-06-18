import discord
from discord import app_commands
from discord.ext import commands
import re
from datetime import datetime
from services.band_service import create_band

class CreateBand(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="create-band", description="Создать новую банду")
    @app_commands.describe(name="Название банды", band_id="Уникальный ID банды", color="HEX цвет (например, #00FF00)")
    @app_commands.guild_only()
    async def create_band_command(self, interaction: discord.Interaction, name: str, band_id: str, color: str):
        await interaction.response.defer(ephemeral=True)
        # Validate HEX color
        if not re.match(r'^#(?:[0-9a-fA-F]{3}){1,2}$', color):
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Некорректный HEX цвет. Используйте формат #RRGGBB.",
                color=discord.Color.red(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        success = await create_band(interaction.guild_id, band_id, name, color)
        
        if success:
            embed = discord.Embed(
                title="✅ Банда создана",
                description=f"Банда **{name}** успешно создана!\nID: `{band_id}`\nЦвет: `{color}`",
                color=discord.Color.green(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)
        else:
            embed = discord.Embed(
                title="❌ Ошибка",
                description=f"Банда с ID `{band_id}` уже существует.",
                color=discord.Color.red(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(CreateBand(bot))
