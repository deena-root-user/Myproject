# 🪐 PAXIS Agent — Autonomous Multimodal Forex Trading System

> An autonomous LLM-driven Forex trading agent built on local multimodal AI reasoning, structured technical indicators, strict safety risk guards, and a beautiful real-time control dashboard.

---

## 📖 Table of Contents
1. [Core Features](#-core-features)
2. [System Architecture](#-system-architecture)
3. [Tech Stack](#-tech-stack)
4. [Installation & Setup](#-installation--setup)
5. [Configuration (.env)](#-configuration-env)
6. [Running the Project](#-running-the-project)
7. [Unit Testing](#-unit-testing)
8. [Aesthetics & User Experience](#-aesthetics--user-experience)

---

## ⚡ Core Features

- **🧠 Multimodal LLM Reasoning**: Harnesses local Ollama multimodal LLMs (e.g., `paxis-agent:latest`) to analyze both structured technical indicators and base64-encoded visual chart screenshots.
- **🛡️ 10 Hardcoded Risk Guards**: An ironclad, non-overrideable safety gateway that evaluates confidence, daily drawdowns, spread sizes, reward-to-risk ratios, stop-loss/take-profit alignment, duplicate positions, and news blackout windows.
- **📈 Dynamic Risk Sizing**: Automatically sizes lots based on current account balance, account risk percentages, and Stop Loss distance in pips.
- **⚙️ Active Order Tracking**: A background thread tracking active orders, automatically applying **Auto-Breakeven** and **Trailing Stop Losses** based on dynamic ATR calculations.
- **📰 Economic News Blackout**: Polls economic events to restrict trading within custom blackout windows before and after high-impact global news announcements.
- **🕒 Session-Aware Cycles**: Built-in awareness of major trading sessions (London and New York) to execute trades exclusively during peak market hours.
- **📱 Telegram Remote Control**: A real-time Telegram bot that broadcasts trading activity (entry, exit, risk gates) and receives remote commands (`/status`, `/kill`, `/pause`, `/resume`, `/pnl`, `/lot`).
- **🎛️ Premium Control Dashboard**: A modern React-based Web App featuring sleek dark modes, glassmorphism UI, recharts, real-time WebSockets, config editing, and emergency kill switches.

---

## 🏗️ System Architecture

```mermaid
graph TD
    A[APScheduler main_cycle] -->|Every N Minutes| B[MT5 Feed / Stub Feed]
    B -->|Fetch Candles| C[Indicators Calculator]
    B -->|Capture Visual| D[Chart Capture]
    B -->|Fetch Events| E[Economic Calendar]
    
    C & D & E --> F[Prompt Builder]
    F -->|Build Multimodal Context| G[Ollama LLM Client]
    G -->|Analyze Context| H[Decision Parser]
    
    H -->|Actionable Idea| I[Risk Gate]
    I -->|Validate 10 Rules| J{Passed?}
    
    J -->|Yes| K[MT5 Execution Bridge]
    J -->|No| L[Telegram Block Alert]
    
    K -->|Order Placed| M[Order State Tracker]
    K -->|Order Placed| N[Telegram Startup / Open Alerts]
    
    M -->|Dynamic SL/TP / Trailing| K
    
    O[FastAPI Backend] <-->|WebSockets & REST API| P[React Frontend SPA]
    O <-->|Read/Write| Q[(SQLite Database)]
    M & K -->|Store Actions| Q
```

---

## 💻 Tech Stack

### Backend
- **Core Engine**: Python 3.11
- **API Framework**: FastAPI
- **Real-Time Communications**: WebSockets
- **Database**: SQLite + SQLAlchemy Async (aiosqlite)
- **Task Orchestration**: APScheduler
- **Indicators**: `pandas-ta-classic` + `pandas` + `numpy`
- **Logging**: Loguru

### Frontend
- **Framework**: React 18 + Vite
- **Styling**: Vanilla CSS with curated dark glassmorphism styling
- **Visual Charts**: Recharts (for equity curves)
- **Icons**: Lucide React

---

## 🛠️ Installation & Setup

Ensure you have **Python 3.11** and **Node.js (v18+)** installed.

### 1. Clone & Set Up Virtual Environment
```bash
git clone https://github.com/your-username/paxis-agent.git
cd paxis-agent
python3.11 -m venv venv
source venv/bin/activate
```

### 2. Install Python Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```
*(Note: `pandas-ta-classic` will automatically be installed for compatibility with Linux and Python 3.11. Windows MetaTrader5 is gracefully mocked on Linux out of the box).*

### 3. Install Frontend Dependencies
```bash
cd dashboard/frontend
npm install
npm run build
cd ../..
```

---

## ⚙️ Configuration (.env)

Copy `.env.example` to `.env` and fill in your trading settings:
```bash
cp .env.example .env
```

Key environment configurations inside `.env`:
- **`DRY_RUN=true`**: Ensures no real orders are placed (paper trading stub mode).
- **`OLLAMA_MODEL=paxis-agent:latest`**: Local fine-tuned Ollama model.
- **`TRADING_PAIRS=XAUUSD,EURUSD,GBPUSD,AUDJPY`**: MT5 symbols to monitor.
- **`LOT_SIZE=0.01`**: Base lot size fallback.
- **`USE_DYNAMIC_RISK=true`**: Enable dynamic account-risk-based lot sizing.
- **`RISK_PERCENT=1.0`**: Risk 1% of account balance per trade.
- **`TELEGRAM_BOT_TOKEN`** & **`TELEGRAM_CHAT_ID`**: For live alerts and remote commands.

---

## 🚀 Running the Project

To run PAXIS Agent, execute the following two background commands or launch them in separate terminal windows.

### 1. Run the Dashboard Backend (FastAPI + React Frontend)
The backend automatically mounts the compiled React production assets and serves the full UI from one port:
```bash
./venv/bin/uvicorn dashboard.backend.app:app --host 0.0.0.0 --port 8000
```
- **Control Panel URL**: `http://localhost:8000`

### 2. Run the Main Trading Agent Process
Starts the scheduler and registers the Telegram Bot listeners:
```bash
./venv/bin/python -m agent.main --dry-run
```

---

## 🧪 Unit Testing

We maintain high codebase reliability via comprehensive testing. To run the full test suite (19 tests covering indicator computations, LLM parsers, order tracking, and risk gates):

```bash
./venv/bin/pytest
```

---

## 💎 Aesthetics & User Experience

The React control panel features a premium glassmorphic Dark Mode design system:
- **Harmonious Neon Accents**: Vibrant emerald green for profitable/active positions, sleek cyber blue for agent statistics, and warning red for drawdown metrics.
- **Glassmorphic Cards**: Semi-transparent frosted glass elements with subtle borders for a clean, futuristic workspace feeling.
- **Interactive UI**: Fluid hover triggers and transition states for managing lots, pausing/resuming trading, and triggering emergency position liquidations instantly.
- **Responsive Sizing**: Tailored grid layout to monitor market analytics on both large desktop screens and mobile telegram webviews.
