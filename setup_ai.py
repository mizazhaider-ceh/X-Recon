#!/usr/bin/env python3
"""Choose an AI provider and save its key. Run: python setup_ai.py"""

import asyncio
import getpass
import sys
from urllib.parse import urlsplit

from colorama import Fore, Style, init

from server.ai import AiClient, AiError
from server.providers import CUSTOM_ADDRESS, PROVIDERS
from server.settings import Settings, write_env_value

init(autoreset=True)


def main(settings: Settings | None = None) -> int:
    settings = settings or Settings()
    print(f"{Fore.CYAN}{Style.BRIGHT}X-Recon AI set-up{Style.RESET_ALL}\n")
    providers = list(PROVIDERS.values())
    for number, provider in enumerate(providers, 1):
        ready = f" {Fore.GREEN}(set up)" if not provider.local and provider.ready(settings) else ""
        print(f"[{number}] {Style.BRIGHT}{provider.name}{Style.RESET_ALL}{ready}\n    {provider.note}")
    choice = input(f"\n{Fore.CYAN}Choose a provider (Enter to leave): {Style.RESET_ALL}").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(providers):
        print("Nothing was changed.")
        return 1
    provider = providers[int(choice) - 1]

    try:
        if provider.id == "custom":
            address = input(f"{Fore.CYAN}Address, ending before /chat/completions: {Style.RESET_ALL}").strip()
            if urlsplit(address).scheme not in ("http", "https"):
                print(f"{Fore.RED}[!] The address must start with https:// (or http:// on your own network)")
                return 1
            write_env_value(settings.env_file, CUSTOM_ADDRESS, address)
        if provider.key_name:
            if provider.key_page:
                print(f"Get a key at {provider.key_page}")
            key = getpass.getpass("API key (it stays hidden, Enter keeps the old one): ").strip()
            if key:
                write_env_value(settings.env_file, provider.key_name, key)
    except ValueError as error:
        print(f"{Fore.RED}[!] {error}")
        return 1
    settings.change(provider=provider.id)

    names = []
    try:
        names = asyncio.run(AiClient(settings).models())
    except AiError as error:
        print(f"{Fore.YELLOW}[!] {error}")
    for number, name in enumerate(names, 1):
        print(f"[{number}] {name}")
    model = input(f"{Fore.CYAN}Model ({'number or ' if names else ''}name): {Style.RESET_ALL}").strip()
    if model.isdigit() and 1 <= int(model) <= len(names):
        model = names[int(model) - 1]
    if not model:
        print("Saved. Choose a model later, on the Settings page.")
        return 0
    settings.change(model=model)
    print(f"\n{Fore.GREEN}✅ Saved: {provider.name}, {model}")
    print(f"{Fore.YELLOW}Your key is in {settings.env_file.name}. Never share that file or put it on GitHub.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nNothing more was changed.")
        sys.exit(1)
