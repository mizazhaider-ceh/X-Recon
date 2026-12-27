"""Find open TCP ports with ordinary connections."""

import asyncio
import socket

from colorama import Fore
from rich.markup import escape
from tqdm.asyncio import tqdm_asyncio

from modules.ports import TOP_100, parse_ports
from modules.report import Section, Tag, save_report
from modules.targets import parse_target
from modules.text import clean_text
from modules.utils import RichConsole, run

console = RichConsole.get_console()

PROFILES = {"1": TOP_100, "2": range(1, 65536)}
SPEEDS = {"1": 100, "2": 500, "3": 2000}


async def scan_port(host, port, semaphore):
    """Returns (port, is it open, banner)."""
    async with semaphore:
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=1.5)
        except (TimeoutError, OSError):
            return port, False, ""
        try:
            banner = await asyncio.wait_for(reader.read(1024), timeout=1.0)
        except (TimeoutError, OSError):
            banner = b""
        finally:
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), timeout=1.0)
            except (TimeoutError, OSError):
                pass
        return port, True, clean_text(banner.decode(errors="ignore"), 300)


async def run_scan(host, ports, concurrency=500):
    """All open ports, as sorted (port, banner) pairs."""
    semaphore = asyncio.Semaphore(concurrency)
    tasks = [scan_port(host, port, semaphore) for port in ports]
    found = []
    for task in tqdm_asyncio.as_completed(tasks, desc=f"{Fore.CYAN}Scanning ports", unit="port"):
        port, is_open, banner = await task
        if is_open:
            found.append((port, banner))
    return sorted(found)


def print_and_save(host, address, open_ports):
    if not open_ports:
        console.print(f"\n[warning][-] No open ports found on {escape(host)}.[/warning]")
        return
    console.print(f"\n[success]✅ Found {len(open_ports)} open port(s) on {escape(host)}.[/success]\n")
    console.print(f"[highlight]{'PORT':<10}{'STATUS':<10}BANNER[/highlight]")
    for port, banner in open_ports:
        console.print(f"[green]{port:<10}{'OPEN':<10}[/green][yellow]{escape(banner or 'No banner')}[/yellow]")
    path = save_report("portscan", host, "Port Scan Report", "🚀", [
        Section("Open ports", ["Port", "Status", "Banner"],
                [[port, Tag("OPEN", "green"), banner or "No banner"] for port, banner in open_ports])],
        facts=[f"Address: {address}", f"Open: {len(open_ports)}"])
    console.print(f"\n[info][+] Report saved to: {escape(path)}[/info]")


def main(arguments):
    RichConsole.print_banner("Async Port Scanner")
    ports, concurrency = TOP_100, SPEEDS["2"]
    text = arguments[0] if arguments else console.input("[info]Enter target IP or domain: [/info]")
    host = parse_target(text).host
    try:
        address = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)[0][4][0]
    except (socket.gaierror, UnicodeError):
        console.print(f"[error][!] Could not find the address of {escape(host)}.[/error]")
        return 1
    console.print(f"[success][i] {escape(host)} is at {address}[/success]")

    if not arguments:
        console.print("\n1. The 100 most common ports\n2. All ports (1-65535)\n3. Your own range")
        choice = console.input("[info]Select profile [1]: [/info]").strip() or "1"
        try:
            ports = PROFILES[choice] if choice != "3" else parse_ports(console.input("[info]Ports (for example 22,80-90): [/info]"))
        except (KeyError, ValueError) as error:
            console.print(f"[error][!] Invalid choice: {escape(str(error))}[/error]")
            return 1
        console.print("\n1. Safe (100 at once)\n2. Fast (500 at once)\n3. Aggressive (2000 at once)")
        concurrency = SPEEDS.get(console.input("[info]Select speed [2]: [/info]").strip(), 500)

    console.print(f"[info][*] Checking {len(ports)} ports, {concurrency} at once[/info]")
    print_and_save(host, address, asyncio.run(run_scan(address, ports, concurrency)))
    return 0


if __name__ == "__main__":
    run(main)
