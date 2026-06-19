import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
from services.band_service import get_all_bands
from services.region_service import get_all_regions

class BandList(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="band-list", description="Список банд и их территорий")
    @app_commands.guild_only()
    async def band_list_command(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        bands = await get_all_bands(interaction.guild_id)
        if not bands:
            embed = discord.Embed(
                title="📋 Список банд",
                description="На сервере пока нет ни одной банды.",
                color=discord.Color.orange(),
                timestamp=datetime.now()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        regions = await get_all_regions(interaction.guild_id)
        
        # Map bands to their controlled regions
        band_regions = {band.id: [] for band in bands}
        for r in regions:
            # We only list owned regions, not conflicted ones
            if r.owner_band_id in band_regions:
                band_regions[r.owner_band_id].append(r.region_id)
        
        embed = discord.Embed(
            title="📋 Список банд",
            color=discord.Color.blue(),
            timestamp=datetime.now()
        )
        embed.set_footer(text="Система управления территориями")
        
        # Add fields for each band
        # Keep an eye on the 25 fields limit for discord embeds
        count = 0
        description = ""
        for band in bands:
            controlled = band_regions[band.id]
            regions_str = ", ".join(controlled) if controlled else "Нет территорий"
            
            if count < 25:
                embed.add_field(
                    name=f"[{band.id}] {band.name} (Цвет: {band.color})",
                    value=f"**Территории:** {regions_str}",
                    inline=False
                )
                count += 1
            else:
                # Fallback if too many bands
                description += f"**[{band.id}] {band.name}** ({band.color}): {regions_str}\n"
                
        if description:
            embed.description = "Внимание: не все банды поместились в список полей, остальные показаны ниже:\n" + description

        await interaction.followup.send(embed=embed, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(BandList(bot))
