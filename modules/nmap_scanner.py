"""Run nmap and make a report of what it finds."""

import shutil
from dataclasses import dataclass

import nmap
from colorama import Fore, Style, init

from modules import banners
from modules.report import Section, Tag, save_report
from modules.targets import parse_target
from modules.text import clean_text
from modules.utils import run

init(autoreset=True)


@dataclass(frozen=True)
class Mode:
    label: str
    arguments: str


MODES = {
    "fast": Mode("Quick scan (100 common ports)", "-F"),
    "intense": Mode("Intense scan (all ports, versions, operating system; needs root)", "-p- -sV -O"),
    "udp": Mode("UDP scan (20 common UDP ports, slow; needs root)", "-sU --top-ports 20"),
    "vuln": Mode("Vulnerability scripts (noisy, only where that is allowed)", "-sV --script vuln"),
}


def print_and_save(target, mode, scan):
    sections = []
    for host in scan.all_hosts():
        details = scan[host]
        name, state = clean_text(details.hostname()), clean_text(details.state())
        print(f"{Style.BRIGHT}Host: {Fore.CYAN}{host} {f'({name})' if name else ''}{Style.RESET_ALL}  State: {state}")
        note = f"State: {state}"
        if details.get("osmatch"):
            guess = details["osmatch"][0]
            note += f". Operating system: probably {clean_text(guess['name'])} ({guess['accuracy']}%)"
            print(note)
        rows = []
        print(f"{Style.BRIGHT}{'PORT':<12}{'STATE':<12}{'SERVICE':<20}VERSION")
        for protocol in details.all_protocols():
            for port, info in sorted(details[protocol].items()):
                version = clean_text(f"{info.get('product', '')} {info.get('version', '')}")
                service = clean_text(info.get("name", ""))
                print(f"{Fore.GREEN}{f'{port}/{protocol}':<12}{info['state']:<12}{service:<20}{Fore.YELLOW}{version}")
                colour = {"open": "green", "filtered": "yellow"}.get(info["state"], "red")
                rows.append([f"{port}/{protocol}", Tag(info["state"].upper(), colour), service, version or "-"])
        sections.append(Section(f"{host} {f'({name})' if name else ''}", ["Port", "State", "Service", "Version"], rows,
                                note=note if rows else f"{note}. No open ports in this scan."))
    path = save_report("nmapscan", target, "Nmap Scan Report", "🕸️", sections, facts=[mode.label, f"nmap {mode.arguments}"], accent="red")
    print(f"\n{Fore.CYAN}[+] Report saved to: {path}")


def main(arguments):
    banners.show("nmap_scanner")
    mode = MODES["fast"]
    target = parse_target(arguments[0] if arguments else input(f"{Fore.CYAN}Enter the target IP or domain: {Style.RESET_ALL}")).host
    if len(arguments) > 1:
        mode = MODES.get(arguments[1])
    elif not arguments:
        for number, choice in enumerate(MODES.values(), 1):
            print(f"[{number}] {choice.label}")
        picked = input(f"{Fore.CYAN}Select an option [1]: {Style.RESET_ALL}").strip() or "1"
        mode = dict(zip("1234", MODES.values(), strict=True)).get(picked)
    if mode is None:
        print(f"{Fore.RED}[!] Unknown scan type. Use one of: {', '.join(MODES)}")
        return 1
    if shutil.which("nmap") is None:
        print(f"{Fore.RED}[!] nmap is not installed. Get it with: sudo apt install nmap, or from https://nmap.org/download.html")
        return 1

    options = mode.arguments + (" -6" if ":" in target else "")
    print(f"{Fore.CYAN}[*] Running: nmap {options} {target}\n{Fore.YELLOW}[i] This can take several minutes.")
    scanner = nmap.PortScanner()
    try:
        scanner.scan(hosts=target, arguments=options)
    except nmap.PortScannerError as error:
        print(f"{Fore.RED}[!] nmap stopped: {clean_text(error)}")
        return 1
    if not scanner.all_hosts():
        print(f"{Fore.YELLOW}[-] {target} did not answer. It may be down, or it may block nmap.")
        return 1
    print_and_save(target, mode, scanner)
    return 0


if __name__ == "__main__":
    run(main)
