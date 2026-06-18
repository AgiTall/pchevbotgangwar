from dataclasses import dataclass
from typing import Optional

@dataclass
class Region:
    guild_id: int
    region_id: str
    owner_band_id: Optional[str]
    conflict_attacker_id: Optional[str] = None
    conflict_defender_id: Optional[str] = None
