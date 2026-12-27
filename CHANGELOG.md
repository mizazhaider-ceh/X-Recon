# Changelog

## 3.3.0 (December 2026)

This version repairs the web dashboard. Update before you use the dashboard again.

### You need to know

- **Python 3.11 or newer** is needed, because the web libraries require it.
- The dashboard now opens through a **link from the terminal that works once**. For a new link, choose `SERVER`, then `Open dashboard`.
- The AI chat no longer depends on Cerebras. Run `python setup_ai.py` once to choose a provider, also if you already have a Cerebras key.
- Old reports still open. Scan output and chats that older versions kept in your browser are deleted.

### Security

- Only the person who started X-Recon can use the dashboard. Requests from other websites are refused.
- A link can no longer start a scan.
- Reports cannot run scripts, and every value in them is escaped.
- Targets are checked strictly, and only listed modules can run.
- Every dependency is locked to a version and a checksum.
- Fonts come with X-Recon. The page and the reports load nothing from other sites.

### Web dashboard

- It starts on a clean computer. `python main.py doctor` tells what is missing.
- **Stop** ends the module and every program it started, and says "stopped" only when that is true.
- A scan goes on when you close the page. When you come back, you see what you missed.
- Modules have a time limit, and a failed module is shown as failed.
- X-Recon asks for your permission once for each new target.
- It works on small screens.

### Scanners

- **Subdomain finder:** tries 5,000 names, and spots domains that answer to every name.
- **Directory finder:** keeps 401, 403 and 405, shows redirects, hides pages that only look found, and sends 10 requests a second.
- **Port scan:** the 100 most common ports. It was 40.
- **Email finder:** keeps addresses on the main domain, and reads the pages behind search results.
- **CVE lookup:** uses NVD without a key, marks flaws that attackers use, and never shows a missing score as 0.
- **WHOIS and DNS:** shows the real registration fields.
- **nmap:** the web option is called what it is, a quick scan.

### AI assistant

- Choose Gemini, Groq, OpenRouter, Cerebras, Ollama on your own computer, or any service with OpenAI-style requests.
- Answers can be stopped, and each problem has its own message.
- The dashboard stays quick during an answer.

### Removed

- `modules/scan.sh`, `web/terminal.html`, the command box, and the vulnerability counter that always showed 0.

## 3.0 (February 2026)

- Web dashboard, AI chat and HTML reports.

## 2.0

- AI integration and basic reports.

## 1.0

- First version, with the command-line scan modules.
