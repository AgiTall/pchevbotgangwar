import discord
from discord import app_commands
from discord.ext import commands
import os
from datetime import datetime
from services.region_service import clear_region_owner
from services.updater import update_map_message

REGIONS_DIR = "assets/regions"

class UnpaintCountry(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def get_available_regions(self):
        if not os.path.exists(REGIONS_DIR):
            return []
        regions = []
        for f in os.listdir(REGIONS_DIR):
            if f.endswith(".png"):
                regions.append(f[:-4])
        return regions

    async def region_autocomplete(self, interaction: discord.Interaction, current: str):
        regions = self.get_available_regions()
        return [
            app_commands.Choice(name=region, value=region)
            for region in regions if current.lower() in region.lower()
        ][:25]

    @app_commands.command(name="unpaint-country", description="Сделать регион нейтральным (админ-команда)")
    @app_commands.describe(region="Название региона")
    @app_commands.autocomplete(region=region_autocomplete)
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def unpaint_country_command(self, interaction: discord.Interaction, region: str):
        await interaction.response.defer(ephemeral=True)
        
        # Check if region is valid
        if region not in self.get_available_regions():
            embed = discord.Embed(
                title="❌ Ошибка",
                description=f"Регион `{region}` не найден в ассетах.",
                color=discord.Color.red(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        # Clear owner
        await clear_region_owner(interaction.guild_id, region)
        
        embed = discord.Embed(
            title="✅ Регион освобожден",
            description=f"Регион `{region}` теперь нейтральный.",
            color=discord.Color.green(),
            timestamp=datetime.now()
        )
        embed.set_footer(text="Система управления территориями")
        await interaction.followup.send(embed=embed, ephemeral=True)
        
        # Automatically update map
        await update_map_message(self.bot, interaction.guild_id, description=f"Регион **{region}** снова стал нейтральным!")

async def setup(bot: commands.Bot):
    await bot.add_cog(UnpaintCountry(bot))
