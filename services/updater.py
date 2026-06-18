import discord
import io
import logging
from typing import Optional
from services.map_renderer import generate_map
from services.map_message_service import get_map_message

async def update_map_message(bot: discord.Client, guild_id: int, description: str = "Карта обновляется автоматически при изменениях.") -> None:
    """Regenerates the map and updates the existing map message if configured."""
    try:
        msg_data = await get_map_message(guild_id)
        if not msg_data:
            return
        
        channel_id, message_id = msg_data
        channel = bot.get_channel(channel_id)
        if channel is None:
            try:
                channel = await bot.fetch_channel(channel_id)
            except discord.NotFound:
                logging.error(f"Map channel {channel_id} not found.")
                return

        try:
            message = await channel.fetch_message(message_id)
        except discord.NotFound:
            logging.error(f"Map message {message_id} not found in channel {channel_id}.")
            return
            
        map_image_io = await generate_map(guild_id)
        file = discord.File(fp=map_image_io, filename="map.png")
        
        embed = discord.Embed(
            title="🗺️ Актуальная карта территорий",
            description=description,
            color=discord.Color.blurple()
        )
        embed.set_image(url="attachment://map.png")
        
        await message.edit(embed=embed, attachments=[file])
        
    except Exception as e:
        logging.error(f"Error updating map message: {e}")
