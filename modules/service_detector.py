"""Read the greeting text that services send when you connect."""

import asyncio
import socket

from colorama import Fore, Style, init

from modules import banners
from modules.port_scanner import run_scan
from modules.ports import parse_ports
from modules.report import Section, Tag, save_report
from modules.targets import parse_target
from modules.utils import run

init(autoreset=True)

COMMON_PORTS = [21, 22, 23, 25, 53, 80, 110, 135, 139, 143, 443, 445, 993, 1433, 3306, 3389, 5900, 8080, 8443]
SPEEDS = {"1": 50, "2": 200, "3": 500}


async def scan(host, ports, concurrency=200):
    return await run_scan(host, ports, concurrency)


def print_and_save(host, services):
    if not services:
        print(f"\n{Fore.YELLOW}[-] No open services were found on these ports.")
        return
    print(f"\n{Fore.GREEN}{Style.BRIGHT}✅ Found {len(services)} open service(s) on {host}.\n")
    print(f"{Style.BRIGHT}{'PORT':<10}{'STATUS':<10}SERVICE / BANNER")
    for port, banner in services:
        print(f"{Fore.GREEN}{port:<10}{'OPEN':<10}{Fore.YELLOW}{banner or 'Open, but it sends no greeting'}")
    path = save_report("servicedetect", host, "Service Detection Report", "🔍", [
        Section("Services", ["Port", "Status", "Service / banner"],
                [[port, Tag("OPEN", "green"), banner or "Open, but it sends no greeting"] for port, banner in services])],
        facts=[f"Services found: {len(services)}"], accent="purple")
    print(f"\n{Fore.CYAN}[+] Report saved to: {path}")


def main(arguments):
    banners.show("service_detector")
    ports, concurrency = COMMON_PORTS, SPEEDS["2"]
    host = parse_target(arguments[0] if arguments else input(f"{Fore.CYAN}Enter the target IP or domain: {Style.RESET_ALL}")).host
    if not arguments:
        try:
            ports = parse_ports(input(f"{Fore.CYAN}Ports to check (for example 21,22,80-1024): {Style.RESET_ALL}"))
        except ValueError as error:
            print(f"{Fore.RED}[!] {error}")
            return 1
        print("\n[1] Normal (50 at once)\n[2] Fast (200 at once)\n[3] Insane (500 at once)")
        concurrency = SPEEDS.get(input(f"{Fore.CYAN}Select an option [2]: {Style.RESET_ALL}").strip(), 200)
    try:
        address = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)[0][4][0]
    except (socket.gaierror, UnicodeError):
        print(f"{Fore.RED}[!] Could not find the address of {host}.")
        return 1
    print(f"{Fore.CYAN}[*] Checking {len(ports)} port(s) on {host} ({address})")
    print_and_save(host, asyncio.run(scan(address, ports, concurrency)))
    return 0


if __name__ == "__main__":
    run(main)
