import atexit
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from feedback_notifier_3000 import Bot


class Database:
    def __init__(self, bot: Bot, basepath: Path):
        self._bot = bot
        self._basepath = basepath
        self._try_create_db()

        self._bot.logger.info('Connecting to database')
        self._con = sqlite3.connect(self._get_db_path())
        atexit.register(self._cleanup)

    def _cleanup(self):
        if self._con:
            self._bot.logger.info('Closing database')
            self._con.close()

    def _get_db_path(self):
        return self._basepath / 'db.sqlite3'

    def _try_create_db(self):
        database_path = self._get_db_path()
        if database_path.exists():
            self._bot.logger.info('Database at path "%s" exists', database_path)
            return

        self._bot.logger.info('Creating new database at path "%s"', database_path)
        database_path.parent.mkdir(parents=True, exist_ok=True)

        con = sqlite3.connect(database_path)
        try:
            with con:
                cur = con.cursor()
                cur.execute('''
                    CREATE TABLE feedback_subscriptions (
                        snowflake INTEGER,
                        plugin_name TEXT,
                        UNIQUE(snowflake, plugin_name)
                    )
                ''')
                cur.close()
        except Exception as e:
            self._bot.logger.error('Database error: %s', e)
        finally:
            con.close()

    def add_feedback_subscription(self, snowflake: int, plugin_name: str) -> bool:
        try:
            with self._con as con:
                cur = con.cursor()
                try:
                    cur.execute('INSERT INTO feedback_subscriptions VALUES (?, ?)', (snowflake, plugin_name))
                    return True
                except sqlite3.IntegrityError:
                    return False
                finally:
                    cur.close()
        except Exception as e:
            self._bot.logger.error('Database error: %s', e)
            return False

    def remove_feedback_subscription(self, snowflake: int, plugin_name: str) -> bool:
        try:
            with self._con as con:
                cur = con.cursor()
                query = cur.execute('DELETE FROM feedback_subscriptions WHERE snowflake = ? AND plugin_name = ?', (snowflake, plugin_name))
                cur.close()
                return query.rowcount > 0
        except Exception as e:
            self._bot.logger.error('Database error: %s', e)
            return False

    def get_feedback_subscriptions_for_snowflake(self, snowflake: int) -> list[str]:
        try:
            with self._con as con:
                cur = con.cursor()
                query = cur.execute('SELECT plugin_name FROM feedback_subscriptions WHERE snowflake = ?', (snowflake,))
                plugin_names = list(map(lambda row: row[0], query.fetchall()))
                cur.close()
                return plugin_names
        except Exception as e:
            self._bot.logger.error('Database error: %s', e)
            return []

    def get_feedback_subscriptions_for_plugin_name(self, plugin_name: str) -> list[int]:
        try:
            with self._con as con:
                cur = con.cursor()
                query = cur.execute('SELECT snowflake FROM feedback_subscriptions WHERE plugin_name = ?', (plugin_name,))
                snowflakes = list(map(lambda row: row[0], query.fetchall()))
                cur.close()
                return snowflakes
        except Exception as e:
            self._bot.logger.error('Database error: %s', e)
            return []
