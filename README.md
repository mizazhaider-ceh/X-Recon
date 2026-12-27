<div align="center">

<img src="docs/images/banner.svg" alt="X-Recon: recon for bug hunters, in one private dashboard" width="100%">

<br>

![Version](https://img.shields.io/badge/version-3.3.0-00f3ff?style=flat-square&labelColor=0d1420)
![Python](https://img.shields.io/badge/python-3.11+-00f3ff?style=flat-square&labelColor=0d1420&logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-00ff9d?style=flat-square&labelColor=0d1420)
![Stars](https://img.shields.io/github/stars/mizazhaider-ceh/X-Recon?style=flat-square&labelColor=0d1420&color=bd5cff)

**[Quick start](#-quick-start)** · **[Modules](#-modules)** · **[Screenshots](#-screenshots)** · **[AI assistant](#-ai-assistant)** · **[Help](#-help)** · **[The story](#-the-story-behind-x-recon)**

</div>

**X-Recon** puts the first hour of a bug hunt in one place. Enter a target, choose what to check, and watch the results come in. Every scan ends in a clean report. It runs on your own computer, and only you can open it.

<div align="center">

<img src="docs/images/demo.gif" alt="A scan from start to finish: choose modules, confirm permission, follow the live output, open the report" width="100%">

<sub>A real scan of a practice lab on one computer.</sub>

</div>

## 🚀 Quick start

You need **Python 3.11 or newer**.

```bash
git clone https://github.com/mizazhaider-ceh/X-Recon.git
cd X-Recon
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python main.py web
```

X-Recon prints a link and opens it in your browser. The link works once, so nobody else can use your dashboard.

**On Windows**, download the project and double-click `start.bat`. It sets everything up.

## 💡 Why X-Recon

| What you get | How it helps |
| :-- | :-- |
| 🎯 **Fewer false finds** | It spots domains that answer to every name, and pages that only pretend to exist |
| ⏹️ **Stop means stop** | One click ends the scan and every program it started, nmap too |
| 🐢 **Gentle where it counts** | The directory finder sends 10 requests a second, and you can go lower for strict programmes |
| 📡 **Close the tab, keep the scan** | Come back later and see exactly what you missed |
| 🔒 **Private by design** | No account and no cloud. Other websites cannot reach your dashboard or your reports |
| 🤖 **AI on your terms** | Fully local with Ollama, free with Gemini, Groq or OpenRouter, or with your own paid key |

## 🔍 Modules

| Module | What it finds | Name in the terminal |
| :-- | :-- | :-- |
| 🚀 **Port scan** | Open ports among the 100 most common TCP ports | `port_scanner` |
| 🔍 **Service detect** | What common services say when you connect | `service_detector` |
| 🌐 **Subdomain finder** | Subdomains, from 5,000 common names | `subdomain_scanner` |
| 📂 **Directory finder** | Common web paths, with closed doors (401, 403) and redirects | `dir_bruteforcer` |
| 📧 **Email finder** | Public email addresses, through web search | `email_harvester` |
| 🛡️ **CVE lookup** | Known flaws by software name, with a mark on those that attackers use | `cve_lookup` |
| 🧠 **WHOIS and DNS** | Domain records and registration details | `dns_scanner` |
| 🕸️ **nmap** | What nmap sees in a quick scan | `nmap_scanner` |

Tick them in the dashboard, or use the terminal:

```bash
python main.py                                      # the menu, with every tool
python -m modules.port_scanner example.com          # one module directly
python -m modules.dir_bruteforcer https://example.com
python -m modules.cve_lookup "openssh 7.2" "nginx 1.18"
python -m modules.nmap_scanner example.com intense
```

nmap knows four kinds of scan: `fast`, `intense`, `udp` and `vuln`. The menu also has a password list generator.

<details>
<summary><b>See the menu and a scan in the terminal</b></summary>
<br>

<img src="screenshots/cli-main-menu.png" alt="The X-Recon menu in the terminal" width="49%"> <img src="screenshots/cli-scanning.png" alt="A directory scan in the terminal" width="49%">

</details>

## 📸 Screenshots

<table>
<tr>
<td width="50%"><img src="screenshots/web-scanner.png" alt="The scan page with a target and eight modules"><br><b>Choose</b> a target and the modules</td>
<td width="50%"><img src="screenshots/web-dashboard.png" alt="The dashboard with live scan output"><br><b>Follow</b> every module live</td>
</tr>
<tr>
<td width="50%"><img src="screenshots/web-reports.png" alt="The list of saved reports"><br><b>Keep</b> each result as a report</td>
<td width="50%"><img src="screenshots/web-report.png" alt="A directory report with status codes and paths"><br><b>Share</b> one file that works anywhere</td>
</tr>
</table>

## 🧭 How it works

```mermaid
flowchart LR
    A[Target] --> B{Do you have<br/>permission?}
    B -- No --> C[Nothing starts]
    B -- Yes --> D[Scan runner]
    D --> E[Ports and services]
    D --> F[Subdomains and DNS]
    D --> G[Paths, emails, nmap]
    E & F & G --> H[Live output]
    E & F & G --> I[HTML reports on<br/>your computer]
```

Modules run one after another. Each has a time limit, and a module that fails is shown as failed, never as "nothing found".

## 🤖 AI assistant

Ask about a command, a finding or a report. X-AI answers in the dashboard or the terminal. Choose who answers with one command:

```bash
python setup_ai.py
```

| Provider | Cost | Good to know |
| :-- | :-- | :-- |
| **Ollama** | Free | Runs on your computer, so nothing leaves it. Best for client work |
| **Google Gemini** | [Free or paid](https://aistudio.google.com/apikey) | Google may use free prompts to improve its products |
| **Groq** | [Free or paid](https://console.groq.com/keys) | Daily limits on the free plan |
| **OpenRouter** | [Free or paid](https://openrouter.ai/settings/keys) | Many models with one key. Names that end in `:free` cost nothing |
| **Cerebras** | [See its site](https://cloud.cerebras.ai/) | Check whether your account can still use it |
| **Any other** | Your own key | Any service with OpenAI-style requests |

Free plans change often, so check the provider's page.

> [!NOTE]
> X-AI cannot see your scans. Paste a result to ask about it, and remember that an online provider then receives it.

<details>
<summary><b>See the chat</b></summary>
<br>

<img src="screenshots/web-ai-chat.png" alt="The AI chat explaining what to do with an open .git folder" width="100%">

<sub>An example conversation. Your answers depend on the model you choose.</sub>

</details>

## ⚙️ Settings

The **Settings** page holds the AI model, the speed of the directory finder and the time limit for each module.

Keys go in a file called `.env`. Copy `.env.example` and fill in only what you use:

| Name | What it does |
| :-- | :-- |
| `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CEREBRAS_API_KEY` | AI providers. `setup_ai.py` can fill these in |
| `XRECON_AI_BASE_URL`, `XRECON_AI_API_KEY` | Any other AI service |
| `XRECON_USER_AGENT` | The user agent that a programme asks for, used by the directory and email finders |
| `NVD_API_KEY` | [Free](https://nvd.nist.gov/developers/request-an-api-key). Makes several CVE lookups in a row much faster |
| `VULNERS_API_KEY` | Uses Vulners for CVE lookups instead of NVD |

To try more web paths, put your own list in `data/wordlists/common_directories.txt`, one path on each line.

## 🛡️ Hunt safely

> [!WARNING]
> Scan only what you own, or what a programme puts in scope. Testing systems without permission can be illegal.

- **Read the programme rules first.** Some forbid scanners. X-Recon does not know these rules, so it asks you to confirm each new target.
- **Watch the speed limit.** Only the directory finder has a speed setting. The port scan opens many connections at once.
- **Check before you report.** A result is a lead, not a proven bug.

### When to use something else

X-Recon is for a fast first look. For deep work, use a specialist: [subfinder](https://github.com/projectdiscovery/subfinder) for passive subdomains, [ffuf](https://github.com/ffuf/ffuf) for large word lists, and [nuclei](https://github.com/projectdiscovery/nuclei) for checking known flaws.

## 🆘 Help

Start with `python main.py doctor`. It tells you what is missing and how to get it.

<details>
<summary><b>The page says "Open X-Recon from the terminal"</b></summary>
<br>

Each link works once, and only until X-Recon restarts. For a new link, run `python main.py` in a second terminal, choose `SERVER`, then `Open dashboard`.

</details>

<details>
<summary><b>Port 8000 is in use</b></summary>
<br>

Choose another one: `python main.py web --port 8001`

</details>

<details>
<summary><b>Kali or Debian cannot create the virtual environment</b></summary>
<br>

Install the missing part with `sudo apt install python3-venv`, then try again.

</details>

<details>
<summary><b>The nmap card is grey</b></summary>
<br>

nmap is not installed. Use `sudo apt install nmap`, or get it from [nmap.org](https://nmap.org/download.html). Then reload the page.

</details>

<details>
<summary><b>The email finder fails</b></summary>
<br>

It depends on a search engine that sometimes blocks automatic searches. Wait a while and try again.

</details>

Something else? [Open an issue](https://github.com/mizazhaider-ceh/X-Recon/issues). For a security problem, follow [SECURITY.md](SECURITY.md) instead.

## 🔧 Contribute

Fixes, ideas and new modules are welcome.

```bash
pip install -r requirements-dev.txt
python -m pytest
ruff check .
```

The tests use small servers on your own computer and never scan an outside target. The page tests need Chrome and Node.

**To add a module:**

1. Copy the shape of `modules/port_scanner.py`: a `main(arguments)` that returns 0 when it worked and 1 when it failed.
2. Save results with `save_report()`. It makes every value safe to show.
3. Add one entry to `MODULES` in `server/catalog.py`. The dashboard then shows it by itself.

<details>
<summary><b>Where everything is</b></summary>

```
main.py, setup_ai.py    Menu, command line and AI set-up
modules/                One file for each scan module
server/                 The web server
  access.py             Who may use the dashboard
  runner.py             Starts, follows and stops scans
  catalog.py            The modules that the dashboard shows
  ai.py                 The AI chat
web/                    The page: plain HTML, CSS and JavaScript
data/results/           Your reports
data/wordlists/         Names and paths to try
```

</details>

See what is new in the [changelog](CHANGELOG.md).

## 👤 The Story Behind X-Recon

<div align="center">

### 🚀 From a Pakistani Village to European Cybersecurity

</div>

> *"As a cybersecurity engineer, I thought: first build CLI tools, then add AI integration, then a web interface. CLI + AI + Web GUI. It took me a lot of time, but now it's done."*

**X-Recon** started as a personal project to solve a real problem: **too many scattered tools, no unified workflow**. As a penetration tester, I was tired of switching between terminals, scripts, and tools. I wanted everything in one place.

### 📍 The Journey

<div align="center">

| Phase | What I Built | Why |
|:-----:|:------------:|:---:|
| **v1.0** | CLI scanning modules | Learn by building |
| **v2.0** | Added AI assistant | Smart analysis needed |
| **v3.0** | Full web dashboard | Professional workflow |
| **v3.3** | Private access, real stop, correct results, any AI provider | Tools you can trust |

</div>

### 💡 Philosophy

```
✅ Building over collecting certificates
✅ Practice over theory
✅ Real tools over endless tutorials
✅ If I fail, the failure is mine. If I succeed, the credit belongs to Allah.
```

---

## 👤 Author

<div align="center">

<img src="https://github.com/mizazhaider-ceh.png" width="150" style="border-radius: 50%;" alt="Muhammad Izaz Haider"/>

### **Muhammad Izaz Haider**

**Junior DevSecOps & AI Security Engineer** @ Damno Solutions  
**Penetration Tester** | **Cybersecurity Student** @ Howest University 🇧🇪  
**AI Security Researcher** | **Founder** @ The PenTrix  

---

🇵🇰 → 🇧🇪 *From a small Pakistani village to Belgium's cybersecurity field*

*Built on self-learning, persistence, and faith — Alhamdulillah* 🤲

---

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Muhammad%20Izaz%20Haider-0077B5?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/muhammad-izaz-haider-091639314/)
[![GitHub](https://img.shields.io/badge/GitHub-mizazhaider--ceh-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/mizazhaider-ceh)
[![Portfolio](https://img.shields.io/badge/Portfolio-Visit%20Now-FF6B6B?style=for-the-badge&logo=google-chrome&logoColor=white)](https://mizazhaider-ceh.github.io/My-Portfolio/)
[![Email](https://img.shields.io/badge/Email-Contact%20Me-EA4335?style=for-the-badge&logo=gmail&logoColor=white)](mailto:mizazhaiderceh@gmail.com)

</div>

---

## 🤝 Want to Build Together?

<div align="center">

**Got ideas? Found a bug? Want to contribute?**

I'm always open to collaboration! Whether you want to:
- 🐛 Report issues
- 💡 Suggest features  
- 🔧 Submit pull requests
- 💬 Just chat about cybersecurity

**Reach out on [LinkedIn](https://www.linkedin.com/in/muhammad-izaz-haider-091639314/) — Let's build the future of security together!**

</div>

## 📄 License and thanks

[MIT](LICENSE). The subdomain list comes from [SecLists](https://github.com/danielmiessler/SecLists), and the port list from [naabu](https://github.com/projectdiscovery/naabu). Both are MIT too. The fonts are Orbitron and JetBrains Mono, under the [Open Font License](web/fonts).

---


<div align="center">

### ⭐ Star this repo if you find it useful!

**Made with ❤️ by Muhammad Izaz Haider**

*"Don't wait for opportunities; build them."*

---

![Visitors](https://api.visitorbadge.io/api/visitors?path=mizazhaider-ceh%2FX-Recon&label=Visitors&countColor=%2300f3ff)

</div>
