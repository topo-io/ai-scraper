from pathlib import Path
from typing import List


async def load_domains(path: Path, limit: int) -> List[str]:
    domains: list[str] = []
    index = 0
    with path.open() as file:
        for line in file:
            domain = line.strip()
            if not domain:
                continue
            domains.append(domain)
            index += 1
            if index >= limit:
                break

    return domains
