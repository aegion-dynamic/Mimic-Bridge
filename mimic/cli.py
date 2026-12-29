import importlib.metadata
import sys

import click

try:
    import readline  # noqa: F401
except ImportError:
    pass

from mimic import MimicBridge, __version__


class Colors:
    PROMPT = "\033[38;5;109m"
    SUCCESS = "\033[38;5;142m"
    INFO = "\033[38;5;214m"
    ERROR = "\033[38;5;167m"
    TEXT = "\033[38;5;223m"
    BOLD = "\033[1m"
    END = "\033[0m"


def _load_sensor_plugins():
    """Discover installed sensor plugins via 'mimic.sensors' entry points."""
    eps = importlib.metadata.entry_points()
    if hasattr(eps, "select"):
        selected = eps.select(group="mimic.sensors")
    else:
        selected = eps.get("mimic.sensors", [])
    return {ep.name: ep for ep in selected}


def start_interactive_shell(bridge: MimicBridge) -> None:
    click.echo(f"\n{Colors.PROMPT}{Colors.BOLD}{'=' * 55}{Colors.END}")
    click.echo(f"{Colors.PROMPT}{Colors.BOLD}      MIMIC v{__version__} - INTERACTIVE TERMINAL{Colors.END}")
    click.echo(f"{Colors.PROMPT}{Colors.BOLD}{'=' * 55}{Colors.END}")
    click.echo(f"{Colors.INFO}Connection: {Colors.BOLD}{bridge.port}{Colors.END}")
    click.echo(f"{Colors.SUCCESS}Type 'HELP' for firmware commands, 'exit' to quit.{Colors.END}\n")

    while True:
        try:
            prompt_str = f"{Colors.PROMPT}{Colors.BOLD}mimic{Colors.END} {Colors.TEXT}>{Colors.END} "
            cmd = input(prompt_str).strip()

            if not cmd:
                continue
            if cmd.lower() in ("exit", "quit"):
                break

            for line in bridge.execute(cmd):
                upper = line.upper()
                if upper.startswith("OK"):
                    click.echo(f"{Colors.SUCCESS}{line}{Colors.END}")
                elif upper.startswith("ERROR") or upper.startswith("TIMEOUT"):
                    click.echo(f"{Colors.ERROR}{line}{Colors.END}")
                else:
                    click.echo(f"{Colors.INFO}{line}{Colors.END}")

        except KeyboardInterrupt:
            click.echo(f"\n{Colors.INFO}Exiting terminal...{Colors.END}")
            break
        except EOFError:
            break
        except Exception as exc:
            click.echo(f"{Colors.ERROR}System Error: {exc}{Colors.END}")


@click.group(invoke_without_command=True)
@click.option("--port", default=None, help="Serial port (default: auto-detect)")
@click.option("--baud", default=115200, show_default=True, type=int, help="Host serial baud rate")
@click.version_option(__version__, prog_name="mimic")
@click.pass_context
def cli(ctx, port, baud):
    """Mimic Bridge: STM32 Hardware Control & Sensor Simulation CLI."""
    ctx.ensure_object(dict)
    ctx.obj["PORT"] = port
    ctx.obj["BAUD"] = baud

    if ctx.invoked_subcommand is None:
        click.echo(f"{Colors.PROMPT}Searching for Mimic hardware...{Colors.END}")
        bridge = MimicBridge(port=port, baud=baud)
        if not bridge.connect():
            click.echo(f"{Colors.ERROR}{Colors.BOLD}Error: Could not find or connect to Mimic board.{Colors.END}")
            sys.exit(1)
        try:
            start_interactive_shell(bridge)
        finally:
            bridge.disconnect()


@cli.command()
@click.argument("sensor")
@click.option("--protocol", type=click.Choice(["i2c", "spi", "uart"]), default=None, help="Override bus protocol")
@click.option("--instance", type=int, default=1, show_default=True, help="Peripheral instance number")
@click.pass_context
def simulate(ctx, sensor, protocol, instance):
    """Start a sensor simulation (requires mimic-sensors)."""
    plugins = _load_sensor_plugins()
    sensor_key = sensor.lower()
    if sensor_key not in plugins:
        if not plugins:
            click.echo(f"{Colors.ERROR}Error: No sensor plugins installed.{Colors.END}")
            click.echo("Install 'mimic-sensors' (pip install mimic-sensors) to use 'mimic simulate'.")
        else:
            available = ", ".join(sorted(plugins))
            click.echo(f"{Colors.ERROR}Error: Unknown sensor '{sensor}'. Available: {available}{Colors.END}")
        sys.exit(1)

    sensor_cls = plugins[sensor_key].load()

    bridge = MimicBridge(port=ctx.obj["PORT"], baud=ctx.obj["BAUD"])
    if not bridge.connect():
        click.echo(f"{Colors.ERROR}{Colors.BOLD}Error: Could not find or connect to Mimic board.{Colors.END}")
        sys.exit(1)

    try:
        kwargs = {"instance": instance}
        if protocol is not None:
            kwargs["protocol"] = protocol
        try:
            sim = sensor_cls(bridge, **kwargs)
        except TypeError:
            # Sensor does not accept protocol override (e.g. fixed-bus sensor)
            sim = sensor_cls(bridge, instance=instance)

        click.echo(f"\n{Colors.SUCCESS}{Colors.BOLD}Starting {sensor_key} simulation on {bridge.port}{Colors.END}")
        click.echo(f"{Colors.PROMPT}Press Ctrl+C to stop.{Colors.END}")
        sim.start()
    except KeyboardInterrupt:
        click.echo(f"\n{Colors.INFO}Simulation stopped.{Colors.END}")
    finally:
        bridge.disconnect()


def main():
    cli(obj={})


if __name__ == "__main__":
    main()
