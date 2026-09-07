import urllib3
import click

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from config import get_profile, load_config


@click.group()
def main():
    pass


@main.command()
@click.option("--profile", default=None, help="Profile name (default: from config.yaml)")
@click.option("--source", default=None, help="Run one source only, e.g. --source remoteok")
@click.option("--test", is_flag=True, help="Dry run — 3 results per source, no DB writes")
@click.option("--refresh", is_flag=True, help="Bypass cache and re-fetch all sources")
@click.option("--include-experimental", is_flag=True, help="Also run experimental-tier sources")
@click.option("--historical", is_flag=True, help="Date-range fetch with quota confirmation gate")
def search(profile, source, test, refresh, include_experimental, historical):
    """Fetch jobs from all passive sources (and discover companies via active sources)."""
    from run import run_search

    config = load_config()
    active_profile = get_profile(config, profile)

    if historical:
        click.echo("--historical not yet implemented.")
        return

    run_search(
        config=config,
        profile=active_profile,
        source_filter=source,
        test=test,
        refresh=refresh,
        include_experimental=include_experimental,
    )
