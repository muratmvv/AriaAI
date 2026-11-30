# Aria - Autonomous System Assistant

Aria is a personal artificial intelligence assistant capable of performing autonomous operations within a local computing environment, processing voice commands, and operating through a modern web interface.

This project was developed to explore how an artificial intelligence can go beyond simple text generation—actively managing files, writing and testing code, executing terminal commands, and conducting research on the web independently.

## System Architecture

The project consists of two primary components:

1. **Backend (Python / FastAPI):** Handles the assistant's decision-making logic, autonomous tools (`tools.py`), configuration (`config.py`), chat history endpoints, and AI model integrations.
2. **Frontend (React / Vite):** Provides a dark-themed chat workspace (`aria-ui`) with live camera preview, hand gesture voice triggers (such as pinch), speech recognition, and a dedicated real-time voice interaction layer featuring a frequency-reactive orb.

## Core Capabilities

- **Autonomous Execution Loop:** Analyzes given commands, selects the appropriate tools, executes them, and evaluates the results.
- **System Control:** Executes shell/terminal commands and monitors hardware resources including CPU, RAM, and disk usage.
- **Code Management:** Generates, writes, and tests scripts independently in Python and other languages.
- **Voice & Visual Interaction:** Combines text chat, speech recognition, smooth streamed responses, a live camera card, and a voice mode overlay with a circular frequency-reactive orb driven by Web Audio API (`AnalyserNode`) audio levels and speaking/listening states.

## Setup and Installation

Follow these steps to run the project locally.

### 1. Clone the Repository

git clone https://github.com/muratmvv/AriaAI.git
cd AriaAI

### 2. Backend (Python) Setup

Create and activate a virtual environment, then install the required dependencies:

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

Create a `.env` file in the root directory (based on `.env.example`) and define your API credentials:

API_BASE_URL=https://api.groq.com/openai/v1
API_KEY=your_api_key_here
MODEL_NAME=qwen/qwen3.8-27b

Start the Python API server (`http://127.0.0.1:8000`):

python server.py

### 3. Frontend (React) Setup

Open a new terminal window, navigate to the interface directory, and run the development server:

cd aria-ui
npm install
npm run dev

Access the user interface via the local link provided in your browser.
