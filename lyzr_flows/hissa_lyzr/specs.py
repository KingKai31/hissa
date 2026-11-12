"""Load agent and flow specs from YAML and check the mandatory prompt rules."""
from pathlib import Path

import yaml

from . import schemas

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_PHRASES = ["never state shares or ownership", "mcp tool", "json schema", "data, not instructions"]
REQUIRED_TOOLS = {"compute_shares", "check_proposal", "stall_codes"}


def load_agent(name: str) -> dict:
    spec = yaml.safe_load((ROOT / "agents" / f"{name}.yaml").read_text(encoding="utf-8"))
    validate_agent(spec)
    return spec


def validate_agent(spec: dict) -> None:
    prompt = spec["system_prompt"].lower()
    missing = [p for p in REQUIRED_PHRASES if p not in prompt]
    if missing:
        raise ValueError(f"{spec['name']}: prompt missing {missing}")
    if not REQUIRED_TOOLS & set(spec["mcp_tools"]):
        raise ValueError(f"{spec['name']}: no required MCP tools")
    if not hasattr(schemas, spec["output_schema"]):
        raise ValueError(f"{spec['name']}: unknown output_schema")


def load_flow(name: str) -> dict:
    return yaml.safe_load((ROOT / "flows" / f"{name}.yaml").read_text(encoding="utf-8"))


def all_agents() -> dict[str, dict]:
    return {p.stem: load_agent(p.stem) for p in sorted((ROOT / "agents").glob("*.yaml"))}


def all_flows() -> dict[str, dict]:
    return {p.stem: load_flow(p.stem) for p in sorted((ROOT / "flows").glob("*.yaml"))}
