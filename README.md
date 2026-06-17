# 🔍 Fact-Check Agent

A deployed web app that automatically extracts verifiable claims from a PDF and checks them against live web data using Claude AI.

## Live Demo
👉 **[Deployed App](https://your-app.streamlit.app)** ← replace with your Streamlit Cloud URL

## What it does

1. **Extract** — Identifies specific claims (stats, dates, financial/technical figures) from any uploaded PDF
2. **Verify** — Uses Claude's web search tool to cross-reference claims against live data
3. **Report** — Flags each claim as:
   - ✅ **VERIFIED** — matches current data
   - ⚠️ **INACCURATE** — outdated or partially wrong
   - ❌ **FALSE** — no evidence found / clearly wrong

## Tech Stack

- **Frontend**: Streamlit
- **AI**: Anthropic Claude (`claude-sonnet-4-6`) with built-in web search tool
- **PDF parsing**: pdfplumber
- **Deployment**: Streamlit Community Cloud

## Setup & Local Run

```bash
git clone https://github.com/your-username/factcheck-agent
cd factcheck-agent
pip install -r requirements.txt
streamlit run app.py
```

Enter your [Anthropic API key](https://console.anthropic.com) in the sidebar when the app opens.

## Deployment (Streamlit Cloud)

1. Push this repo to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Connect your GitHub repo
4. Set **Main file path** to `app.py`
5. Deploy — no secrets needed (users enter their own API key)

## Architecture

```
PDF Upload → pdfplumber text extraction
         → Claude: extract structured claims (JSON)
         → For each claim: Claude + web_search tool → verdict
         → Display color-coded report
```

## Evaluation Criteria

The app is designed to catch "trap documents" with intentional lies:
- Outdated statistics get flagged as INACCURATE with the correct current figure
- Fabricated numbers get flagged as FALSE with an explanation
- Correct facts are confirmed as VERIFIED with source hints
