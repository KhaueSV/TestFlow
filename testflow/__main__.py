"""Command-line entry point for running tests and serving the dashboard."""

import argparse
import os
from pathlib import Path

from waitress import serve

from .dashboard import create_app
from .loredex import loredex_source
from .records import SCENARIOS, SUITES, artifacts_root
from .runner import execute, execute_both


def main():
    parser = argparse.ArgumentParser(prog="python -m testflow", description="Testes de navegador e evidências.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Executa a suíte Selenium e salva os relatórios.")
    run.add_argument("--cenario", choices=SCENARIOS, default="normal")
    run.add_argument("--suite", choices=(*SUITES, "ambas"), default="cafe")
    run.add_argument("--checkout", type=Path, help="Cópia local do LoreDex para o simulado.")
    dashboard = commands.add_parser("dashboard", help="Abre o painel local de execuções.")
    dashboard.add_argument("--port", type=int, default=int(os.environ.get("TESTFLOW_PORT", "8090")))
    args = parser.parse_args()
    if args.command == "run":
        checkout = args.checkout.resolve() if args.checkout else None
        source = None
        if args.suite in {"loredex", "ambas"}:
            if checkout is None or (args.suite == "loredex" and args.cenario != "normal"):
                run.error("A suíte loredex exige --checkout e usa o cenário normal.")
            try:
                source = loredex_source(checkout)
            except ValueError as error:
                run.error(str(error))
        elif checkout is not None:
            run.error("Use --checkout com --suite loredex ou --suite ambas.")
        if args.suite == "ambas":
            return execute_both(artifacts_root(), args.cenario, checkout, source)
        return execute(artifacts_root(), args.cenario, suite=args.suite, checkout=checkout, source=source)
    serve(create_app(), host=os.environ.get("TESTFLOW_BIND", "127.0.0.1"), port=args.port,
          threads=4, ident="TestFlow")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
