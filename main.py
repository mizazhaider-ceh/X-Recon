#!/usr/bin/env python3
"""X-Recon: main menu and command line. Created by Muhammad Izaz Haider."""

import argparse
import os
import re
import subprocess
import sys

from server import VERSION, doctor

_problems = [problem for problem in doctor.check() if problem.fatal]
if _problems and __name__ == "__main__" and "doctor" not in sys.argv[1:]:
    doctor.report(_problems)
    sys.exit(1)

try:
    from colorama import Fore, Style, init
    init(autoreset=True)
except ImportError:   # only reachable for "main.py doctor"
    class _NoColour:
        def __getattr__(self, name):
            return ""
    Fore = Style = _NoColour()

# Only plain module filenames from modules/ may be launched
_SAFE_MODULE = re.compile(r"[A-Za-z0-9_]+\.py")
ROOT = os.path.dirname(os.path.abspath(__file__))

def print_banner():
    """Display the X-Recon banner"""
    banner = f"""{Fore.CYAN}{Style.BRIGHT}

   ██╗  ██╗       ██████╗ ███████╗ ██████╗ ██████╗ ███╗   ██╗
   ╚██╗██╔╝       ██╔══██╗██╔════╝██╔════╝██╔═══██╗████╗  ██║
    ╚███╔╝  █████╗██████╔╝█████╗  ██║     ██║   ██║██╔██╗ ██║
    ██╔██╗  ╚════╝██╔══██╗██╔══╝  ██║     ██║   ██║██║╚██╗██║
   ██╔╝ ██╗       ██║  ██║███████╗╚██████╗╚██████╔╝██║ ╚████║   {Fore.GREEN}v{VERSION}{Fore.CYAN}
   ╚═╝  ╚═╝       ╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═══╝

            {Fore.YELLOW}>> Advanced Reconnaissance & Security Toolkit <<{Fore.CYAN}

                  {Fore.MAGENTA}⚡ Elite Cybersecurity Toolkit ⚡{Fore.CYAN}

               {Fore.WHITE}Built by {Fore.YELLOW}MIHx0 {Fore.WHITE}({Fore.GREEN}Muhammad Izaz Haider{Fore.WHITE}){Fore.CYAN}
                     {Fore.WHITE}Powered by {Fore.MAGENTA}The PenTrix{Fore.CYAN}

 {Fore.GREEN}🇵🇰 → 🇧🇪  {Fore.WHITE}DevSecOps Engineer | Penetration Tester | AI Security{Fore.CYAN}

{Style.RESET_ALL}"""
    print(banner)

def print_menu():
    """Display the main menu"""
    menu = f"""

{Fore.CYAN}═══════════════════════════════════════════════════════════════════════════════
                         X-RECON COMMAND CENTER
═══════════════════════════════════════════════════════════════════════════════{Style.RESET_ALL}

{Fore.YELLOW}─────────────────────────────────────────────────────────────────────────────
  PHASE 1: RECONNAISSANCE & ENUMERATION
─────────────────────────────────────────────────────────────────────────────{Style.RESET_ALL}

  {Fore.GREEN}[1]{Style.RESET_ALL}  Domain Intelligence      │  {Fore.GREEN}[5]{Style.RESET_ALL}  Advanced Port Scanner
      WHOIS & DNS Analysis         │      Nmap Deep Scan

  {Fore.GREEN}[2]{Style.RESET_ALL}  Subdomain Scanner        │  {Fore.GREEN}[6]{Style.RESET_ALL}  Service Detector
      Find Hidden Subdomains       │      Banner Grabbing & Versions

  {Fore.GREEN}[3]{Style.RESET_ALL}  Email Harvester          │  {Fore.GREEN}[7]{Style.RESET_ALL}  Directory Scanner
      OSINT Email Discovery        │      Web Path Fuzzing

  {Fore.GREEN}[4]{Style.RESET_ALL}  Async Port Scanner       │  {Fore.GREEN}[8]{Style.RESET_ALL}  CVE Lookup
      Fast TCP Connect Scan        │      Vulnerability Database

  {Fore.GREEN}[9]{Style.RESET_ALL}  Password Generator
      Custom Wordlist Creation

{Fore.YELLOW}─────────────────────────────────────────────────────────────────────────────
  PHASE 2: AI & WEB INTERFACE
─────────────────────────────────────────────────────────────────────────────{Style.RESET_ALL}

  {Fore.GREEN}[10]{Style.RESET_ALL} AI Cyber-Assistant       │  {Fore.GREEN}[WEB]{Style.RESET_ALL} Web Dashboard
      Your choice of AI provider   │      Modern Visual Interface

  {Fore.MAGENTA}[SERVER]{Style.RESET_ALL} Server Management
      Start/Stop/Restart/Foreground/Background

{Fore.CYAN}═══════════════════════════════════════════════════════════════════════════════
  [EXIT] Exit Toolkit
═══════════════════════════════════════════════════════════════════════════════{Style.RESET_ALL}
"""
    print(menu)

def run_module(module_name):
    """Run a specific module safely (no shell, validated filename)."""
    if not _SAFE_MODULE.fullmatch(module_name):
        print(f"{Fore.RED}[!] Invalid module name: {module_name}{Style.RESET_ALL}")
        return
    module_path = os.path.join(ROOT, "modules", module_name)
    if not os.path.isfile(module_path):
        print(f"{Fore.RED}[!] Module not found: {module_name}{Style.RESET_ALL}")
        return
    try:
        subprocess.run([sys.executable, "-m", f"modules.{module_name[:-3]}"], check=False, cwd=ROOT)
    except OSError as e:
        print(f"{Fore.RED}[!] Failed to launch {module_name}: {e}{Style.RESET_ALL}")

def launch_web_dashboard(port=None, open_browser=True):
    """Run the web dashboard until Ctrl+C."""
    from server.server_manager import ServerManager
    return ServerManager(port=port, open_browser=open_browser).start_foreground()

def launch_server_manager():
    """Launch server management menu"""
    from server.server_manager import ServerManager
    ServerManager().show_menu()

def launch_ai_assistant():
    """Launch AI assistant"""
    from modules.ai_assistant import run_ai_assistant
    run_ai_assistant()

def main():
    """Main application loop"""
    while True:
        print_banner()
        print_menu()

        choice = input(f"\n{Fore.CYAN}┌─[X-Recon]─[Select Tool]\n└──╼ $ {Style.RESET_ALL}").strip().lower()

        if choice == '1':
            run_module('dns_scanner.py')
        elif choice == '2':
            run_module('subdomain_scanner.py')
        elif choice == '3':
            run_module('email_harvester.py')
        elif choice == '4':
            run_module('port_scanner.py')
        elif choice == '5':
            run_module('nmap_scanner.py')
        elif choice == '6':
            run_module('service_detector.py')
        elif choice == '7':
            run_module('dir_bruteforcer.py')
        elif choice == '8':
            run_module('cve_lookup.py')
        elif choice == '9':
            run_module('password_generator.py')
        elif choice == '10':
            launch_ai_assistant()
        elif choice == 'web':
            launch_web_dashboard()
        elif choice == 'server' or choice == 'servermenu':
            launch_server_manager()
        elif choice == 'exit':
            print(f"\n{Fore.GREEN}[✓] Exiting X-Recon. Stay secure!{Style.RESET_ALL}\n")
            sys.exit(0)
        else:
            print(f"\n{Fore.RED}[!] Invalid option{Style.RESET_ALL}")
            input(f"{Fore.YELLOW}Press Enter to continue...{Style.RESET_ALL}")

def port_number(text):
    if text.isdigit() and 1 <= int(text) <= 65535:
        return int(text)
    raise argparse.ArgumentTypeError("must be a number from 1 to 65535")

def command_line(arguments=None):
    """`main.py` opens the menu; `main.py web` and `main.py doctor` skip it."""
    parser = argparse.ArgumentParser(prog="main.py", description="X-Recon. Without a command it opens the menu.")
    commands = parser.add_subparsers(dest="command")
    web = commands.add_parser("web", help="start the web dashboard")
    web.add_argument("--port", type=port_number, default=None, help="default: 8000")
    web.add_argument("--no-browser", action="store_true", help="only print the address")
    commands.add_parser("doctor", help="check that everything is installed")
    options = parser.parse_args(arguments)

    if options.command == "doctor":
        problems = doctor.check()
        doctor.report(problems)
        return 1 if any(problem.fatal for problem in problems) else 0
    if options.command == "web":
        return 0 if launch_web_dashboard(options.port, not options.no_browser) else 1
    main()
    return 0

if __name__ == "__main__":
    try:
        sys.exit(command_line())
    except (KeyboardInterrupt, EOFError):
        print(f"\n\n{Fore.YELLOW}[!] Closed{Style.RESET_ALL}")
        sys.exit(0)
