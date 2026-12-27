"""DNS records and WHOIS details of a domain. Created by Muhammad Izaz Haider."""


import dns.exception
import dns.resolver
import whois
from rich.align import Align
from rich.box import ROUNDED
from rich.markup import escape
from rich.table import Table

from modules import subdomain_scanner
from modules.report import Section, save_report
from modules.text import clean_text
from modules.utils import RichConsole, domain_of, run

console = RichConsole.get_console()

RECORD_TYPES = ["A", "AAAA", "MX", "TXT", "NS", "SOA", "CNAME", "CAA"]
_ART = r"""
    ██╗███╗   ██╗████████╗███████╗██╗    ██╗ ██████╗ ██████╗ ███╗   ██╗
    ██║████╗  ██║╚══██╔══╝██╔════╝██║    ██║██╔═══██╗██╔══██╗████╗  ██║
    ██║██╔██╗ ██║   ██║   █████╗  ██║ █╗ ██║██║   ██║██████╔╝██╔██╗ ██║
    ╚██╗██║╚██╗██║   ██║   ██╔══╝  ██║███╗██║██║   ██║██╔══██╗██║╚██╗██║
     ╚██╗██║ ╚████║   ██║   ███████╗╚███╔███╔╝╚██████╔╝██║  ██║██║ ╚████║
      ╚═╝╚═╝  ╚═══╝   ╚═╝   ╚══════╝ ╚══╝╚══╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝
    """


def print_banner():
    console.print(Align.center(_ART, style="bold blue"))
    console.print(Align.center("[bold bright_cyan]IntelScan: DNS and WHOIS[/bold bright_cyan]"))


def show_table(title, fields):
    table = Table(title=escape(title), box=ROUNDED, style="cyan", title_style="bold bright_cyan")
    table.add_column("Field", style="bold magenta", justify="right")
    table.add_column("Value", style="green", overflow="fold")
    for name, values in fields.items():
        table.add_row(escape(name), "\n".join(map(escape, values)))
    console.print(table)


def get_dns_records(domain) -> dict[str, list[str]] | None:
    """All common records. None when the name server gives no answer at all."""
    try:
        resolver = dns.resolver.Resolver()
    except dns.exception.DNSException:
        return None
    resolver.lifetime = 5.0
    records, answered = {}, False
    for kind in RECORD_TYPES:
        try:
            records[kind] = [clean_text(record.to_text()) for record in resolver.resolve(domain, kind, search=False)]
            answered = True
        except dns.resolver.NXDOMAIN:
            return {}
        except dns.resolver.NoAnswer:
            answered = True
        except (dns.exception.DNSException, OSError):
            continue
    return records if answered else None


def get_whois_info(domain) -> dict[str, list[str]] | None:
    """The registration details, or None when they cannot be read."""
    try:
        entry = whois.whois(domain)
    except (whois.exceptions.PywhoisError, OSError, ValueError) as error:
        console.print(f"[warning][!] No WHOIS details: {escape(clean_text(error, 200))}[/warning]")
        return None
    fields = {}
    for name, value in entry.items():
        values = value if isinstance(value, (list, tuple, set)) else [value]
        values = list(dict.fromkeys(clean_text(item) for item in values if item))
        if values:
            fields[name.replace("_", " ").title().replace("Dnssec", "DNSSEC")] = values
    return fields or None


def collect(domain) -> int:
    """Look everything up, print it and save a report. Returns the exit code."""
    records = get_dns_records(domain)
    details = get_whois_info(domain)
    sections = []
    for title, fields in (("DNS records", records), ("WHOIS details", details)):
        if fields:
            show_table(f"{title} of {domain}", fields)
            sections.append(Section(title, ["Field", "Value"], [[name, values] for name, values in fields.items()]))
    if records is None:
        console.print("[error][!] The name server did not answer.[/error]")
    elif not records:
        console.print(f"[warning][-] {escape(domain)} has no DNS records.[/warning]")
    if not sections:
        return 1
    path = save_report("dnsscan", domain, "DNS and WHOIS Report", "🧠", sections)
    console.print(f"\n[success][+] Report saved to: {escape(path)}[/success]")
    return 0


def main(arguments):
    print_banner()
    if arguments:
        return collect(domain_of(arguments[0]))
    domain = domain_of(console.input("\n[info]Enter the target domain: [/info]"))
    code = 0
    while True:
        console.print("\n[1] DNS and WHOIS lookup\n[2] Subdomain scan\n[0] Exit")
        choice = console.input("[info]Select an option: [/info]").strip()
        if choice == "1":
            code = collect(domain)
        elif choice == "2":
            code = subdomain_scanner.scan_domain(domain)
        elif choice == "0":
            return code
        else:
            console.print("[error][!] Invalid option.[/error]")


if __name__ == "__main__":
    run(main)
