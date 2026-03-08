"""
bitchat-gateway CLI

Commands:
  scan     Scan for nearby bitchat BLE nodes
  run      Start the gateway bridge (mesh ↔ Nostr DVMs)
  status   Show gateway stats (jobs served, sats spent)
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys

import click

log = logging.getLogger("bitchat_gateway")


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    """bitchat-gateway: bridge the Bluetooth mesh to Nostr AI services."""
    _configure_logging(verbose)
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose


@cli.command()
@click.option("--timeout", default=10.0, show_default=True, help="Scan duration in seconds")
def scan(timeout: float) -> None:
    """Scan for nearby bitchat BLE nodes and print their addresses."""
    from .ble import scan_for_bitchat

    async def _run():
        nodes = await scan_for_bitchat(timeout=timeout)
        if not nodes:
            click.echo("No bitchat nodes found nearby.")
            return
        click.echo(f"Found {len(nodes)} bitchat node(s):\n")
        for n in nodes:
            click.echo(f"  {n['address']}  {n['name'] or '(unnamed)'}  RSSI={n['rssi']}")
        click.echo("\nSet BITCHAT_BLE_ADDRESS=<address> and run `bitchat-gateway run`.")

    asyncio.run(_run())


@cli.command("run")
@click.option(
    "--address",
    envvar="BITCHAT_BLE_ADDRESS",
    required=True,
    help="BLE address of the local bitchat node (or set BITCHAT_BLE_ADDRESS env var)",
)
@click.option(
    "--max-sat",
    envvar="GATEWAY_MAX_SAT",
    default=50,
    show_default=True,
    help="Max sats to pay per DVM job",
)
@click.option(
    "--free",
    "free_mode",
    envvar="GATEWAY_FREE",
    is_flag=True,
    default=False,
    help="Absorb all DVM costs (charity mode) — ignores requester's maxSatoshi cap",
)
@click.option(
    "--relay",
    "relays",
    multiple=True,
    help="Nostr relay URL (repeatable; defaults to damus/nos.lol/nostr.band)",
)
def run_gateway(address: str, max_sat: int, free_mode: bool, relays: tuple) -> None:
    """Start the gateway bridge. Connects to a bitchat BLE node and bridges
    incoming DVMQueryPackets to Nostr Data Vending Machines.

    Requires:
      NOSTR_NSEC or NOSTR_HEX_KEY  — gateway Nostr identity
      NWC_CONNECTION_STRING         — Lightning wallet for paying DVMs

    Example:

        bitchat-gateway scan
        export BITCHAT_BLE_ADDRESS=AA:BB:CC:DD:EE:FF
        export NOSTR_NSEC=nsec1...
        export NWC_CONNECTION_STRING=nostr+walletconnect://...
        bitchat-gateway run
    """
    from .bridge import GatewayBridge

    if not os.environ.get("NOSTR_NSEC") and not os.environ.get("NOSTR_HEX_KEY"):
        click.echo("Warning: NOSTR_NSEC / NOSTR_HEX_KEY not set — DVM calls will fail", err=True)

    bridge = GatewayBridge(
        ble_address=address,
        max_sat=max_sat,
        free_mode=free_mode,
        relays=list(relays) or None,
    )

    mode = "FREE (charity mode)" if free_mode else f"max {max_sat} sats/job"
    click.echo(f"Starting gateway [{mode}] → {address}")
    click.echo("Press Ctrl+C to stop.\n")

    try:
        asyncio.run(bridge.run())
    except KeyboardInterrupt:
        stats = bridge.stats()
        click.echo(
            f"\nGateway stopped. Stats: {stats['jobs_served']} jobs served, "
            f"{stats['sats_spent']} sats spent."
        )


def main() -> None:
    cli(obj={})
