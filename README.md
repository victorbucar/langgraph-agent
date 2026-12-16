# langgraph-agent

A small arithmetic agent built with LangGraph, based on module 1 of LangChain Academy. It can add, multiply and divide, and is ready to deploy to LangSmith Deployment from GitHub.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt "langgraph-cli[inmem]"
copy .env.example .env   # then put your real keys in .env
langgraph dev
```

Open the Studio link it prints, pick the `agent` graph and try `Multiply 3 by 2, then add 10.`

## Deploy

In LangSmith, go to Deployments, New Deployment, Import from GitHub, pick this repo and use `langgraph.json` as the config file. Add `ANTHROPIC_API_KEY` as a secret environment variable.
