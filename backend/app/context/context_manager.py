from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Mapping

from app.context.context_schema import (
    ContextFieldMetadata,
    ContextSource,
    JsonObject,
    ProjectContextPatch,
    ProjectContextValues,
    StoredProjectContext,
)
from app.context.project_context import ProjectContext


@dataclass(frozen=True, slots=True)
class ContextMergeResult:
    context: ProjectContext
    changed_fields: frozenset[str]


class ContextManager:
    def merge(
        self,
        current: ProjectContext,
        updates: Mapping[str, object],
        *,
        source: ContextSource,
        now: datetime | None = None,
    ) -> ContextMergeResult:
        patch = ProjectContextPatch.model_validate(dict(updates))
        changed_at = now or datetime.now(UTC)
        values = current.values.model_dump(mode="python")
        changed_fields: set[str] = set()

        for field_name in patch.model_fields_set:
            incoming = getattr(patch, field_name)
            if field_name in {"architecture", "extensions"}:
                existing = values[field_name]
                if incoming is None:
                    merged = None if field_name == "architecture" else {}
                else:
                    merged = self._merge_json_object(existing or {}, incoming)
                candidate = merged
            else:
                candidate = incoming
            if values[field_name] != candidate:
                values[field_name] = candidate
                changed_fields.add(field_name)

        if not changed_fields:
            return ContextMergeResult(current, frozenset())

        next_version = current.version + 1
        validated_values = ProjectContextValues.model_validate(values)
        metadata = dict(current.document.field_metadata)
        for field_name in changed_fields:
            metadata[field_name] = ContextFieldMetadata(
                version=next_version,
                updated_at=changed_at,
                source=source,
            )
        document = StoredProjectContext(
            schema_version=current.document.schema_version,
            version=next_version,
            values=validated_values,
            field_metadata=metadata,
            updated_at=changed_at,
            source=source,
        )
        return ContextMergeResult(ProjectContext(document), frozenset(changed_fields))

    @staticmethod
    def _merge_json_object(current: JsonObject, incoming: JsonObject) -> JsonObject:
        merged: JsonObject = dict(current)
        for key, value in incoming.items():
            if value is None:
                merged.pop(key, None)
            elif isinstance(value, dict) and isinstance(merged.get(key), dict):
                existing = merged[key]
                if not isinstance(existing, dict):
                    merged[key] = value
                else:
                    merged[key] = ContextManager._merge_json_object(existing, value)
            else:
                merged[key] = value
        return merged
