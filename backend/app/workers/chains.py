from celery import chain

from app.workers.pipeline_tasks import (
    extract_task,
    generate_narrative_task,
    persist_and_audit_task,
    score_completeness_task,
    triage_task,
    validate_task,
)


def build_intake_pipeline(report_id: str):
    """The full agent pipeline: extract -> validate -> score -> triage -> narrative -> persist+audit.

    Celery chain semantics: each task's return value becomes the first positional
    argument of the next task, so every stage accepts and returns `report_id`.
    """
    return chain(
        extract_task.s(report_id),
        validate_task.s(),
        score_completeness_task.s(),
        triage_task.s(),
        generate_narrative_task.s(),
        persist_and_audit_task.s(),
    )
