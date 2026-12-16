import os

import httpx
from langchain_core.messages import SystemMessage
from langchain_anthropic import ChatAnthropic
from langgraph.graph import START, StateGraph, MessagesState
from langgraph.prebuilt import tools_condition, ToolNode


def add(a: int, b: int) -> int:
    """Adds a and b.

    Args:
        a: first int
        b: second int
    """
    return a + b


def multiply(a: int, b: int) -> int:
    """Multiplies a and b.

    Args:
        a: first int
        b: second int
    """
    return a * b


def divide(a: int, b: int) -> float:
    """Divides a by b.

    Args:
        a: first int
        b: second int
    """
    return a / b


# --- GitHub tools (read-only) ---

GITHUB_API = "https://api.github.com"


def _github_get(path: str, params: dict | None = None):
    """GET a GitHub REST API path. Uses GITHUB_TOKEN if set (needed for private repos)."""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = httpx.get(f"{GITHUB_API}{path}", headers=headers, params=params, timeout=20)
    if resp.status_code == 404:
        raise ValueError(f"Not found: {path}. Check the repo name, or set GITHUB_TOKEN for private repos.")
    if resp.status_code == 403 and resp.headers.get("x-ratelimit-remaining") == "0":
        raise ValueError("GitHub rate limit reached. Set GITHUB_TOKEN to raise it.")
    resp.raise_for_status()
    return resp.json()


def list_issues(repo: str, state: str = "open", limit: int = 10) -> list[dict]:
    """Lists issues (not pull requests) in a GitHub repository.

    Args:
        repo: repository as "owner/name", e.g. "langchain-ai/langgraph"
        state: "open", "closed" or "all"
        limit: maximum number of issues to return (1-50)
    """
    limit = max(1, min(limit, 50))
    issues = []
    page = 1
    # The issues endpoint also returns PRs, so page until we have enough real issues
    while len(issues) < limit and page <= 5:
        items = _github_get(
            f"/repos/{repo}/issues",
            {"state": state, "per_page": 50, "page": page},
        )
        if not items:
            break
        for i in items:
            if "pull_request" in i:
                continue
            issues.append(
                {
                    "number": i["number"],
                    "title": i["title"],
                    "state": i["state"],
                    "author": i["user"]["login"],
                    "labels": [label["name"] for label in i["labels"]],
                    "comments": i["comments"],
                    "created_at": i["created_at"],
                    "url": i["html_url"],
                }
            )
        page += 1
    return issues[:limit]


def list_pull_requests(repo: str, state: str = "open", limit: int = 10) -> list[dict]:
    """Lists pull requests in a GitHub repository.

    Args:
        repo: repository as "owner/name", e.g. "langchain-ai/langgraph"
        state: "open", "closed" or "all"
        limit: maximum number of pull requests to return (1-50)
    """
    limit = max(1, min(limit, 50))
    prs = _github_get(f"/repos/{repo}/pulls", {"state": state, "per_page": limit})
    return [
        {
            "number": p["number"],
            "title": p["title"],
            "state": p["state"],
            "draft": p["draft"],
            "author": p["user"]["login"],
            "from_branch": p["head"]["label"],
            "to_branch": p["base"]["ref"],
            "created_at": p["created_at"],
            "merged_at": p["merged_at"],
            "url": p["html_url"],
        }
        for p in prs
    ]


def get_issue_or_pr(repo: str, number: int) -> dict:
    """Gets one issue or pull request with its description and latest comments.

    Args:
        repo: repository as "owner/name", e.g. "langchain-ai/langgraph"
        number: the issue or pull request number
    """
    item = _github_get(f"/repos/{repo}/issues/{number}")
    comments = []
    if item["comments"]:
        # Fetch the last page of comments so we get the most recent ones
        last_page = (item["comments"] - 1) // 30 + 1
        raw = _github_get(
            f"/repos/{repo}/issues/{number}/comments",
            {"per_page": 30, "page": last_page},
        )
        comments = [
            {"author": c["user"]["login"], "created_at": c["created_at"], "body": (c["body"] or "")[:1500]}
            for c in raw[-10:]
        ]
    return {
        "number": item["number"],
        "kind": "pull_request" if "pull_request" in item else "issue",
        "title": item["title"],
        "state": item["state"],
        "author": item["user"]["login"],
        "labels": [label["name"] for label in item["labels"]],
        "created_at": item["created_at"],
        "body": (item["body"] or "")[:4000],
        "total_comments": item["comments"],
        "latest_comments": comments,
        "url": item["html_url"],
    }


tools = [add, multiply, divide, list_issues, list_pull_requests, get_issue_or_pr]

# The model reads ANTHROPIC_API_KEY from the environment.
# No temperature argument: claude-haiku-5-5 rejects it.
llm = ChatAnthropic(model="claude-haiku-5-5")
llm_with_tools = llm.bind_tools(tools)

sys_msg = SystemMessage(
    content=(
        "You are a helpful assistant that performs arithmetic and answers questions "
        "about GitHub repositories. Use the GitHub tools to read issues and pull "
        "requests, then summarize them clearly: group related items, mention numbers "
        "and authors, and link to the items when useful. If a repository can't be "
        "found, say so and suggest checking the name or setting GITHUB_TOKEN."
    )
)


def assistant(state: MessagesState):
    return {"messages": [llm_with_tools.invoke([sys_msg] + state["messages"])]}


builder = StateGraph(MessagesState)
builder.add_node("assistant", assistant)
# handle_tool_errors: a failing tool (bad repo name, rate limit, divide by zero)
# returns its error to the model instead of crashing the run
builder.add_node("tools", ToolNode(tools, handle_tool_errors=True))
builder.add_edge(START, "assistant")
builder.add_conditional_edges("assistant", tools_condition)
builder.add_edge("tools", "assistant")

# No checkpointer here: the Agent Server adds persistence
graph = builder.compile()
