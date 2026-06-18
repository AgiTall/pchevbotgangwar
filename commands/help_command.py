import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime


class HelpCommand(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="help", description="Показать список всех доступных команд")
    async def help_command(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        is_admin = (
            interaction.user.guild_permissions.administrator
            if interaction.guild
            else False
        )

        embed = discord.Embed(
            title="📖 Список команд бота",
            description="Ниже перечислены все доступные команды системы управления территориями.",
            color=discord.Color.blurple(),
            timestamp=datetime.now(),
        )

        # --- Команды для всех ---
        embed.add_field(
            name="🌐 Общие команды",
            value=(
                "`/help` — показать это меню со списком команд"
            ),
            inline=False,
        )

        # --- Команды для администраторов ---
        admin_commands = (
            "`/create-band` `название` `id` `цвет`\n"
            "┗ Создать новую банду. Цвет задаётся в HEX формате (например `#FF5500`).\n\n"
            "`/delete-band` `id`\n"
            "┗ Удалить банду. Все её территории станут нейтральными.\n\n"
            "`/paint-country` `id_банды` `регион`\n"
            "┗ Назначить банду владельцем выбранного региона. Карта обновится автоматически.\n\n"
            "`/conflict-country` `attack` `defend` `регион`\n"
            "┗ Объявить конфликт за регион. Он закрасится диагональными полосами двух банд.\n\n"
            "`/unpaint-country` `регион`\n"
            "┗ Сделать регион нейтральным. Карта обновится автоматически.\n\n"
            "`/clear-map`\n"
            "┗ Полностью очистить карту — все регионы станут нейтральными.\n\n"
            "`/send-map-message`\n"
            "┗ Опубликовать постоянное сообщение с картой в текущем канале. "
            "Карта в этом сообщении будет обновляться автоматически при изменениях."
        )

        if is_admin:
            embed.add_field(
                name="🔐 Команды администратора",
                value=admin_commands,
                inline=False,
            )
        else:
            embed.add_field(
                name="🔒 Команды администратора",
                value="Эти команды доступны только администраторам сервера.",
                inline=False,
            )

        embed.set_footer(text="Система управления территориями")
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCommand(bot))
