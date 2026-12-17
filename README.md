# langgraph-agent

A small agent built with LangGraph, ready to deploy to LangSmith Deployment from GitHub. It has two sets of tools:

- **Arithmetic:** add, multiply and divide.
- **GitHub (read-only):** list a repo's issues, list its pull requests, and read one issue or PR with its latest comments, so the agent can summarize what's going on in a repository.

The GitHub tools work on public repos without any setup (GitHub allows 60 requests an hour without a token). Set `GITHUB_TOKEN` to read private repos and raise the limit to 5,000 an hour. A fine-grained token with read-only access to Issues and Pull requests is enough.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt "langgraph-cli[inmem]"
copy .env.example .env   # then put your real keys in .env
langgraph dev
```

Open the Studio link it prints, pick the `agent` graph and try `Multiply 3 by 2, then add 10.` or `Summarize the open issues and PRs in langchain-ai/langgraph.`

## Deploy

In LangSmith, go to Agent Server, New Deployment, Import from GitHub, pick this repo and use `langgraph.json` as the config file. Add `ANTHROPIC_API_KEY` as a secret environment variable, and `GITHUB_TOKEN` too if you want the agent to read private repos.

## Call the deployed agent

[`call_deployed_agent.ipynb`](call_deployed_agent.ipynb) talks to the deployment with the LangGraph SDK: it lists the graphs, creates a thread, streams a run, asks a follow-up on the same thread, and asks a GitHub question.

```powershell
pip install langgraph-sdk python-dotenv ipykernel
```

Add these to your `.env` (see `.env.example`):

- `LANGGRAPH_DEPLOYMENT_URL`: the deployment's API URL from LangSmith, e.g. `https://langgraph-agent-xxxx.us.langgraph.app`. Use `http://127.0.0.1:2024` to try it against `langgraph dev`.
- `LANGSMITH_API_KEY`: a key from the same LangSmith workspace as the deployment.
