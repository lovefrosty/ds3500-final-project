"""Response cache (adapted from MP3's MovieCache).

The first time someone asks a question, the API works out the answer and
saves it here. If someone asks the same question again before it expires,
the API returns the saved answer without touching the database.

How to use it in an endpoint (see api/routers/series.py for a full example):

    key = cache.make_key("explorer", {"keys": keys, "start_year": start_year})
    saved = cache.get(key)
    if saved is not None:
        return saved
    ...work out the response...
    cache.set(key, response)
    return response

Two ways an answer leaves the cache:
- It EXPIRES after ttl_seconds (config.yaml). Price data never changes while
  the app runs, so expiring is all the price endpoints need.
- It is INVALIDATED when the data behind it changes. Saved profiles can
  change, so Part 2 calls cache.invalidate("profiles") after saving one.
"""
import json
import logging

import fakeredis

logger = logging.getLogger(__name__)


class ResponseCache:
    def __init__(self, ttl_seconds=600):
        # A pretend Redis server that lives in memory (same as MP3)
        self.client = fakeredis.FakeRedis(decode_responses=True)
        self.ttl_seconds = ttl_seconds

    def make_key(self, prefix, params):
        """Build a key from the endpoint name and every parameter that changes the answer.

        make_key("prices", {"series": "rent", "start_year": 2000})
        -> "prices:series=rent&start_year=2000"

        Parameters are sorted by name, and lists are sorted too, so
        ["rent", "gasoline"] and ["gasoline", "rent"] give the same key.
        """
        parts = []
        for name in sorted(params):
            value = params[name]
            if isinstance(value, list):
                value = ",".join(sorted(str(item) for item in value))
            parts.append(f"{name}={value}")
        return prefix + ":" + "&".join(parts)

    def get(self, key):
        """Return the saved response, or None if there isn't one."""
        saved_text = self.client.get(key)
        if saved_text is None:
            logger.debug(f"Cache MISS: {key}")
            return None
        logger.debug(f"Cache HIT: {key}")
        return json.loads(saved_text)

    def set(self, key, response, ttl_seconds=None):
        """Save a response (a dictionary or list) until it expires."""
        if ttl_seconds is None:
            ttl_seconds = self.ttl_seconds
        # Redis stores text, so turn the response into JSON text first
        self.client.set(key, json.dumps(response), ex=ttl_seconds)

    def invalidate(self, prefix):
        """Delete every saved response whose key starts with 'prefix:'."""
        deleted = 0
        for key in self.client.scan_iter(match=f"{prefix}:*"):
            self.client.delete(key)
            deleted += 1
        logger.debug(f"Invalidated {deleted} cached responses for '{prefix}'")

    def clear(self):
        """Delete everything (used by the tests)."""
        self.client.flushdb()
