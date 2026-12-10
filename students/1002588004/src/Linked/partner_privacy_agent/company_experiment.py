"""Compatibility entry point for the company-policy comparison CLI."""
from linkedin_post_agent.company_experiment import ARMS, cli, compare, plan, run, summarize_pairs


if __name__ == "__main__":
    raise SystemExit(cli())
