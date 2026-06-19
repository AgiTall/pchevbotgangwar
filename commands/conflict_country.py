import discord
from discord import app_commands
from discord.ext import commands
import os
from datetime import datetime
from services.band_service import get_band
from services.region_service import set_conflict
from services.updater import update_map_message

REGIONS_DIR = "assets/regions"

class ConflictCountry(commands.Cog):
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

    @app_commands.command(name="conflict-country", description="Объявить конфликт за регион между двумя бандами (админ-команда)")
    @app_commands.describe(attack="Уникальный ID атакующей банды", defend="Уникальный ID защищающейся банды", region="Название региона")
    @app_commands.autocomplete(region=region_autocomplete)
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def conflict_country_command(self, interaction: discord.Interaction, attack: str, defend: str, region: str):
        await interaction.response.defer(ephemeral=True)
        
        # Check if attacking band exists
        attacker = await get_band(interaction.guild_id, attack)
        if not attacker:
            embed = discord.Embed(
                title="❌ Ошибка",
                description=f"Атакующая банда с ID `{attack}` не найдена.",
                color=discord.Color.red(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        # Check if defending band exists
        defender = await get_band(interaction.guild_id, defend)
        if not defender:
            embed = discord.Embed(
                title="❌ Ошибка",
                description=f"Защищающаяся банда с ID `{defend}` не найдена.",
                color=discord.Color.red(),
                timestamp=datetime.now()
            )
            embed.set_footer(text="Система управления территориями")
            await interaction.followup.send(embed=embed, ephemeral=True)
            return
            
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

        # Assign conflict
        await set_conflict(interaction.guild_id, region, attack, defend)
        
        embed = discord.Embed(
            title="⚔️ Конфликт объявлен",
            description=f"Регион `{region}` теперь в состоянии конфликта!\n**{attacker.name}** атакует **{defender.name}**.",
            color=discord.Color.orange(),
            timestamp=datetime.now()
        )
        embed.set_footer(text="Система управления территориями")
        await interaction.followup.send(embed=embed, ephemeral=True)
        
        # Automatically update map
        await update_map_message(self.bot, interaction.guild_id, description=f"⚔️ **Конфликт!** {attacker.name} атакует {defender.name} за регион {region}!")

async def setup(bot: commands.Bot):
    await bot.add_cog(ConflictCountry(bot))
