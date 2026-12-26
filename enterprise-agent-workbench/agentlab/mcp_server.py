"""Optional local read-only MCP server. The host supplies trusted caller identity."""
import os
from mcp.server.fastmcp import FastMCP
from .security import Principal
from .tools import identity_lookup

mcp = FastMCP("synthetic-nhi-lookup")


@mcp.tool()
def lookup_workload(workload: str) -> dict:
    """Look up a synthetic workload within the identity fixed by the local host."""
    # The model cannot select its tenant, subject or role via tool arguments.
    principal = Principal(os.environ["MCP_TENANT"], os.environ["MCP_SUBJECT"],
                          tuple(os.environ["MCP_ROLES"].split(",")))
    return identity_lookup(principal, workload)


if __name__ == "__main__":
    mcp.run(transport="stdio")
