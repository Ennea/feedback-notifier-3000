import json
import re
import urllib.request
from time import time
from urllib.error import URLError

from typing import TYPE_CHECKING
from discord import Message, app_commands, Interaction
from discord.ext import commands, tasks

if TYPE_CHECKING:
    from feedback_notifier_3000 import Bot


@app_commands.guild_only()
@app_commands.default_permissions()
class FeedbackSubscriptionCog(commands.GroupCog, name='feedbacksub', description='Commands for managing your feedback subscriptions'):
    _internal_plugin_names: list[str] = []
    _last_feedback_ping: dict[str, float] = {}

    def __init__(self, bot: Bot):
        self._bot = bot

    async def cog_load(self):
        self.refresh_plugin_names.start()

    async def cog_unload(self):
        self.refresh_plugin_names.stop()

    @tasks.loop(hours=1)
    async def refresh_plugin_names(self):
        self._bot.logger.info('Refreshing list of internal plugin names')
        try:
            request = urllib.request.urlopen('https://kamori.goats.dev/Plugin/PluginMaster', timeout=60)
            plugin_master = json.load(request)
            self._internal_plugin_names = []
            for plugin in plugin_master:
                try:
                    self._internal_plugin_names.append(plugin['InternalName'])
                except KeyError:
                    pass
            self._bot.logger.info('Done refreshing, stored %d plugin names', len(self._internal_plugin_names))
        except URLError, json.JSONDecodeError, UnicodeDecodeError:
            self._bot.logger.info('Error while refreshing')

    @commands.Cog.listener()
    async def on_message(self, message: Message):
        # ignore anything that's not from the feedback webhook
        if message.author.id != 892131146400411649:
            return

        if len(message.embeds) == 0:
            return

        embed_title = message.embeds[0].title
        if embed_title is None:
            return

        match = re.match(r'Feedback for (.+)', embed_title)
        if match is None:
            return
        plugin_internal_name: str = match.group(1)

        subscribed_snowflakes = self._bot.database.get_feedback_subscriptions_for_plugin_name(plugin_internal_name)
        if len(subscribed_snowflakes) == 0:
            return

        # 15 minute cooldown
        t = time()
        if plugin_internal_name in self._last_feedback_ping and t - self._last_feedback_ping[plugin_internal_name] < 900:
            return
        self._last_feedback_ping[plugin_internal_name] = t

        # send ping message
        await message.channel.send(f'Got feedback for {plugin_internal_name}. Pinging: ' + ' '.join(map(lambda s: f'<@{s}>', subscribed_snowflakes)))

    @app_commands.command(description='Add a feedback subscription')
    async def add(self, interaction: Interaction, plugin_internal_name: str):
        await interaction.response.defer(thinking=True, ephemeral=True)
        if plugin_internal_name not in self._internal_plugin_names:
            await interaction.edit_original_response(content="Unknown plugin name. If this plugin is new, try again later, the list of known names is refreshed every hour. Otherwise, double check your spelling and make sure it's the internal plugin name you're using.")
        else:
            added_subscription = self._bot.database.add_feedback_subscription(interaction.user.id, plugin_internal_name)
            if added_subscription:
                await interaction.edit_original_response(content=f'Successfully subscribed to feedback for "{plugin_internal_name}".')
            else:
                await interaction.edit_original_response(content=f'You either already have a subscription for "{plugin_internal_name}", or an error has occurred.')

    @app_commands.command(description='Remove a feedback subscription')
    async def remove(self, interaction: Interaction, plugin_internal_name: str):
        await interaction.response.defer(thinking=True, ephemeral=True)
        removed_subscription = self._bot.database.remove_feedback_subscription(interaction.user.id, plugin_internal_name)
        if removed_subscription:
            await interaction.edit_original_response(content=f'Successfully removed from feedback for "{plugin_internal_name}".')
        else:
            await interaction.edit_original_response(content=f'You either did not have a subscription for "{plugin_internal_name}", or an error has occurred.')

    @app_commands.command(description='Show your active feedback subscriptions')
    async def list(self, interaction: Interaction):
        await interaction.response.defer(thinking=True, ephemeral=True)
        subscriptions = self._bot.database.get_feedback_subscriptions_for_snowflake(interaction.user.id)
        self._bot.logger.info(subscriptions)
        if len(subscriptions) == 0:
            await interaction.edit_original_response(content='You do not currently have any subscriptions.')
        else:
            await interaction.edit_original_response(
                content='You are currently subscribed to feedback messages for the following plugins:\n' +
                '\n'.join(map(lambda s: '* ' + s, subscriptions))
            )
