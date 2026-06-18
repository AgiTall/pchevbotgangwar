import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
from services.map_renderer import generate_map
from services.map_message_service import set_map_message

class SendMapMessage(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="send-map-message", description="Опубликовать постоянное сообщение с картой (админ-команда)")
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def send_map_message_command(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        map_image_io = await generate_map(interaction.guild_id)
        file = discord.File(fp=map_image_io, filename="map.png")
        
        embed = discord.Embed(
            title="🗺️ Актуальная карта территорий",
            description="Карта обновляется автоматически при изменениях.",
            color=discord.Color.blurple(),
            timestamp=datetime.now()
        )
        embed.set_image(url="attachment://map.png")
        embed.set_footer(text="Система управления территориями")
        
        # Send the map to the current channel
        try:
            message = await interaction.channel.send(embed=embed, file=file)
        except discord.Forbidden:
            error_embed = discord.Embed(
                title="❌ Ошибка доступа",
                description="У бота нет прав на отправку сообщений или файлов в этот канал. Пожалуйста, проверьте права бота в настройках канала (необходимо право 'Отправлять сообщения' и 'Прикреплять файлы').",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=error_embed, ephemeral=True)
            return
            
        # Save channel and message ID
        await set_map_message(interaction.guild_id, interaction.channel_id, message.id)
        
        # Reply to the interaction
        success_embed = discord.Embed(
            title="✅ Сообщение создано",
            description="Постоянное сообщение карты было успешно создано в этом канале. Оно будет обновляться автоматически.",
            color=discord.Color.green(),
            timestamp=datetime.now()
        )
        await interaction.followup.send(embed=success_embed, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(SendMapMessage(bot))
