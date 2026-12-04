import os
import sys

from course_server import mcp

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.getenv("MCP_PORT", "8080"))

if __name__ == "__main__":
    print(f"Streamable HTTP MCP 서버 시작: http://127.0.0.1:{PORT}/mcp")
    mcp.run(transport="streamable-http", host="127.0.0.1", port=PORT)

