# Paxis 🕷️

Paxis is an elite, autonomous pentesting and bug-hunting agent designed and maintained by **Deena Dayalan**. 

Powered by local AI models (via Ollama) and a robust Python backend, Paxis acts as an intelligent, self-driving security tool. It doesn't just run static scans; it actively reasons, plans, executes commands, and learns from target environments using its "Deep Memory Target State."

## 🚀 Key Features & Upgrades

- **🧠 Dual-Brain Architecture**: Paxis operates on a sophisticated State Machine that dynamically switches between two models:
  - **The Strategic Planner (e.g. DeepSeek R1)**: Analyzes the current target state, handles unexpected failures, and writes out a high-level attack path inside `<PLAN>` tags.
  - **The Tactical Executor (e.g. Qwen)**: Reads the Planner's strategy and rapidly outputs exact background worker commands (`<<SPAWN_WORKER>>`) to fulfill the objective without wasting massive context tokens on reasoning.
  
- **🔥 Active Bug-Hunter Swarm**: Native async fuzzing agents that actively test and verify vulnerabilities:
  - `sqli_hunter`: Injects payloads and parses database runtime errors (MySQL, Postgres, etc).
  - `xss_hunter`: Safely checks parameter reflection against unfiltered payloads.
  - `lfi_hunter`: Traverses directories to locate and extract sensitive system files (`/etc/passwd`).

- **🕵️ Background Recon Workers**: Specialized agents that silently enrich the deep memory state:
  - `js_mapper`: Extracts `.js` files and hunts for hardcoded API keys and secrets.
  - `tech_detect`: Instantly fingerprints the server stack (PHP, Node, Django) via headers and cookies.
  - `waf_detect`: Sends known malicious signatures to identify Web Application Firewalls (Cloudflare, AWS, Imperva).

- **📂 Auto-Chunking Context Manager**: Paste massive walls of text, source code, or scan logs directly into the chat. The Paxis frontend intercepts inputs over 4,000 characters, automatically converts them to an uploaded `.txt` file, and instructs the AI to read it using chunking (`<<READ_FILE_CHUNK>>`), entirely preventing context window crashes.

- **⚡ Deep Memory Auto-State**: Paxis persistently tracks open ports, vulnerabilities, discovered paths, and credentials in a local JSON state tracker, ensuring long-term context retention across multi-day engagements.

## 🛠️ How It Works

Paxis utilizes a powerful loop of execution driven by local LLMs:
1. **System Initialization:** You pick your Planner Model and Executor Model in the UI. 
2. **Strategy Phase:** The Turn Classifier tags in the Planner model to analyze the target state and formulate a `<PLAN>`.
3. **Execution Phase:** The Executor model rapid-fires commands (e.g., `<<EXECUTE>>`, `<<SPAWN_WORKER>> sqli_hunter target`) which the backend intercepts and runs natively on the host or against the target asynchronously.
4. **Analysis:** The tool outputs are automatically summarized by the backend to filter noise.
5. **Memory Update:** Findings are pushed to Deep Memory, triggering the Planner to re-evaluate the attack path if a `[BUG FOUND]` or `error` is detected!

## 💻 Installation & Setup

### Prerequisites
- Python 3
- [Ollama](https://ollama.com/) running locally with your preferred models installed (e.g., `deepseek-r1`, `qwen2.5-coder:32b`).

### Installation
1. Clone the repository and navigate to the project directory:
   ```bash
   cd paxis
   ```
2. Install the required Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## 🎯 How to Run
1. Start the Paxis server:
   ```bash
   python paxis.py
   ```
2. Open your web browser and navigate to:
   ```
   http://127.0.0.1:5000
   ```
3. Create a new chat, select your **Planner** and **Executor** models from the side menu.
4. Type your objective (e.g., "Find vulnerabilities on http://example.com"), enable Autonomous Mode, and let Paxis unleash the swarm!

## ⚠️ Disclaimer
This tool is for educational and authorized security testing purposes only. Do not use Paxis against targets you do not have explicit permission to test.





Intelligence Modules

Local Recon

Exploit Lab

Vulnerability Scan
Chats
 Configuration
 System Profile
READY



New Terminal

/recon
/network
/assets
/endpoints
/payloads
/summarize

Initiate operation or deploy command...

Fast Actions
Recon & Discovery

Subfinder / Amass

Alive Hosts (httpx)

Port Scan (nmap/naabu)
Crawling & Fuzzing

Wayback / Katana

Dir Fuzzing (ffuf)

Params (arjun)
Vulnerability Scanning

Nuclei Engine

XSS (dalfox)

SQLi (sqlmap)

Sub Takeover  those button are not working no response fix this check this button functions fix this i need to fix it this time or rewrite it 