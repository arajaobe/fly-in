
from dataclasses import dataclass

@dataclass
class Connection:
    source: str
    destination: str

    max_link_capacity: int = 1

