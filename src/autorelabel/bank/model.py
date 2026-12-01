"""Data model for objectives, tasks and blueprints."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DIFFICULTIES = ("easy", "medium", "hard")


@dataclass(frozen=True)
class Facet:
    id: str
    desc: str
    optional: bool = False


@dataclass(frozen=True)
class Objective:
    id: str
    text: str
    domain: str
    facets: tuple[Facet, ...]
    implicit: bool = False

    def facet_keys(self) -> list[str]:
        return [f"{self.id}:{f.id}" for f in self.facets]


@dataclass(frozen=True)
class Domain:
    id: str
    title: str
    objectives: tuple[Objective, ...]


@dataclass
class ObjectiveSet:
    exam: str
    source_url: str
    source_checked: str
    domains: tuple[Domain, ...]

    @property
    def objectives(self) -> dict[str, Objective]:
        return {o.id: o for d in self.domains for o in d.objectives}

    @property
    def facets(self) -> dict[str, Facet]:
        out = {}
        for o in self.objectives.values():
            for f in o.facets:
                out[f"{o.id}:{f.id}"] = f
        return out


@dataclass(frozen=True)
class Check:
    id: str
    desc: str
    run: str
    covers: tuple[str, ...]
    on: str | None = None          # node to run on; None = the task's node
    weight: float = 1.0
    timeout: int = 60
    # Something the candidate must not break (SELinux stays enforcing, data stays intact): true
    # before any work is done, so it only scores once one of the task's other checks passes.
    guard: bool = False


@dataclass(frozen=True)
class ParamSpec:
    name: str
    kind: str                       # choice | range | token | value | pool | future_date
    args: Any


@dataclass
class Task:
    id: str
    exam: str
    domain: str
    path: Path
    title: str
    primary: str
    objectives: tuple[str, ...]
    facets: tuple[str, ...]          # "objective-id:facet-id"
    difficulty: str
    estimated_minutes: int
    node: str
    prompt: str
    requirements: dict[str, str]
    checks: tuple[Check, ...]
    references: tuple[str, ...]
    params: dict[str, ParamSpec] = field(default_factory=dict)
    anchor: str | None = None
    exclusive: tuple[str, ...] = ()
    resources: dict[str, Any] = field(default_factory=dict)
    difficulty_reason: str = ""
    mistakes_na: str = ""
    notes: str = ""
    breaks_boot: bool = False        # the setup leaves the node unbootable until the candidate fixes it
    console_only: bool = False       # the node has no lab network at the start (use the console)
    practice_only: bool = False      # valid drill, but never drawn into a full exam
    selftest_alone: bool = False     # a test of it destroys what other tasks hold (a whole disk)

    @property
    def gate(self) -> int | None:
        """How the task holds up other work on its node until it is done, or None. Lower comes
        first: 0 the node doesn't boot, 1 its root password is unknown, 2 it isn't on the lab
        network, 3 an anchor the other tasks build on (repositories, the Ansible set-up)."""
        if self.breaks_boot:
            return 0
        if f"{self.node}-root-password" in self.exclusive:
            return 1
        if self.console_only:
            return 2
        return 3 if self.anchor else None

    @property
    def nodes(self) -> set[str]:
        """The nodes the task works on: its own, and the ones its scripts and checks use."""
        names = {self.node, *(c.on for c in self.checks if c.on), *self.setup_scripts, *self.solution_scripts}
        return names - {"utility"}

    # scripts discovered on disk: node name -> path
    def scripts(self, stem: str) -> dict[str, Path]:
        out: dict[str, Path] = {}
        main = self.path / f"{stem}.sh"
        if main.exists():
            out[self.node] = main
        for p in sorted(self.path.glob(f"{stem}@*.sh")):
            out[p.stem.split("@", 1)[1]] = p
        return out

    @property
    def setup_scripts(self) -> dict[str, Path]:
        return self.scripts("setup")

    @property
    def solution_scripts(self) -> dict[str, Path]:
        return self.scripts("solution")

    def tests(self, kind: str) -> list[Path]:
        d = self.path / "tests"
        return sorted(d.glob(f"{kind}-*.sh")) if d.exists() else []

    def test_groups(self, kind: str) -> list[tuple[str, dict[str, Path]]]:
        """Tests of one kind grouped by name: `alt-x.sh` (task node) and `alt-x@node2.sh`
        belong to the same test and run together."""
        groups: dict[str, dict[str, Path]] = {}
        for p in self.tests(kind):
            stem, _, node = p.stem.partition("@")
            groups.setdefault(stem, {})[node or self.node] = p
        return sorted(groups.items())

    @property
    def solution_md(self) -> Path:
        return self.path / "solution.md"

    @property
    def solution_yml(self) -> Path:
        return self.path / "solution.yml"


@dataclass
class Blueprint:
    exam: str
    tasks: int
    duration_minutes: int
    total_points: int
    pass_mark: int
    points: dict[str, int]
    # How many easy, medium and hard tasks an exam has. More than one mix is allowed as long as
    # each gives the same number of tasks and the same total: the generator picks one per exam.
    difficulty_mixes: list[dict[str, int]]
    domains: dict[str, tuple[int, int]]
    require: list[list[str]]                 # each group: objective-id prefixes, ≥1 task must match
    anchors: list[str]
    coverage_gate: str = "none"              # none | wave1 | full
    # Anchors that everything else depends on (RHCE: Ansible configuration, SSH access). In
    # practice sessions that don't include them, their reference solution is applied for you.
    practice_prereqs: list[str] = field(default_factory=list)

    @property
    def difficulty_mix(self) -> dict[str, int]:
        """The blueprint's `difficulty_mix`; its `alternative_mixes` follow in the list."""
        return self.difficulty_mixes[0]

    def points_for(self, difficulty: str) -> int:
        return self.points[difficulty]
