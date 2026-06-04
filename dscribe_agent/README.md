# DScribe Discharge Summary Agent

Welcome to **DScribe**, an AI agent designed to automatically generate clinical discharge summaries from raw patient documents, featuring self-correction and a learning loop.

## 💻 Tech Stack
- **Language**: Python 3.8+
- **LLM Backend**: Groq API (Llama-3.3-70b-versatile)
- **Web Dashboard**: Flask, HTML, Vanilla CSS & JavaScript
- **PDF Extraction**: PyMuPDF (fitz)
- **OCR**: Tesseract OCR & Pillow

## 🚨 IMPORTANT UPDATE: Shift from Gemini to Groq
**We have recently migrated the backend LLM from Google Gemini to Groq.** 
*Why?* The Google Gemini API was consistently hitting strict Free Tier rate limits (e.g., 20 requests per day for certain models), causing the agent to crash. Groq provides a significantly higher free-tier limit, blazing fast inference speeds, and excellent reasoning capabilities via the `llama-3.3-70b-versatile` model. 

---

## 🚀 Quick Start Guide

### Step 1: Get a Groq API Key (Free)
1. Visit the Groq Console: [https://console.groq.com/keys](https://console.groq.com/keys)
2. Sign in or create an account.
3. Click "Create API Key" and copy the key (it should start with `gsk_`).

### Step 2: Configure the Environment
In the `dscribe_agent` directory, locate or create the `.env` file and add your Groq API key:
```env
GROQ_API_KEY=gsk_your_actual_api_key_here
```

### Step 3: Install Dependencies
Ensure you have Python 3.8+ installed. Install the required Python packages:
```bash
pip install -r requirements.txt
```

*(Note: If you plan on processing scanned PDFs instead of text PDFs, you will also need to install [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) on your system).*

### Step 4: Run the Agent
To run the agent on a sample patient directory:
```bash
python main.py --patient_dir patients/patient_2
```
This will:
1. Extract the text from the patient's PDFs.
2. Run the agentic loop (Extracting data, auditing it, writing the draft, and verifying it).
3. Save the final discharge summary and reasoning trace to the `output/` folder.

To test the API key without running the full agent:
```bash
python validate_key.py
```

### Step 5: Launch the Web Dashboard (Optional)
If you prefer a graphical interface over the command line, you can launch the built-in web dashboard:
```bash
python dashboard_server.py
```
Then, open your web browser and navigate to: **[http://localhost:5000](http://localhost:5000)**

This dashboard provides a beautiful UI to run the agent, view traces, and review the generated discharge summaries interactively.

---

## 📂 Understanding the Codebase

### Core Execution
- `main.py`: The entry point. Handles PDF extraction, launches the agent, and saves the output.
- `agent.py`: The core agentic loop. It orchestrates the process of extracting, auditing, drafting, and verifying clinical data.
- `llm_client.py`: The connection layer to the Groq API. It includes robust retry logic to handle rate limits seamlessly.
- `config.py`: Centralized configuration settings (API keys, models, paths).
- `tools.py`: Clinical tools available to the AI (e.g., flagging issues, cross-referencing labs, checking drug interactions).

### The Learning Loop (Part 2)
DScribe is capable of learning from clinician corrections! 
- `learning.py`: Manages the reward calculation and memory storage.
- `simulated_reviewer.py`: A simulated clinician that applies deterministic edits to the agent's draft.
- `correction_memory.json`: The database where the agent's learned lessons are stored.

To test the learning loop mechanism:
```bash
python test_part2.py
```
You will see the agent generate a draft, receive corrections from the reviewer, and score a reward based on how well it did. Over multiple runs, the reward will approach `1.0` as the agent proactively applies its learned lessons.

---

## 🛠️ Troubleshooting

**Error: "GROQ_API_KEY not found"**
Make sure your `.env` file is in the same directory as `main.py` and contains `GROQ_API_KEY=gsk_...`. Avoid putting quotes around the key or spaces around the `=` sign.

**Error: HTTP Error 401 (Unauthorized)**
Your API key is incorrect or invalid. Generate a new one from the Groq console.

**Error: "Groq limit or busy... Retrying"**
This is normal! Groq has rate limits, but the `llm_client.py` is programmed to pause and automatically retry. Let it run and it will eventually complete the task.

**Error: "TesseractNotFoundError"**
If you are using OCR, ensure Tesseract is installed and the `TESSERACT_CMD` path in `config.py` points to your `tesseract.exe` file.

---

*Powered by Groq & LLaMA 3*
