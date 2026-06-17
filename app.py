import streamlit as st
import anthropic
import pdfplumber
import json
import tempfile
import os

st.set_page_config(
    page_title="Fact-Check Agent",
    page_icon="🔍",
    layout="wide"
)

st.markdown("""
<style>
.verified { background: #d4f0e8; border-left: 4px solid #02c39a; padding: 12px; border-radius: 4px; margin: 8px 0; }
.inaccurate { background: #fff3cd; border-left: 4px solid #f59e0b; padding: 12px; border-radius: 4px; margin: 8px 0; }
.false { background: #ffe0e0; border-left: 4px solid #ef4444; padding: 12px; border-radius: 4px; margin: 8px 0; }
.claim-text { font-weight: 600; font-size: 15px; }
.verdict-badge { display: inline-block; padding: 2px 10px; border-radius: 12px; font-size: 12px; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

st.title("🔍 Fact-Check Agent")
st.markdown("**Upload a PDF** to automatically extract claims and verify them against live web data.")

api_key = st.sidebar.text_input("Anthropic API Key", type="password", help="Enter your Anthropic API key")
st.sidebar.markdown("---")
st.sidebar.markdown("**How it works:**")
st.sidebar.markdown("1. 📄 Extract claims from PDF\n2. 🌐 Search live web for verification\n3. 🏷️ Flag as Verified / Inaccurate / False")

uploaded_file = st.file_uploader("Upload PDF", type=["pdf"])

def extract_text_from_pdf(file) -> str:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(file.read())
        tmp_path = tmp.name
    text = ""
    with pdfplumber.open(tmp_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    os.unlink(tmp_path)
    return text

def extract_claims(client: anthropic.Anthropic, text: str) -> list[dict]:
    prompt = f"""You are a fact-checking assistant. Extract all specific verifiable claims from the text below.
Focus on: statistics, percentages, dates, financial figures, technical figures, named data points, rankings, and factual assertions.

Return ONLY a JSON array with no preamble or markdown. Each object must have:
- "claim": the exact claim as stated
- "context": one sentence of surrounding context

Text:
{text[:8000]}

Return ONLY valid JSON array."""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = response.content[0].text.strip()
    raw = raw.replace("```json", "").replace("```", "").strip()
    return json.loads(raw)

def verify_claims(client: anthropic.Anthropic, claims: list[dict]) -> list[dict]:
    results = []
    for i, claim_obj in enumerate(claims):
        claim = claim_obj["claim"]
        context = claim_obj.get("context", "")

        prompt = f"""You are a fact-checker. Verify the following claim using your knowledge and web search.

Claim: "{claim}"
Context: {context}

Search the web for current, accurate information about this claim.
Then respond with ONLY a JSON object (no preamble, no markdown) with:
- "verdict": one of "VERIFIED", "INACCURATE", or "FALSE"
  - VERIFIED: claim matches current data
  - INACCURATE: claim is partially wrong or outdated
  - FALSE: claim is clearly wrong or fabricated
- "explanation": 1-2 sentences explaining your verdict
- "correct_fact": the accurate current information (if INACCURATE or FALSE), or "" if VERIFIED
- "source_hint": a credible source or reference that supports your verdict"""

        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=500,
            tools=[{"type": "web_search_20250305", "name": "web_search"}],
            messages=[{"role": "user", "content": prompt}]
        )

        # Extract text from response (may include tool use blocks)
        result_text = ""
        for block in response.content:
            if hasattr(block, "text"):
                result_text += block.text

        try:
            clean = result_text.strip().replace("```json", "").replace("```", "").strip()
            # Find first { and last } to extract JSON
            start = clean.find("{")
            end = clean.rfind("}") + 1
            if start != -1 and end > start:
                clean = clean[start:end]
            result = json.loads(clean)
        except Exception:
            result = {
                "verdict": "FALSE",
                "explanation": "Could not verify this claim.",
                "correct_fact": "",
                "source_hint": ""
            }

        results.append({
            "claim": claim,
            "context": context,
            **result
        })
    return results

def render_results(results: list[dict]):
    verified = [r for r in results if r.get("verdict") == "VERIFIED"]
    inaccurate = [r for r in results if r.get("verdict") == "INACCURATE"]
    false_claims = [r for r in results if r.get("verdict") == "FALSE"]

    col1, col2, col3 = st.columns(3)
    col1.metric("✅ Verified", len(verified))
    col2.metric("⚠️ Inaccurate", len(inaccurate))
    col3.metric("❌ False", len(false_claims))

    st.markdown("---")

    for r in results:
        verdict = r.get("verdict", "FALSE")
        cls = {"VERIFIED": "verified", "INACCURATE": "inaccurate", "FALSE": "false"}.get(verdict, "false")
        icon = {"VERIFIED": "✅", "INACCURATE": "⚠️", "FALSE": "❌"}.get(verdict, "❌")

        st.markdown(f"""
<div class="{cls}">
  <span class="claim-text">"{r['claim']}"</span><br>
  <strong>{icon} {verdict}</strong><br>
  <span>{r.get('explanation', '')}</span>
  {"<br><strong>Correct fact:</strong> " + r['correct_fact'] if r.get('correct_fact') else ""}
  {"<br><em>Source: " + r['source_hint'] + "</em>" if r.get('source_hint') else ""}
</div>
""", unsafe_allow_html=True)

if uploaded_file and api_key:
    if st.button("🚀 Run Fact-Check", type="primary"):
        client = anthropic.Anthropic(api_key=api_key)

        with st.spinner("📄 Extracting text from PDF..."):
            text = extract_text_from_pdf(uploaded_file)

        if not text.strip():
            st.error("Could not extract text from this PDF.")
        else:
            with st.expander("📝 Extracted Text (preview)"):
                st.text(text[:1500] + ("..." if len(text) > 1500 else ""))

            with st.spinner("🔍 Identifying claims..."):
                try:
                    claims = extract_claims(client, text)
                    st.success(f"Found **{len(claims)} claims** to verify")
                except Exception as e:
                    st.error(f"Error extracting claims: {e}")
                    claims = []

            if claims:
                with st.spinner(f"🌐 Verifying {len(claims)} claims against live web data..."):
                    progress = st.progress(0)
                    results = []
                    for i, claim_obj in enumerate(claims):
                        result = verify_claims(client, [claim_obj])
                        results.extend(result)
                        progress.progress((i + 1) / len(claims))

                st.markdown("## 📊 Fact-Check Report")
                render_results(results)

elif uploaded_file and not api_key:
    st.warning("Please enter your Anthropic API key in the sidebar.")
elif not uploaded_file:
    st.info("👆 Upload a PDF to get started.")

st.markdown("---")
st.markdown("<center><small>Fact-Check Agent · Built with Claude + Streamlit</small></center>", unsafe_allow_html=True)
