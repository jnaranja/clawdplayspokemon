"""Memory reader for Pokemon Red/Blue game stats."""
import logging
import time
from typing import Dict, Any, Optional
from pyboy import PyBoy


# Pokemon Red/Blue Memory Addresses (US versions)
MEMORY_ADDRESSES = {
    # Player stats
    "badges": 0xD356,           # 1 byte, each bit = one badge
    "party_count": 0xD163,      # Number of Pokemon in party (0-6)
    "money": 0xD347,            # 3 bytes, BCD format

    # Play time
    "play_time_hours": 0xDA41,  # 1 byte (max 255)
    "play_time_minutes": 0xDA43,  # 1 byte (0-59)
    "play_time_seconds": 0xDA44,  # 1 byte (0-59)
    "play_time_frames": 0xDA45,   # 1 byte (0-59)

    # Location
    "current_map": 0xD35E,      # Current map ID
    "player_x": 0xD362,         # Player X position
    "player_y": 0xD361,         # Player Y position

    # Battle/Progress
    "trainer_id": 0xD359,       # 2 bytes
}

# Map ID to location name (key locations)
MAP_NAMES = {
    0: "Pallet Town",
    1: "Viridian City",
    2: "Pewter City",
    3: "Cerulean City",
    4: "Lavender Town",
    5: "Vermilion City",
    6: "Celadon City",
    7: "Fuchsia City",
    8: "Cinnabar Island",
    9: "Indigo Plateau",
    10: "Saffron City",
    12: "Route 1",
    13: "Route 2",
    14: "Route 3",
    15: "Route 4",
    33: "Route 22",
    36: "Viridian Forest",
    37: "Mt. Moon 1F",
    51: "Pokemon Tower 1F",
    59: "S.S. Anne",
    82: "Silph Co. 1F",
    108: "Victory Road 1F",
    # Pokemon Centers
    40: "Viridian Pokemon Center",
    41: "Pewter Pokemon Center",
    45: "Cerulean Pokemon Center",
    # Gyms
    54: "Pewter Gym",
    55: "Cerulean Gym",
    56: "Vermilion Gym",
    57: "Celadon Gym",
    58: "Fuchsia Gym",
    134: "Saffron Gym",
    135: "Cinnabar Gym",
    # Indoors/Houses
    39: "Player's House 2F",
    38: "Player's House 1F",
    # Add more as needed
}

# Badge names in order (bit 0 = Boulder, bit 7 = Earth)
BADGE_NAMES = [
    "Boulder Badge",    # Brock - Pewter
    "Cascade Badge",    # Misty - Cerulean
    "Thunder Badge",    # Lt. Surge - Vermilion
    "Rainbow Badge",    # Erika - Celadon
    "Soul Badge",       # Koga - Fuchsia
    "Marsh Badge",      # Sabrina - Saffron
    "Volcano Badge",    # Blaine - Cinnabar
    "Earth Badge",      # Giovanni - Viridian
]


class MemoryReader:
    """Reads game stats directly from emulator memory."""

    def __init__(self, pyboy: PyBoy):
        self.pyboy = pyboy
        self._blackout_count = 0  # Track deaths/blackouts manually
        self._last_map = None
        self._session_start_time = time.time()  # Track real-world session time

    def read_byte(self, address: int) -> int:
        """Read a single byte from memory."""
        try:
            value = self.pyboy.memory[address]
            # Handle if memory returns an object instead of int
            if hasattr(value, '__int__'):
                return int(value)
            return value
        except Exception as e:
            logging.warning(f"Failed to read memory at 0x{address:04X}: {e}")
            return 0

    def debug_memory(self) -> Dict[str, Any]:
        """Debug method to check raw memory values."""
        debug_info = {
            "memory_type": str(type(self.pyboy.memory)),
        }
        # Try reading key addresses
        for name, addr in MEMORY_ADDRESSES.items():
            try:
                raw_value = self.pyboy.memory[addr]
                debug_info[f"{name}_raw"] = f"0x{addr:04X} = {raw_value} (type: {type(raw_value).__name__})"
            except Exception as e:
                debug_info[f"{name}_raw"] = f"0x{addr:04X} = ERROR: {e}"
        return debug_info

    def read_word(self, address: int) -> int:
        """Read a 2-byte word from memory (little-endian)."""
        low = self.read_byte(address)
        high = self.read_byte(address + 1)
        return (high << 8) | low

    def get_badge_count(self) -> int:
        """Get the number of badges earned."""
        badges_byte = self.read_byte(MEMORY_ADDRESSES["badges"])
        return bin(badges_byte).count('1')

    def get_badges_list(self) -> list:
        """Get list of earned badge names."""
        badges_byte = self.read_byte(MEMORY_ADDRESSES["badges"])
        earned = []
        for i, name in enumerate(BADGE_NAMES):
            if badges_byte & (1 << i):
                earned.append(name)
        return earned

    def get_party_count(self) -> int:
        """Get number of Pokemon in party."""
        return self.read_byte(MEMORY_ADDRESSES["party_count"])

    def get_play_time(self) -> Dict[str, int]:
        """Get in-game play time as dict with hours, minutes, seconds."""
        return {
            "hours": self.read_byte(MEMORY_ADDRESSES["play_time_hours"]),
            "minutes": self.read_byte(MEMORY_ADDRESSES["play_time_minutes"]),
            "seconds": self.read_byte(MEMORY_ADDRESSES["play_time_seconds"]),
        }

    def get_play_time_formatted(self) -> str:
        """Get in-game play time as formatted string HH:MM."""
        play_time = self.get_play_time()
        return f"{play_time['hours']:02d}:{play_time['minutes']:02d}"

    def get_session_time(self) -> Dict[str, int]:
        """Get real-world session time (time since agent started)."""
        elapsed = time.time() - self._session_start_time
        hours = int(elapsed // 3600)
        minutes = int((elapsed % 3600) // 60)
        seconds = int(elapsed % 60)
        return {
            "hours": hours,
            "minutes": minutes,
            "seconds": seconds,
            "total_seconds": int(elapsed),
        }

    def get_session_time_formatted(self) -> str:
        """Get session time as formatted string HH:MM."""
        session = self.get_session_time()
        return f"{session['hours']:02d}:{session['minutes']:02d}"

    def get_money(self) -> int:
        """Get player's money (BCD format conversion)."""
        # Money is stored in BCD format across 3 bytes
        byte1 = self.read_byte(MEMORY_ADDRESSES["money"])
        byte2 = self.read_byte(MEMORY_ADDRESSES["money"] + 1)
        byte3 = self.read_byte(MEMORY_ADDRESSES["money"] + 2)

        # Convert BCD to decimal
        def bcd_to_int(bcd):
            return ((bcd >> 4) * 10) + (bcd & 0x0F)

        return (bcd_to_int(byte1) * 10000 +
                bcd_to_int(byte2) * 100 +
                bcd_to_int(byte3))

    def get_current_location(self) -> Dict[str, Any]:
        """Get current map location info."""
        map_id = self.read_byte(MEMORY_ADDRESSES["current_map"])
        return {
            "map_id": map_id,
            "name": MAP_NAMES.get(map_id, f"Unknown ({map_id})"),
            "x": self.read_byte(MEMORY_ADDRESSES["player_x"]),
            "y": self.read_byte(MEMORY_ADDRESSES["player_y"]),
        }

    def increment_blackout(self):
        """Call this when a blackout/death is detected."""
        self._blackout_count += 1

    def get_blackout_count(self) -> int:
        """Get the number of blackouts/deaths."""
        return self._blackout_count

    def calculate_progress(self) -> int:
        """
        Calculate rough game progress percentage.
        Based on badges (main story milestones).
        """
        badges = self.get_badge_count()
        # 8 badges = ~80% of main story, then Elite Four for remaining 20%
        badge_progress = (badges / 8) * 80
        return min(int(badge_progress), 100)

    def get_progress_description(self) -> str:
        """Get a text description of current progress."""
        badges = self.get_badge_count()
        location = self.get_current_location()

        if badges == 0:
            return f"Starting out in {location['name']}..."
        elif badges < 3:
            return f"Early game - {badges} badge(s)"
        elif badges < 6:
            return f"Mid game - {badges} badge(s)"
        elif badges < 8:
            return f"Late game - {badges} badge(s)"
        else:
            return "Ready for the Pokemon League!"

    def get_all_stats(self) -> Dict[str, Any]:
        """Get all game stats as a dictionary."""
        return {
            "badges": self.get_badge_count(),
            "badges_total": 8,
            "badges_list": self.get_badges_list(),
            "pokemon": self.get_party_count(),
            "time": self.get_session_time_formatted(),  # Real-world session time
            "time_detailed": self.get_session_time(),
            "game_time": self.get_play_time_formatted(),  # In-game time from memory
            "game_time_detailed": self.get_play_time(),
            "money": self.get_money(),
            "deaths": self.get_blackout_count(),
            "progress": self.calculate_progress(),
            "progress_description": self.get_progress_description(),
            "location": self.get_current_location(),
        }
