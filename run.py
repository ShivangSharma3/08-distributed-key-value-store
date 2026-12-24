"""Start a coordinator, three active replicas and a standby."""
import os
import subprocess
import sys

import uvicorn

from kvstore.ring import NAMES

if __name__ == "__main__":
    nodes = []
    try:
        for index, name in enumerate(NAMES):
            nodes.append(subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "kvstore.node:from_env", "--factory",
                 "--port", str(8301+index), "--log-level", "warning", "--no-access-log"],
                env={**os.environ, "NODE_DB": f"data/{name}.db"}
            ))
        uvicorn.run("core.main:app", port=8007, access_log=False)
    finally:
        for node in nodes:
            node.terminate()
        for node in nodes:
            node.wait()
