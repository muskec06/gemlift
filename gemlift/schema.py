# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Shared YAML loading with errors that name file, field and reason."""

from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError


class Strict(BaseModel):
    """Base for all file schemas: unknown keys are errors, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class SchemaError(Exception):
    """A data file is missing or invalid. `problems` holds one "field: reason" line per problem."""

    def __init__(self, path: Path, problems: list[str]) -> None:
        self.path = path
        self.problems = problems
        super().__init__("\n".join(f"{path}: {problem}" for problem in problems))


ModelT = TypeVar("ModelT", bound=BaseModel)


def load_yaml(path: Path, model: type[ModelT]) -> ModelT:
    """Read `path` and validate it as `model`; raise SchemaError on any problem."""
    try:
        data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        reason = exc.strerror if isinstance(exc, OSError) else "not UTF-8 text"
        raise SchemaError(path, [f"(file): {reason}"]) from exc
    except yaml.YAMLError as exc:
        raise SchemaError(path, [f"(file): not valid YAML: {' '.join(str(exc).split())}"]) from exc
    if not isinstance(data, dict):
        raise SchemaError(path, ["(file): expected a mapping at the top level"])
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        problems = [f"{'.'.join(str(part) for part in e['loc']) or '(file)'}: {e['msg']}" for e in exc.errors()]
        raise SchemaError(path, problems) from exc
