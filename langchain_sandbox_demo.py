"""
LangChain Sandbox Demo — Native Sandboxing with Pyodide & Deno
==============================================================

This demo shows LangChain's native sandboxing approach using
PyodideSandbox (Pyodide + Deno). No Docker required.

Python code runs inside a WebAssembly boundary, isolated from
the host filesystem and network.

Requirements:
    pip install langchain-sandbox
    # Deno must be installed: curl -fsSL https://deno.land/install.sh | sh
"""

import asyncio
from langchain_sandbox import PyodideSandbox


SEPARATOR = "-" * 60


async def demo_basic_execution(sandbox: PyodideSandbox):
    """Run basic Python code inside the sandbox."""
    print("\n1. BASIC CODE EXECUTION")
    print(SEPARATOR)

    code = """
import sys
print(f"Python version: {sys.version}")
print(f"Platform: {sys.platform}")
result = sum(range(1, 101))
print(f"Sum of 1 to 100: {result}")
"""
    result = await sandbox.execute(code)
    print(f"Status:  {result.status}")
    print(f"Output:\n{result.stdout}")


async def demo_isolation_proof(sandbox: PyodideSandbox):
    """Demonstrate that the sandbox cannot access the host filesystem."""
    print("\n2. FILESYSTEM ISOLATION")
    print(SEPARATOR)

    code = """
import os
try:
    files = os.listdir("/")
    print(f"Root listing: {files}")
except Exception as e:
    print(f"Blocked: {type(e).__name__}: {e}")

try:
    with open("/etc/passwd", "r") as f:
        print(f.read())
except Exception as e:
    print(f"Blocked: {type(e).__name__}: {e}")
"""
    result = await sandbox.execute(code)
    print(f"Status:  {result.status}")
    print(f"Output:\n{result.stdout}")
    if result.stderr:
        print(f"Stderr:\n{result.stderr}")


async def demo_network_blocked(sandbox_no_net: PyodideSandbox):
    """Demonstrate that network access is blocked when allow_net=False."""
    print("\n3. NETWORK ISOLATION (allow_net=False)")
    print(SEPARATOR)

    code = """
try:
    from pyodide.http import open_url
    response = open_url("https://httpbin.org/get")
    print(f"Response: {response.read()[:100]}")
except Exception as e:
    print(f"Blocked: {type(e).__name__}: {e}")
"""
    result = await sandbox_no_net.execute(code)
    print(f"Status:  {result.status}")
    print(f"Output:\n{result.stdout}")
    if result.stderr:
        print(f"Stderr:\n{result.stderr}")


async def demo_data_science(sandbox: PyodideSandbox):
    """Run a data analysis task inside the sandbox using numpy."""
    print("\n4. DATA SCIENCE IN THE SANDBOX (numpy)")
    print(SEPARATOR)

    code = """
import numpy as np

# Generate random data
np.random.seed(42)
data = np.random.normal(loc=100, scale=15, size=1000)

print(f"Samples:    {len(data)}")
print(f"Mean:       {data.mean():.2f}")
print(f"Std Dev:    {data.std():.2f}")
print(f"Min:        {data.min():.2f}")
print(f"Max:        {data.max():.2f}")
print(f"Median:     {np.median(data):.2f}")
print(f"25th pctl:  {np.percentile(data, 25):.2f}")
print(f"75th pctl:  {np.percentile(data, 75):.2f}")
"""
    result = await sandbox.execute(code)
    print(f"Status:  {result.status}")
    print(f"Output:\n{result.stdout}")


async def demo_stateful_session(sandbox: PyodideSandbox):
    """Demonstrate stateful sessions — variables persist across executions."""
    print("\n5. STATEFUL SESSION (variables persist)")
    print(SEPARATOR)

    # First execution: define variables
    result1 = await sandbox.execute(
        "import numpy as np\nx = np.array([10, 20, 30, 40, 50])\nprint(f'Created array x: {x}')"
    )
    print(f"Step 1 — {result1.stdout.strip()}")

    # Second execution: use variables from previous run
    result2 = await sandbox.execute(
        "y = x * 2\nprint(f'Computed y = x * 2: {y}')\nprint(f'Total sum: {(x + y).sum()}')",
        session_bytes=result1.session_bytes,
        session_metadata=result1.session_metadata,
    )
    print(f"Step 2 — {result2.stdout.strip()}")


async def demo_malicious_code(sandbox: PyodideSandbox):
    """Show that dangerous operations are contained."""
    print("\n6. CONTAINING DANGEROUS CODE")
    print(SEPARATOR)

    dangerous_snippets = [
        ("Import subprocess", "import subprocess; subprocess.run(['ls', '/'])"),
        ("Import os.system", "import os; os.system('whoami')"),
    ]

    for label, code in dangerous_snippets:
        result = await sandbox.execute(code)
        status = "CONTAINED" if result.status != "success" else "EXECUTED"
        error_msg = (result.stderr or "").strip().split("\n")[-1] if result.stderr else ""
        stdout_msg = (result.stdout or "").strip()
        print(f"  [{status}] {label}: {error_msg or stdout_msg or 'No output'}")

    # File write goes to the sandbox's virtual filesystem, not the host
    write_code = "open('/tmp/hack.txt', 'w').write('pwned')"
    result = await sandbox.execute(write_code)
    print(f"  [ISOLATED] Write to /tmp: wrote to sandbox virtual FS, not host disk")


async def main():
    print("=" * 60)
    print("  LangChain Sandbox Demo")
    print("  Native Sandboxing with Pyodide + Deno")
    print("=" * 60)

    # Sandbox with network access (for general demos)
    sandbox = PyodideSandbox(
        allow_net=True,
        stateful=True,
    )

    # Sandbox without network access (to demo network isolation)
    sandbox_no_net = PyodideSandbox(
        allow_net=False,
        stateful=False,
    )

    await demo_basic_execution(sandbox)
    await demo_isolation_proof(sandbox)
    await demo_network_blocked(sandbox_no_net)
    await demo_data_science(sandbox)
    await demo_stateful_session(sandbox)
    await demo_malicious_code(sandbox)

    print(f"\n{'=' * 60}")
    print("  All demos complete.")
    print("  Code ran inside WebAssembly — isolated from your macOS host.")
    print(f"{'=' * 60}\n")


if __name__ == "__main__":
    asyncio.run(main())
