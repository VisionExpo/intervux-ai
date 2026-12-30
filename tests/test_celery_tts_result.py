"""TTSService polls the speech task's result, so Celery must store it."""

from backend.core.celery_tasks import health_check, synthesize_tts_task


def test_speech_task_stores_its_result():
    assert synthesize_tts_task.ignore_result is False


def test_other_tasks_keep_the_global_default():
    assert health_check.ignore_result is True
