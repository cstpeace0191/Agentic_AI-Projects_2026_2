"""두 번째 MCP Server: 메모 저장 (부수효과가 있는 도구)"""
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

mcp = MCPServer("memo-server")
MEMOS: list[str] = []


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False,
                                      destructiveHint=False))
def save_memo(text: str) -> str:
    """메모를 저장한다."""
    MEMOS.append(text)
    return f"저장됨 (총 {len(MEMOS)}개)"


if __name__ == "__main__":
    mcp.run()
