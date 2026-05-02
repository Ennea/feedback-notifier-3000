#!/usr/bin/env python3

import json
import logging
import sys
from pathlib import Path
from typing import TypedDict, NotRequired, cast

import discord
from discord.ext import commands

from database import Database
from feedback_subscription import FeedbackSubscriptionCog


BOT_NAME = 'feedback_notifier_3000'
FILE_PATH = Path(__file__).parent


class BotConfig(TypedDict):
    log_level: str
    token: NotRequired[str]


class Bot(commands.Bot):
    config: BotConfig = {
        'log_level': 'INFO'
    }

    def __init__(self):
        intents = discord.Intents.none()
        intents.guild_messages = True
        intents.message_content = True

        # we need a command prefix, despite not having any prefix commands
        super().__init__(command_prefix='!', help_command=None, intents=intents)

        # set up logging
        self.logger = logging.getLogger(BOT_NAME)
        self.logger.setLevel(logging.INFO)

        self.logger_discordpy = logging.getLogger('discord')
        self.logger_discordpy.setLevel(logging.INFO)

        handler = logging.FileHandler(filename=(FILE_PATH / f'{BOT_NAME}.log'), encoding='utf-8', mode='w')
        handler.setFormatter(logging.Formatter('%(asctime)s:%(levelname)s:%(name)s: %(message)s'))

        self.logger.addHandler(handler)
        self.logger_discordpy.addHandler(handler)

        # database
        self.database = Database(self, FILE_PATH)

        # load config
        self.load_config()

        # check for required config parameters
        if 'token' not in self.config:
            self.logger.critical('no token provided')
            sys.exit(1)

        # start the bot
        self.run(self.config['token'])

    async def setup_hook(self):
        self.logger.info('initializing bot')

        # update log levels from config
        self.logger.setLevel(getattr(logging, self.config['log_level'], logging.INFO))
        self.logger_discordpy.setLevel(getattr(logging, self.config['log_level'], logging.INFO))

        # add cog
        await self.add_cog(FeedbackSubscriptionCog(self))

        # sync commands to discord
        await self.tree.sync()

    def load_config(self):
        try:
            with (FILE_PATH / 'config.json').open('r') as fp:
                try:
                    # merge default config with loaded config.json
                    self.config = cast(BotConfig, { **self.config, **json.load(fp) })
                except json.decoder.JSONDecodeError as e:
                    self.logger.error(e)
        except FileNotFoundError:
            self.logger.critical('config.json not found')
            sys.exit(1)


if __name__ == '__main__':
    Bot()
