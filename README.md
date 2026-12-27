# 🔥 X-Recon

<div align="center">

![X-Recon Banner](https://img.shields.io/badge/X--Recon-v3.3-00f3ff?style=for-the-badge&logo=hackaday&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776ab?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![AI Powered](https://img.shields.io/badge/AI-Your%20choice-ff6b6b?style=for-the-badge&logo=openai&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=28&duration=4000&pause=1000&color=00F3FF&center=true&vCenter=true&width=600&lines=Elite+Cybersecurity+Reconnaissance;CLI+%2B+AI+%2B+Web+Dashboard;Built+by+a+Security+Engineer;For+Pentesters+%26+Bug+Hunters" alt="Typing SVG" />

### **🛡️ Elite Cybersecurity Reconnaissance Toolkit**

*Recon modules, a live web dashboard and an AI assistant with the provider you choose*

**Created with ❤️ by [Muhammad Izaz Haider](https://linkedin.com/in/muhammad-izaz-haider-091639314)**

[🚀 Quick Start](#-quick-start) • [✨ Features](#-features) • [📸 Screenshots](#-screenshots) • [🔧 Installation](#-installation) • [👤 About Me](#-the-story-behind-x-recon)

---

![Stars](https://img.shields.io/github/stars/mizazhaider-ceh/X-Recon?style=social)
![Forks](https://img.shields.io/github/forks/mizazhaider-ceh/X-Recon?style=social)
![Issues](https://img.shields.io/github/issues/mizazhaider-ceh/X-Recon)

</div>

---

## 🎯 What is X-Recon?

<div align="center">

**X-Recon** is an all-in-one cybersecurity reconnaissance toolkit designed for security professionals, penetration testers, and bug bounty hunters. It combines powerful scanning modules with an AI assistant and a cyberpunk-themed web interface.

</div>

<div align="center">
<table>
<tr>
<td align="center" width="50%">

### 🔥 The Evolution

```
v1.0 → CLI Tools Only
v2.0 → CLI + AI Integration  
v3.0 → CLI + AI + Web Dashboard ← You are here!
```

</td>
<td align="center" width="50%">

### 💡 Why X-Recon?

🚀 **All-in-One** - No switching between tools<br>
🤖 **AI assistant** - Gemini, Groq, OpenRouter, Ollama or your own key<br>
🌐 **Web Interface** - Modern, real-time dashboard<br>
🔒 **Private** - Runs on your computer, for you only

</td>
</tr>
</table>
</div>

---

## 🚀 Quick Start

You need **Python 3.11 or newer**.

```bash
git clone https://github.com/mizazhaider-ceh/X-Recon.git
cd X-Recon

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

python main.py web
```

X-Recon prints a link and opens it in your browser. **The link works once**, so nobody else can use your dashboard.

On Windows you can also double-click `start.bat`. It does all of this for you.

| Command | What it does |
|:--|:--|
| `python main.py` | The menu with all tools |
| `python main.py web` | The web dashboard. Add `--port 8001` or `--no-browser` if you like |
| `python main.py doctor` | Checks that everything is installed |
| `python setup_ai.py` | Chooses the AI provider and saves its key |

---

## 📁 Project Structure

```
X-Recon/
├── main.py                 # Menu and command line
├── setup_ai.py             # Choose an AI provider
├── server/                 # The web server
│   ├── server.py           # Routes and sockets
│   ├── access.py           # Who may use the dashboard
│   ├── runner.py           # Starts, follows and stops scans
│   ├── catalog.py          # The modules that the dashboard may start
│   ├── ai.py               # The AI chat
│   └── ...
├── modules/                # One file for each scan module
├── web/                    # The page: plain HTML, CSS and JavaScript
├── data/
│   ├── wordlists/          # Names and paths to try
│   └── results/            # Your reports
└── tests/
```

---

## ✨ Features

<div align="center">
<table>
<tr>
<td align="left" valign="top" width="50%">

### 🌐 Web Dashboard

✅ **Live output** - Follow each module while it runs<br>
✅ **A stop button that stops** - Also helper programs such as nmap<br>
✅ **Close the page, keep the scan** - Come back and see what you missed<br>
✅ **Asks first** - Confirms permission for each new target<br>
✅ **For you only** - Other websites cannot reach it

</td>
<td align="left" valign="top" width="50%">

### 🤖 AI Assistant (X-AI)

✅ **Your choice** - Gemini, Groq, OpenRouter, Cerebras or a paid key<br>
✅ **Or fully local** - Ollama on your own computer<br>
✅ **Honest** - Shows who receives what you type<br>
✅ **Commands and code** - Clearly marked in the answer<br>
✅ **Export** - Save the chat as a file

X-AI cannot see your scans. Paste a result to ask about it.

</td>
</tr>
</table>
</div>

<br>

### 🔍 Reconnaissance Modules

<div align="center">

| Module | What it does | Good to know |
|:------:|:-----------:|:-----:|
| 🚀 **Port scan** | Checks the 100 most common TCP ports | All ports from the menu |
| 🔎 **Service detect** | Reads the greeting of common services | |
| 🌐 **Subdomain finder** | Tries 5,000 common names | Spots domains that answer to everything |
| 📁 **Directory finder** | Looks for common web paths | 10 requests a second, adjustable |
| 📧 **Email finder** | Finds public addresses through web search | |
| 🛡️ **CVE lookup** | Searches known flaws by software name | NVD, or Vulners with a key |
| 🧬 **WHOIS and DNS** | Records and registration details | |
| 🔧 **nmap** | Quick scan; more kinds from the menu | Needs nmap |

</div>

---

## 📸 Screenshots

<div align="center">

### 🖥️ CLI Interface

</div>

<details>
<summary><b>💻 Main Menu - Command Center</b></summary>
<br>
<div align="center">

![CLI Main Menu](screenshots/cli-main-menu.png)

</div>

</details>

<details>
<summary><b>🔍 Scanning in Action</b></summary>
<br>
<div align="center">

![CLI Scanning](screenshots/cli-scanning.png)

</div>

</details>

<div align="center">

### 🌐 Web Dashboard

</div>

<details>
<summary><b>📊 Dashboard - Command Center</b></summary>
<br>
<div align="center">

![Web Dashboard](screenshots/web-dashboard.png)

</div>

</details>

<details>
<summary><b>🎯 Scanner - Multi-Module</b></summary>
<br>
<div align="center">

![Web Scanner](screenshots/web-scanner.png)

</div>

</details>

<details>
<summary><b>🤖 AI Assistant - X-AI</b></summary>
<br>
<div align="center">

![Web AI Chat](screenshots/web-ai-chat.png)

</div>

</details>

<details>
<summary><b>📋 Reports - Professional Output</b></summary>
<br>
<div align="center">

![Web Reports](screenshots/web-reports.png)

</div>

</details>

---

## 🔧 Installation

The [quick start](#-quick-start) is all you need. Optional extras:

- **nmap**, for the nmap scan: `sudo apt install nmap`, or [nmap.org/download](https://nmap.org/download.html)
- **An AI provider**, for the chat: run `python setup_ai.py`

| Provider | Key | Good to know |
|:--|:--|:--|
| Ollama | None | Runs on your own computer. Best for client work |
| Google Gemini | [Free or paid](https://aistudio.google.com/apikey) | Free prompts may be used to improve Google's products |
| Groq | [Free or paid](https://console.groq.com/keys) | Daily limits |
| OpenRouter | [Free or paid](https://openrouter.ai/settings/keys) | Many models with one key; names ending in `:free` cost nothing |
| Cerebras | [cloud.cerebras.ai](https://cloud.cerebras.ai/) | Check whether your account can still use it |
| Any other | Your own | Any service with OpenAI-style requests |

Free limits change often, so check the provider's page.

---

## 🎯 Usage

### Web dashboard

1. Run `python main.py web` and open the link.
2. Go to **Start Scan**, enter a target and choose modules.
3. Confirm that you may test this target.
4. Follow the output on the **Dashboard**, and open the results under **Reports**.

Need a new link, for example for another browser? Run `python main.py`, choose `SERVER`, then `Open dashboard`.

### Command line

Choose a tool by its number in the menu, or start a module directly:

```bash
python -m modules.port_scanner example.com
python -m modules.dir_bruteforcer https://example.com
python -m modules.cve_lookup "openssh 7.2" "nginx 1.18"
```

A module ends with exit code 0 when it is done, and with 1 when it failed.

---

## 📊 Reports

Each scan saves an HTML report in `data/results/`. A report is one file without scripts or outside parts, so you can keep or share it.

---

## ⚙️ Configuration

Copy `.env.example` to `.env` and fill in only what you use.

| Name | What it is for |
|:--|:--|
| `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CEREBRAS_API_KEY` | AI providers |
| `XRECON_AI_BASE_URL`, `XRECON_AI_API_KEY` | Any other AI service |
| `NVD_API_KEY` | Free. Makes the CVE lookup faster |
| `VULNERS_API_KEY` | Uses Vulners for the CVE lookup instead of NVD |
| `XRECON_USER_AGENT` | The user agent that a bug bounty programme asks for |

The model, the speed of the directory finder and the time limit are on the **Settings** page.

---

## 🛡️ Before you scan

✅ **Only with permission** - Scan what you own, or what a programme puts in scope  
✅ **Read the programme rules** - Some forbid scanners. X-Recon does not know these rules  
✅ **Follow the speed limit** - The directory finder has a setting for it; port and subdomain scans open many connections at once  
✅ **Check before you report** - A result is a lead, not a proven bug  

Found a problem in X-Recon itself? See [SECURITY.md](SECURITY.md).

---

## 🔧 Development

```bash
pip install -r requirements-dev.txt
python -m pytest          # the page tests need Chrome and Node, and are skipped without them
ruff check .
```

The tests use small servers on your own computer. They never scan an outside target.

### Add a module

1. Create `modules/your_module.py` with a `main(arguments)` that returns 0 or 1, and end the file with `run(main)`. `modules/port_scanner.py` is a good example.
2. Save results with `save_report()` from `modules/report.py`. It escapes everything for you.
3. Add one line to `MODULES` in `server/catalog.py`. The dashboard shows it by itself.

### Built with

- **Server**: Python 3.11+, FastAPI, WebSockets
- **Page**: plain JavaScript, HTML and CSS. No build step
- **Word list**: [SecLists](https://github.com/danielmiessler/SecLists). **Port list**: [naabu](https://github.com/projectdiscovery/naabu). Both MIT

---

## 📝 Changelog

See [CHANGELOG.md](CHANGELOG.md). Newest version: **3.3.0**, which repairs the dashboard, the scanners and the AI chat.

---

## 🤝 Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

---

## 📄 License

MIT License. See [LICENSE](LICENSE).

---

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

---


<div align="center">

### ⭐ Star this repo if you find it useful!

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=24&duration=3000&pause=1000&color=00FF9D&center=true&vCenter=true&width=500&lines=X-Recon+v3.0;Reconnaissance+Redefined;Built+with+%E2%9D%A4%EF%B8%8F+in+Belgium" alt="Footer" />

**Made with ❤️ by Muhammad Izaz Haider**

*"Don't wait for opportunities; build them."*

---

![Visitors](https://api.visitorbadge.io/api/visitors?path=mizazhaider-ceh%2FX-Recon&label=Visitors&countColor=%2300f3ff)

</div>
