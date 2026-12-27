"""The 100 most common TCP ports.

The list is NmapTop100 from ProjectDiscovery naabu (pkg/runner/ports.go),
MIT License, Copyright (c) 2021 ProjectDiscovery, Inc. It follows the port
statistics of nmap.
"""

_RANGES = (
    "7,9,13,21-23,25-26,37,53,79-81,88,106,110-111,113,119,135,139,143-144,179,199,389,427,443-445,465,513-515,"
    "543-544,548,554,587,631,646,873,990,993,995,1025-1029,1110,1433,1720,1723,1755,1900,2000-2001,2049,2121,2717,"
    "3000,3128,3306,3389,3986,4899,5000,5009,5051,5060,5101,5190,5357,5432,5631,5666,5800,5900,6000-6001,6646,7070,"
    "8000,8008-8009,8080-8081,8443,8888,9100,9999-10000,32768,49152-49157")


def parse_ports(text: str) -> list[int]:
    """Turn `21,22,80-90` into numbers. Raises ValueError."""
    ports = set()
    for part in filter(None, (part.strip() for part in text.split(","))):
        first, _, last = part.partition("-")
        try:
            start, end = int(first), int(last or first)
        except ValueError:
            raise ValueError(f"“{part}” is not a port or a range") from None
        if not 1 <= start <= end <= 65535:
            raise ValueError(f"“{part}” is outside 1-65535")
        ports.update(range(start, end + 1))
    if not ports:
        raise ValueError("No ports given")
    return sorted(ports)


TOP_100 = parse_ports(_RANGES)
