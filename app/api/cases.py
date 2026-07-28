"""Optional FastAPI surface for raw, single-file local uploads."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

try:
    from fastapi import Request
except ImportError:  # keep the evidence core importable without the API extra
    Request = Any  # type: ignore[misc,assignment]

from app.agents.intake import assess_intake
from app.evidence.pipeline import EvidenceReconstructionPipeline
from app.evidence.workspace import CaseWorkspace, DEFAULT_MAX_BYTES
from app.schemas.evidence import SourceRole


def create_app(case_root: Path | str = Path("data/cases")):
    try:
        from fastapi import FastAPI, HTTPException
        from fastapi.concurrency import run_in_threadpool
    except ImportError as exc:
        raise RuntimeError(
            "FastAPI is optional. Install the project 'api' extra."
        ) from exc

    app = FastAPI(title="Accident Rights Evidence API", version="0.1.0")
    workspace = CaseWorkspace(case_root)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "model_policy": "loopback-only"}

    @app.post("/cases")
    async def create_case(request: Request):
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        try:
            case_id = workspace.create_case(payload.get("case_id"))
            return {"case_id": case_id}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/cases/{case_id}/sources")
    async def upload_source(
        case_id: str,
        request: Request,
        filename: str,
        role: SourceRole = SourceRole.OTHER,
    ):
        workspace.store(case_id)
        temporary_path: Path | None = None
        received = 0
        try:
            with tempfile.NamedTemporaryFile(
                prefix="evidence-upload-",
                suffix=Path(filename).suffix,
                dir=workspace.case_dir(case_id),
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                async for chunk in request.stream():
                    received += len(chunk)
                    if received > DEFAULT_MAX_BYTES:
                        raise HTTPException(
                            status_code=413, detail="Evidence upload exceeds size limit."
                        )
                    temporary.write(chunk)
            record = await run_in_threadpool(
                workspace.ingest_file,
                case_id,
                temporary_path,
                role=role,
                original_name=filename,
            )
            return record.to_dict()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        finally:
            if temporary_path:
                temporary_path.unlink(missing_ok=True)

    @app.get("/cases/{case_id}")
    async def get_case(case_id: str):
        try:
            store = workspace.store(case_id)
            result = store.export_case(case_id)
            result["intake"] = assess_intake(
                store.list_sources(case_id)
            ).to_dict()
            return result
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.patch("/cases/{case_id}/sources/{source_id}/role")
    async def update_source_role(
        case_id: str,
        source_id: str,
        role: SourceRole,
    ):
        try:
            store = workspace.store(case_id)
            source = store.get_source(source_id)
            if source.case_id != case_id:
                raise KeyError(source_id)
            return store.update_source_role(source_id, role).to_dict()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/cases/{case_id}/reconstruct")
    async def reconstruct(case_id: str):
        try:
            return (
                await run_in_threadpool(
                    EvidenceReconstructionPipeline(workspace).reconstruct, case_id
                )
            ).to_dict()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    return app
