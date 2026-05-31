import os
from typing import List, Dict, Any

from rich.console import Console
from rich.table import Table

from operation_model import Operation, OperationStatus


def generate_operations_summary(operations: List[Operation]) -> Dict[str, Any]:
    total = len(operations)
    status_counts: Dict[str, int] = {}
    mode_counts: Dict[str, int] = {}
    strategy_counts: Dict[str, int] = {}
    failed_ops: List[Dict[str, Any]] = []

    for op in operations:
        status_counts[op.status.value] = status_counts.get(op.status.value, 0) + 1
        mode_counts[op.mode_source.value] = mode_counts.get(op.mode_source.value, 0) + 1
        strategy_counts[op.execution_strategy.value] = strategy_counts.get(op.execution_strategy.value, 0) + 1
        if op.status == OperationStatus.FAILED:
            failed_ops.append({
                'source': op.source_path,
                'destination': op.destination_path,
                'reason': op.failure_reason,
            })

    return {
        'total': total,
        'status_counts': status_counts,
        'mode_counts': mode_counts,
        'strategy_counts': strategy_counts,
        'failed_operations': failed_ops,
        'success_count': status_counts.get('success', 0),
        'failed_count': status_counts.get('failed', 0),
    }


def print_operations_summary(operations: List[Operation]) -> None:
    summary = generate_operations_summary(operations)
    console = Console()

    table = Table(title="Operations Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Count", style="magenta")

    table.add_row("Total Operations", str(summary['total']))
    table.add_row("Successful", str(summary['success_count']))
    table.add_row("Failed", str(summary['failed_count']))

    for status, count in summary['status_counts'].items():
        if status not in ('success', 'failed'):
            table.add_row(f"Status: {status}", str(count))

    console.print(table)

    if summary['failed_operations']:
        table = Table(title="Failed Operations", show_lines=True)
        table.add_column("Source", style="red")
        table.add_column("Destination", style="red")
        table.add_column("Reason", style="yellow")

        for op in summary['failed_operations']:
            table.add_row(op['source'], op['destination'], op['reason'] or 'Unknown')

        console.print(table)


def print_dry_run_preview(operations: List[Operation], base_path: str) -> None:
    console = Console()
    console.print("\n[bold cyan]Dry Run Preview[/bold cyan]")
    console.print(f"[dim]Base path: {base_path}[/dim]\n")

    table = Table(title="Proposed Operations", show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Mode", style="cyan", width=8)
    table.add_column("Source", style="green")
    table.add_column("Destination", style="blue")
    table.add_column("Strategy", style="magenta", width=10)
    table.add_column("Classification", style="yellow")

    for i, op in enumerate(operations, 1):
        rel_source = os.path.relpath(op.source_path, base_path) if base_path else op.source_path
        rel_dest = os.path.relpath(op.destination_path, base_path) if base_path else op.destination_path
        table.add_row(
            str(i),
            op.mode_source.value,
            rel_source,
            rel_dest,
            op.execution_strategy.value,
            op.classification_reason[:60] + '...' if len(op.classification_reason) > 60 else op.classification_reason
        )

    console.print(table)

    print_operations_summary(operations)
