<div align="center">

# Aria

**Autonomous Local System Assistant**

A personal AI assistant capable of executing autonomous operations on your local machine—managing files, writing and testing code, running terminal commands, and interacting through voice, camera, and hand gestures.

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)](https://vitejs.dev/)

</div>

---

## Why Aria?

Most AI assistants stop at generating text inside a chat box. **Aria** goes a step further—acting as an autonomous operator inside your local computing environment. 

Given a goal, Aria plans its steps, chooses the right system tools, executes commands, verifies the output, and communicates back through a responsive voice and visual workspace.

---

## System Architecture

Aria is built around a decoupled two-part architecture:

1. **Backend (`Python / FastAPI`):** Drives the autonomous reasoning loop, tool orchestration (`tools.py`), runtime configuration (`config.py`), persistent chat history endpoints, and high-speed LLM inference.
2. **Frontend (`React / Vite`):** A dark-themed workspace (`aria-ui`) combining streamed text chat, live camera preview, hand-gesture triggers, speech recognition, and a real-time voice overlay powered by the Web Audio API (`AnalyserNode`).

---

## Core Capabilities

- **Autonomous Execution Loop:** Breaks down high-level instructions, selects the appropriate tools, executes actions sequentially, and self-evaluates results.
- **Local System & Hardware Control:** Runs shell/terminal commands, manages local files, and monitors live system telemetry (CPU, RAM, and disk utilization).
- **Autonomous Code Engineering:** Writes, modifies, and executes scripts independently across Python and other languages.
- **Multimodal Voice & Gesture Interface:**
  - **Voice Mode Overlay:** Features a circular, frequency-reactive orb driven by real-time audio levels and listening/speaking states.
  - **Vision & Hand Gestures:** Live camera card supporting hand-gesture voice triggers (such as pinch-to-talk) alongside native speech recognition.

---

## Project Structure

    AriaAI/
    ├── server.py              # FastAPI server & autonomous agent endpoints
    ├── tools.py               # File, terminal, code & system telemetry tools
    ├── config.py              # Model, environment & runtime configuration
    ├── requirements.txt       # Python backend dependencies
    ├── .env.example           # Environment variable template
    └── aria-ui/               # React + Vite multimodal frontend workspace

---

## Getting Started

### 1. Clone the Repository

    git clone https://github.com/muratmvv/AriaAI.git
    cd AriaAI

### 2. Backend Setup (Python / FastAPI)

Create and activate a virtual environment, then install dependencies:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

Create a `.env` file in the root directory (based on `.env.example`) and add your API credentials:

    API_BASE_URL=https://api.groq.com/openai/v1
    API_KEY=your_api_key_here
    MODEL_NAME=qwen/qwen3.8-27b

Start the FastAPI backend server (`http://127.0.0.1:8000`):

    python server.py

### 3. Frontend Setup (React / Vite)

Open a new terminal window, navigate to the UI directory, and launch the development server:

    cd aria-ui
    npm install
    npm run dev

Open the local URL shown in your terminal to launch the Aria workspace.

---

## Security Note

Aria executes real shell commands and file operations on your host machine. Always review generated actions and run the assistant inside a trusted, controlled environment.
