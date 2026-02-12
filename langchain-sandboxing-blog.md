# LangChain's Approach To Sandboxing — Native Isolation vs Docker Containers

## When AI Agents Execute Code, The Sandbox Becomes The Security Boundary

In my previous post on LangChain Deep Agents, I touched on how Deep Agents follow a "trust the LLM" model — the agent can do anything its tools allow. But that raises an obvious question…

**Where exactly are the boundaries enforced?**

The answer is sandboxing. And LangChain has taken two quite distinct approaches to it. One native, one container-based. Both worth understanding.

---

### Why Sandboxing Matters For AI Agents

Strong LLMs already show impressive agentic behaviour when given a code sandbox — essentially a virtual computer they can fully explore. The moment an AI Agent can write and execute code, you need isolation. Not optional. Not nice-to-have.

> **Sandboxing is the logical next step in agentic AI — secure environments for running and testing code that enable practical task completion.**

Without sandboxing, a single hallucinated `rm -rf /` or a prompt injection that exfiltrates environment variables becomes a real risk. The sandbox is what stands between an autonomous agent and your production filesystem.

---

### Approach 1 — Native Sandboxing With Pyodide & Deno

LangChain's first approach was `langchain-sandbox`, a lightweight native solution requiring **no Docker, no remote servers**.

The architecture is clever. It uses **Pyodide** (Python compiled to WebAssembly) running inside **Deno** (a secure JavaScript runtime). Two layers of isolation:

- **Pyodide** runs Python code inside a WebAssembly boundary — it cannot directly access the host operating system
- **Deno** wraps that in its own permission system — no filesystem or network access unless explicitly granted

```
┌─────────────────────────────────────────────────┐
│                  HOST (macOS)                    │
│                                                  │
│  ┌─────────────────────────────────────────────┐ │
│  │              DENO RUNTIME                   │ │
│  │        (Secure JS/TS Runtime)               │ │
│  │   ┌ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┐ │ │
│  │     Permission Boundary                     │ │
│  │   │  --allow-net    (off by default)      │ │ │
│  │      --allow-read   (off by default)        │ │
│  │   │  --allow-write  (off by default)      │ │ │
│  │    ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─  │ │
│  │                                             │ │
│  │   ┌───────────────────────────────────────┐ │ │
│  │   │         WEBASSEMBLY SANDBOX           │ │ │
│  │   │                                       │ │ │
│  │   │   ┌───────────────────────────────┐   │ │ │
│  │   │   │           PYODIDE             │   │ │ │
│  │   │   │    (Python 3.12 in WASM)      │   │ │ │
│  │   │   │                               │   │ │ │
│  │   │   │   ┌───────────────────────┐   │   │ │ │
│  │   │   │   │   YOUR PYTHON CODE    │   │   │ │ │
│  │   │   │   │                       │   │   │ │ │
│  │   │   │   │  numpy, pandas, etc.  │   │   │ │ │
│  │   │   │   └───────────────────────┘   │   │ │ │
│  │   │   │                               │   │ │ │
│  │   │   │  ✗ No subprocess              │   │ │ │
│  │   │   │  ✗ No os.system               │   │ │ │
│  │   │   │  ✗ No host filesystem         │   │ │ │
│  │   │   └───────────────────────────────┘   │ │ │
│  │   │                                       │ │ │
│  │   └───────────────────────────────────────┘ │ │
│  │                                             │ │
│  └─────────────────────────────────────────────┘ │
│                                                  │
│  Host filesystem, network, processes             │
│  ──────────────────────────────────              │
│  Fully isolated from sandboxed code              │
└─────────────────────────────────────────────────┘
```

```python
from langchain_sandbox import PyodideSandbox

sandbox = PyodideSandbox(allow_net=True)
result = await sandbox.execute("print('Hello from the sandbox!')")
```

What I find interesting here is the simplicity. You get a `PyodideSandbox` object, you call `execute()`, and the code runs in isolation. The `allow_net` flag controls whether the sandboxed code can make network requests.

It integrates directly as a LangGraph tool:

```python
from langgraph.prebuilt import create_react_agent
from langchain_sandbox import PyodideSandboxTool

tool = PyodideSandboxTool(allow_net=True)
agent = create_react_agent(
    "anthropic:claude-sonnet-4-20250514",
    tools=[tool],
)
```

The sandbox also supports **stateful sessions** — variables persist across executions, which is important for iterative coding tasks where the agent builds on previous results.

**However**, and this is important — `langchain-sandbox` is now deprecated. LangChain explicitly states they no longer recommend it for production use. The isolation is application-level (WebAssembly runtime), not OS-level. For production workloads, they point you towards container-based solutions.

---

### Approach 2 — Container-Based Sandboxing Via Providers

This is where LangChain's Deep Agents framework comes in. Rather than building their own container solution, LangChain integrates with **third-party sandbox providers**:

| Provider | Isolation Tech | Cold Start |
|----------|---------------|------------|
| **Modal** | gVisor containers | Sub-second |
| **Daytona** | Docker (Kata optional) | ~90ms |
| **Runloop** | Disposable dev boxes | Varies |

The abstraction is clean. All providers implement a `BaseSandbox` class with a single `execute()` method. Every filesystem operation — `ls`, `read_file`, `write_file`, `edit_file`, `glob`, `grep` — is constructed on top of that single primitive.

```bash
uvx deepagents-cli --sandbox modal --sandbox-setup ./setup.sh
uvx deepagents-cli --sandbox daytona
```

What I like about this approach is the separation of concerns. The agent logic lives in one place, the sandbox is a pluggable backend. You can swap from Modal to Daytona without touching your agent code.

---

### The Two Architectural Patterns

LangChain identifies two patterns for how agents connect to sandboxes, and I think this distinction is worth understanding:

**Pattern 1 — Agent IN Sandbox**

The agent itself runs inside the container. It has direct filesystem access, which mirrors local development. But credentials must live inside the sandbox, and updating the agent means rebuilding the container.

**Pattern 2 — Sandbox as Tool (Recommended)**

The agent runs on the host. Code execution is delegated to the sandbox via API calls. API keys stay outside the sandbox. Agent code can be updated instantly. Supports parallel execution across multiple sandboxes.

```
PATTERN 1 — Agent IN Sandbox          PATTERN 2 — Sandbox as Tool (Recommended)
─────────────────────────────          ──────────────────────────────────────────

┌───────────────────────────┐          ┌───────────────────────────┐
│        CONTAINER          │          │          HOST             │
│                           │          │                           │
│  ┌─────────────────────┐  │          │  ┌─────────────────────┐  │
│  │     AI AGENT         │  │          │  │     AI AGENT         │  │
│  │                     │  │          │  │                     │  │
│  │  LLM Reasoning      │  │          │  │  LLM Reasoning      │  │
│  │  Planning            │  │          │  │  Planning            │  │
│  │  Tool Orchestration  │  │          │  │  Tool Orchestration  │  │
│  │                     │  │          │  │                     │  │
│  │  🔑 API Keys HERE   │  │          │  │  🔑 API Keys HERE   │  │
│  └────────┬────────────┘  │          │  └────────┬────────────┘  │
│           │                │          │           │                │
│           ▼                │          └───────────┼────────────────┘
│  ┌─────────────────────┐  │                      │
│  │  CODE EXECUTION     │  │                      │ API Call
│  │                     │  │                      │
│  │  Direct filesystem  │  │                      ▼
│  │  access             │  │          ┌───────────────────────────┐
│  └─────────────────────┘  │          │      SANDBOX (Remote)     │
│                           │          │                           │
└───────────────────────────┘          │  ┌─────────────────────┐  │
                                       │  │  CODE EXECUTION     │  │
                                       │  │                     │  │
                                       │  │  Isolated filesystem │  │
                                       │  │  No API keys         │  │
                                       │  └─────────────────────┘  │
                                       │                           │
                                       │  Disposable & stateless   │
                                       └───────────────────────────┘

TRADE-OFFS                             TRADE-OFFS
──────────                             ──────────
✓ Direct filesystem access             ✓ API keys stay on host
✓ Mirrors local development            ✓ Agent updates without rebuild
✗ Credentials inside sandbox           ✓ Parallel sandbox execution
✗ Rebuild container to update agent    ✓ Sandbox is disposable
✗ Harder to secure                     ✗ Network latency per call
```

> **LangChain recommends Pattern 2 — the Sandbox as Tool approach.**

This makes sense. You want the agent's reasoning and orchestration capabilities close to your infrastructure, but the untrusted code execution isolated and disposable.

---

### How Does This Compare To Anthropic?

It is worth noting how Anthropic approaches the same problem, since LangChain acknowledges being heavily influenced by Claude Code.

Anthropic uses **OS-level primitives** — `bubblewrap` on Linux and `seatbelt` on macOS. These are kernel-enforced restrictions, not application-level boundaries. Network traffic is forced through a proxy running outside the sandbox that filters requests against allowed domains.

| Aspect | LangChain (Native) | LangChain (Containers) | Anthropic |
|--------|-------------------|----------------------|-----------|
| **Isolation** | WebAssembly runtime | Docker/gVisor/Kata | OS kernel primitives |
| **Filesystem** | Deno permissions | Container boundaries | Bind-mount restrictions |
| **Network** | `allow_net` flag | Container networking | Proxy-based filtering |
| **Docker required** | No | Yes (or cloud API) | No |

The key difference is depth of isolation. Anthropic's approach enforces both filesystem **and** network boundaries simultaneously at the OS level — because either restriction alone can be bypassed.

---

### How Sandbox-as-Tool Works In Practice

To make Pattern 2 concrete, here is how the data flows when an agent uses the sandbox as a tool:

```
    ┌─────────────────────────────────────────────────────┐
    │                    HOST MACHINE                      │
    │                                                     │
    │  ┌───────────────────────────────────────────────┐  │
    │  │              LANGGRAPH AGENT                   │  │
    │  │                                               │  │
    │  │  🔑 API keys stay here                        │  │
    │  │                                               │  │
    │  │  ┌─────────────┐     ┌──────────────────┐    │  │
    │  │  │  LLM Client  │────▶│  LLM API         │    │  │
    │  │  │             │◀────│  (Reasoning)      │    │  │
    │  │  └──────┬──────┘     └──────────────────┘    │  │
    │  │         │                                     │  │
    │  │         │ Agent decides:                      │  │
    │  │         │ "I need to run code"                │  │
    │  │         │                                     │  │
    │  │         ▼                                     │  │
    │  │  ┌─────────────────┐                          │  │
    │  │  │ python_code_    │    Tool Call              │  │
    │  │  │ sandbox         │─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┐   │  │
    │  │  │ (PyodideTool)   │                      │   │  │
    │  │  └─────────────────┘                      │   │  │
    │  │                                           │   │  │
    │  └───────────────────────────────────────────┼───┘  │
    │                                              │      │
    │  ┌───────────────────────────────────────────┼───┐  │
    │  │              SANDBOX (Isolated)            ▼   │  │
    │  │                                               │  │
    │  │   ┌───────────────────────────────────────┐   │  │
    │  │   │             PYODIDE (WASM)             │   │  │
    │  │   │                                       │   │  │
    │  │   │   Executes the agent's Python code    │   │  │
    │  │   │                                       │   │  │
    │  │   │   ✓ numpy, math, string ops           │   │  │
    │  │   │   ✗ No host filesystem                │   │  │
    │  │   │   ✗ No network (configurable)         │   │  │
    │  │   │   ✗ No subprocess / os.system         │   │  │
    │  │   │   ✗ No API keys visible               │   │  │
    │  │   │                                       │   │  │
    │  │   └───────────────────┬───────────────────┘   │  │
    │  │                       │                       │  │
    │  └───────────────────────┼───────────────────────┘  │
    │                          │                          │
    └──────────────────────────┼──────────────────────────┘
                               │
                               ▼
                        ┌─────────────┐
                        │   Result    │
                        │             │
                        │  stdout     │
                        │  stderr     │
                        │  status     │
                        └──────┬──────┘
                               │
                               ▼
                     Agent formats the
                     result and responds
                     to the user
```

The agent never shares credentials with the sandbox. Code goes in, results come out. That is the whole principle.

---

### Where Things Stand

LangChain's sandboxing strategy has evolved through three phases:

1. **Native isolation** with Pyodide + Deno — lightweight, no Docker needed, now deprecated
2. **Provider-based containers** via Deep Agents — Modal, Daytona, Runloop integrations
3. **Current recommendation** — use third-party sandbox APIs or LLM provider APIs for production

The trajectory is clear. The industry is moving towards **disposable, API-accessible sandbox environments** as a standard primitive for agentic AI. Whether that sandbox is a WebAssembly runtime, a Docker container, or a Firecracker microVM, the principle remains the same:

> **Let the agent reason freely. Let the sandbox enforce the boundaries.**

I think this is an important topic that warrants keeping a close eye on as agentic frameworks mature.

⭐️ Follow me on [LinkedIn](https://www.linkedin.com/in/cobusgreyling) for more on Agentic AI, LLMs and NLP.
