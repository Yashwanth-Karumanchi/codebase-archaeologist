from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from threading import Lock
from time import perf_counter

from rich.console import Console
from rich.live import Live
from rich.tree import Tree

from state import ArchaeologistState


AgentFunction = Callable[[ArchaeologistState], dict[str, object]]

AGENT_ORDER = (
    "Ingestion",
    "Architecture",
    "Git Archaeology",
    "Dependency",
    "Test Coverage",
    "Business Logic",
    "Debt Detection",
    "Risk",
    "Onboarding Report",
)


@dataclass
class AgentLogRecord:
    """Live status for one agent shown in the CLI."""

    name: str
    action: str
    status: str = "pending"
    calls: list[str] = field(default_factory=list)
    startedAt: float | None = None
    endedAt: float | None = None


console = Console()
_lock = Lock()
_live: Live | None = None
_records: dict[str, AgentLogRecord] = {}


def startAgentLogging() -> None:
    """Start the live Rich agent log panel."""

    global _live

    with _lock:
        _records.clear()
        _live = Live(
            _renderTree(),
            console=console,
            refresh_per_second=8,
            transient=False,
        )
        _live.start()


def stopAgentLogging() -> None:
    """Stop the live Rich agent log panel."""

    global _live

    with _lock:
        if _live is None:
            return

        with suppress(Exception):
            _live.update(_renderTree())
            _live.stop()

        _live = None


def agentNode(
    agentName: str,
    action: str,
    function: AgentFunction,
) -> AgentFunction:
    """Wrap a LangGraph node so agent start/end status appears in CLI."""

    def wrappedAgent(state: ArchaeologistState) -> dict[str, object]:
        startAgent(agentName, action)

        try:
            result = function(state)
            completeAgent(agentName)
            return result
        except Exception as error:
            failAgent(agentName, str(error))
            raise

    return wrappedAgent


def startAgent(agentName: str, action: str) -> None:
    """Mark one agent as running."""

    with _lock:
        record = _records.get(agentName)

        if record is None:
            record = AgentLogRecord(name=agentName, action=action)

        record.status = "running"
        record.action = action
        record.startedAt = perf_counter()
        record.endedAt = None
        _records[agentName] = record
        _refresh()


def logAgentCall(agentName: str, callName: str) -> None:
    """Append one call under an agent in the live log."""

    with _lock:
        record = _records.get(agentName)

        if record is None:
            record = AgentLogRecord(
                name=agentName,
                action="working",
                status="running",
                startedAt=perf_counter(),
            )

        if not record.calls or record.calls[-1] != callName:
            record.calls.append(callName)

        _records[agentName] = record
        _refresh()


def completeAgent(agentName: str) -> None:
    """Mark one agent as completed."""

    with _lock:
        record = _records.get(agentName)

        if record is None:
            return

        record.status = "completed"
        record.endedAt = perf_counter()
        _refresh()


def failAgent(agentName: str, errorMessage: str) -> None:
    """Mark one agent as failed and show the failing call reason."""

    with _lock:
        record = _records.get(agentName)

        if record is None:
            record = AgentLogRecord(
                name=agentName,
                action="failed",
                status="failed",
                startedAt=perf_counter(),
            )

        record.status = "failed"
        record.endedAt = perf_counter()
        record.calls.append(f"ERROR: {errorMessage}")
        _records[agentName] = record
        _refresh()


def _refresh() -> None:
    """Refresh the live tree if logging is active."""

    if _live is not None:
        _live.update(_renderTree())


def _renderTree() -> Tree:
    """Render the current agent/call tree."""

    tree = Tree("Agents")

    for agentName in AGENT_ORDER:
        record = _records.get(agentName)

        if record is None:
            continue

        branch = tree.add(_buildAgentLabel(record))

        for callName in record.calls:
            branch.add(callName)

    return tree


def _buildAgentLabel(record: AgentLogRecord) -> str:
    """Build a readable status label for one agent."""

    if record.status == "running":
        return f"▶ {record.name}: {record.action}"

    if record.status == "completed":
        duration = _calculateDuration(record)
        return f"✓ {record.name}: completed in {duration:.2f}s"

    if record.status == "failed":
        return f"✗ {record.name}: failed"

    return f"• {record.name}: pending"


def _calculateDuration(record: AgentLogRecord) -> float:
    """Calculate agent runtime when available."""

    if record.startedAt is None or record.endedAt is None:
        return 0.0

    return record.endedAt - record.startedAt