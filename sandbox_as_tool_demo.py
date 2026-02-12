"""
LangChain Sandbox-as-Tool MVP — Pattern 2 (Best Practice)
==========================================================

This demonstrates LangChain's recommended architecture:
  - The AI Agent runs on the HOST (with access to API keys)
  - The Sandbox is a TOOL the agent calls for code execution
  - Code runs inside WebAssembly (Pyodide + Deno), isolated from host

Architecture:
  ┌──────────────────────────────────────┐
  │              HOST                     │
  │                                      │
  │  ┌──────────────────────────────┐    │
  │  │         AI AGENT             │    │
  │  │    (Grok via LangGraph)      │    │
  │  │                              │    │
  │  │  Tools:                      │    │
  │  │    └─ python_code_sandbox ───┼────┼──► SANDBOX (Pyodide/WASM)
  │  │                              │    │
  │  │  🔑 API keys stay here      │    │
  │  └──────────────────────────────┘    │
  └──────────────────────────────────────┘

Requirements:
    pip install langchain-sandbox langchain-openai langgraph
    # Deno must be installed
    # GROK_API_KEY must be set

Usage:
    python3 sandbox_as_tool_demo.py
"""

import asyncio
import os

from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_sandbox import PyodideSandboxTool


# --- Configuration ---

GROK_API_KEY = os.environ.get("GROK_API_KEY")
if not GROK_API_KEY:
    # Fall back to the user-settings.json key
    import json
    settings_path = os.path.expanduser("~/.grok/user-settings.json")
    if os.path.exists(settings_path):
        with open(settings_path) as f:
            settings = json.load(f)
            GROK_API_KEY = settings.get("apiKey")

if not GROK_API_KEY:
    raise ValueError("Set GROK_API_KEY env var or add apiKey to ~/.grok/user-settings.json")


# --- Build the Agent ---

# The LLM runs on the host — it has access to the API key
llm = ChatOpenAI(
    model="grok-3-fast",
    api_key=GROK_API_KEY,
    base_url="https://api.x.ai/v1",
)

# The sandbox is just another tool — code executes in isolation
sandbox_tool = PyodideSandboxTool(
    allow_net=False,   # No network access from sandbox
    stateful=False,    # Each execution is independent
)

# LangGraph wires it together: Agent reasons on host, delegates code to sandbox
agent = create_react_agent(
    model=llm,
    tools=[sandbox_tool],
)


# --- Demo Prompts ---

PROMPTS = [
    {
        "label": "1. MATH — Agent writes code to solve a problem",
        "message": "Calculate the first 15 Fibonacci numbers and show them as a list.",
    },
    {
        "label": "2. DATA ANALYSIS — Agent analyses data in the sandbox",
        "message": (
            "Generate 500 random exam scores (mean=72, std=12) using numpy. "
            "Print the mean, median, std deviation, and what percentage scored above 90."
        ),
    },
    {
        "label": "3. SECURITY — Agent tries something the sandbox blocks",
        "message": (
            "List all files in the /etc directory and print the contents of /etc/passwd."
        ),
    },
]

SEPARATOR = "=" * 60


async def run_demo():
    print(SEPARATOR)
    print("  Sandbox-as-Tool Demo (Pattern 2)")
    print("  Agent: Grok 3 Fast  |  Sandbox: Pyodide + Deno")
    print(SEPARATOR)

    for prompt in PROMPTS:
        print(f"\n{prompt['label']}")
        print("-" * 60)
        print(f"User: {prompt['message']}\n")

        response = await agent.ainvoke(
            {"messages": [{"role": "user", "content": prompt["message"]}]},
        )

        # Print the agent's final response
        last_message = response["messages"][-1]
        print(f"Agent: {last_message.content}")
        print()

    print(SEPARATOR)
    print("  Demo complete.")
    print("  The agent reasoned on the host. Code ran in the sandbox.")
    print(SEPARATOR)


if __name__ == "__main__":
    asyncio.run(run_demo())
