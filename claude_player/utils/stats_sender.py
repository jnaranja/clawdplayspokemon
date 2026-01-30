import json
import logging
import os
import uuid
from datetime import datetime
from typing import Optional, Literal, Dict, Any
from dotenv import load_dotenv
from claude_player.config.config_class import ConfigClass

load_dotenv()

LogType = Literal["action", "thought", "observation", "system"]

# Default key for game stats (separate from logs)
STATS_KEY = "claude_player:stats"

class StatsSender:
    """Utility class for sending stats/logs to Redis."""

    def __init__(self, config: ConfigClass):
        self.config = config
        self.redis_config = config.REDIS_LOGS
        self.enabled = self.redis_config.get("ENABLED", False)
        self.redis_client = None

        if self.enabled:
            self._connect()

    def _connect(self):
        """Connect to Redis."""
        try:
            import redis
            import ssl

            # Check for REDIS_URL environment variable first
            redis_url = os.environ.get("REDIS_URL")

            if redis_url:
                # For rediss:// URLs (SSL), we need to handle certificate verification
                if redis_url.startswith("rediss://"):
                    self.redis_client = redis.from_url(
                        redis_url,
                        decode_responses=True,
                        ssl_cert_reqs=None
                    )
                else:
                    self.redis_client = redis.from_url(redis_url, decode_responses=True)
                logging.info("Connected to Redis using REDIS_URL")
            else:
                self.redis_client = redis.Redis(
                    host=self.redis_config.get("HOST", "localhost"),
                    port=self.redis_config.get("PORT", 6379),
                    db=self.redis_config.get("DB", 0),
                    password=self.redis_config.get("PASSWORD") or None,
                    decode_responses=True
                )
                logging.info("Connected to Redis using config")

            # Test connection
            self.redis_client.ping()
            logging.info("Redis connection verified")
        except ImportError:
            logging.warning("redis package not installed. Run: pip install redis")
            self.enabled = False
        except Exception as e:
            logging.warning(f"Failed to connect to Redis: {e}")
            self.enabled = False

    def send_log(
        self,
        message: str,
        log_type: LogType = "system",
        timestamp: Optional[str] = None
    ) -> bool:
        """
        Send a log entry to Redis.

        Args:
            message: The log message to send
            log_type: Type of log entry (action, thought, observation, system)
            timestamp: Optional timestamp, defaults to current time

        Returns:
            True if send was successful, False otherwise
        """
        if not self.enabled or not self.redis_client:
            return False

        log_entry = {
            "id": str(uuid.uuid4()),
            "timestamp": timestamp or datetime.now().isoformat(),
            "type": log_type,
            "message": message
        }

        try:
            key = self.redis_config.get("KEY", "claude_player:logs")
            self.redis_client.lpush(key, json.dumps(log_entry))
            # Keep only last 100 entries
            self.redis_client.ltrim(key, 0, 99)
            logging.debug(f"Redis log [{log_type}]: {message[:100]}...")
            return True
        except Exception as e:
            logging.warning(f"Failed to send log to Redis: {e}")
            return False

    def send_action(self, message: str) -> bool:
        """Send an action log."""
        return self.send_log(message, "action")

    def send_thought(self, message: str) -> bool:
        """Send a thought log."""
        return self.send_log(message, "thought")

    def send_observation(self, message: str) -> bool:
        """Send an observation log."""
        return self.send_log(message, "observation")

    def send_system(self, message: str) -> bool:
        """Send a system log."""
        return self.send_log(message, "system")

    def send_game_stats(self, stats: Dict[str, Any]) -> bool:
        """
        Send game stats to Redis as a single JSON object.
        This is stored in a separate key for easy frontend polling.

        Args:
            stats: Dictionary containing game stats (badges, pokemon, time, etc.)

        Returns:
            True if send was successful, False otherwise
        """
        if not self.enabled or not self.redis_client:
            return False

        stats_entry = {
            "timestamp": datetime.now().isoformat(),
            **stats
        }

        try:
            stats_key = self.redis_config.get("STATS_KEY", STATS_KEY)
            # Use SET instead of LPUSH - we only want the latest stats
            self.redis_client.set(stats_key, json.dumps(stats_entry))
            logging.debug(f"Redis stats updated: badges={stats.get('badges')}, pokemon={stats.get('pokemon')}")
            return True
        except Exception as e:
            logging.warning(f"Failed to send stats to Redis: {e}")
            return False

    def get_game_stats(self) -> Optional[Dict[str, Any]]:
        """
        Retrieve current game stats from Redis.

        Returns:
            Dictionary of game stats or None if unavailable
        """
        if not self.enabled or not self.redis_client:
            return None

        try:
            stats_key = self.redis_config.get("STATS_KEY", STATS_KEY)
            data = self.redis_client.get(stats_key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logging.warning(f"Failed to get stats from Redis: {e}")
            return None
