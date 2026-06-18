import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
from services.map_renderer import generate_map

class MapCommand(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="map", description="Показать актуальную карту территорий")
    @app_commands.guild_only()
    async def map_command(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        map_image_io = await generate_map(interaction.guild_id)
        file = discord.File(fp=map_image_io, filename="map.png")
        
        embed = discord.Embed(
            title="🗺️ Актуальная карта территорий",
            description="Ниже представлена текущая политическая карта.",
            color=discord.Color.blurple(),
            timestamp=datetime.now()
        )
        embed.set_image(url="attachment://map.png")
        embed.set_footer(text="Система управления территориями")
        
        await interaction.followup.send(embed=embed, file=file)

async def setup(bot: commands.Bot):
    await bot.add_cog(MapCommand(bot))
