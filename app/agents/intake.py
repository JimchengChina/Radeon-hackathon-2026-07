"""Case-intake completeness checks without making legal conclusions."""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.evidence import SourceFile, SourceKind, SourceRole


@dataclass(frozen=True)
class IntakeAssessment:
    uploaded_materials: tuple[str, ...]
    missing_materials: tuple[str, ...]
    ready_for_reconstruction: bool
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "uploaded_materials": list(self.uploaded_materials),
            "missing_materials": list(self.missing_materials),
            "ready_for_reconstruction": self.ready_for_reconstruction,
            "warnings": list(self.warnings),
        }


def assess_intake(sources: list[SourceFile]) -> IntakeAssessment:
    roles = {source.role for source in sources}
    kinds = {source.kind for source in sources}
    uploaded = tuple(
        f"{source.source_id}: {source.original_name} ({source.role.value})"
        for source in sources
    )
    missing: list[str] = []
    warnings: list[str] = []

    if not ({SourceKind.IMAGE, SourceKind.VIDEO} & kinds):
        missing.append("至少一份现场照片或行车记录仪视频")
    if SourceRole.ACCIDENT_DETERMINATION not in roles:
        missing.append("道路交通事故认定书（如已出具）")
    if not (
        {SourceRole.VEHICLE_DOCUMENT, SourceRole.APPRAISAL_REPORT} & roles
    ):
        missing.append("两轮车辆合格证/登记资料或车辆属性鉴定材料")
    if all(source.role is SourceRole.OTHER for source in sources):
        warnings.append("所有材料均未声明用途，后续缺件判断可能不完整。")

    return IntakeAssessment(
        uploaded_materials=uploaded,
        missing_materials=tuple(missing),
        ready_for_reconstruction=bool(sources) and bool(
            {SourceKind.IMAGE, SourceKind.VIDEO, SourceKind.PDF} & kinds
        ),
        warnings=tuple(warnings),
    )
