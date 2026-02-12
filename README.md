# LangChain Sandbox Demo

Demonstrates LangChain's approach to sandboxing for AI agents — native isolation with Pyodide + Deno, and the recommended Sandbox-as-Tool pattern.

## Files

- **`langchain_sandbox_demo.py`** — Native sandboxing demo (Pyodide + Deno). Shows basic execution, filesystem isolation, network isolation, data science in the sandbox, stateful sessions, and dangerous code containment.
- **`sandbox_as_tool_demo.py`** — Sandbox-as-Tool demo (Pattern 2, LangChain recommended). An AI agent (Grok) reasons on the host and delegates code execution to an isolated sandbox.
- **`langchain-sandboxing-blog.md`** — Blog post covering LangChain's sandboxing approaches.

## Requirements

```bash
# Install Deno (required for Pyodide sandbox)
curl -fsSL https://deno.land/install.sh | sh

# Install Python packages
pip install langchain-sandbox langchain-openai langgraph
```

## Usage

```bash
# Run the native sandbox demo (no API key needed)
python3 langchain_sandbox_demo.py

# Run the Sandbox-as-Tool demo (requires GROK_API_KEY)
export GROK_API_KEY="your-key-here"
python3 sandbox_as_tool_demo.py
```

## Architecture

```
PATTERN 2 — Sandbox as Tool (Recommended)

┌───────────────────────────┐
│          HOST             │
│  ┌─────────────────────┐  │
│  │     AI AGENT         │  │
│  │  LLM Reasoning      │  │
│  │  Tool Orchestration  │  │
│  │  API Keys HERE      │  │
│  └────────┬────────────┘  │
└───────────┼────────────────┘
            │ API Call
            ▼
┌───────────────────────────┐
│      SANDBOX (Isolated)   │
│  Isolated filesystem      │
│  No API keys              │
│  Disposable & stateless   │
└───────────────────────────┘
```
