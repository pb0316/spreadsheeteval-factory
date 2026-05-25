from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Literal
import json

TaskKind = Literal["Financial Modeling", "Debugging"]

@dataclass
class TaskSpec:
    id: str
    family: str
    kind: TaskKind
    instruction: str
    answer_position: str
    difficulty: dict[str, Any]
    seed: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def write_metadata(self, task_dir: Path) -> None:
        (task_dir / "metadata.json").write_text(json.dumps(self.to_dict(), indent=2))
        task_toml = (
            f'id = "{self.id}"\n'
            f'family = "{self.family}"\n'
            f'kind = "{self.kind}"\n'
            f'seed = {self.seed}\n'
            f'answer_position = {json.dumps(self.answer_position)}\n'
        )
        (task_dir / "task.toml").write_text(task_toml)
        (task_dir / "instruction.md").write_text(self.instruction + "\n")
