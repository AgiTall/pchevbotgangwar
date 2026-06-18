from dataclasses import dataclass

@dataclass
class Band:
    guild_id: int
    id: str
    name: str
    color: str
