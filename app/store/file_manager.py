"""文件管理：稿件存储、审校报告存储"""

import json
import os

from app.models.config import settings


class FileManager:
    """管理稿件文件、排版结果、审校报告的读写"""

    @classmethod
    def save_manuscript(cls, thread_id: str, content: str) -> str:
        path = os.path.join(settings.manuscripts_dir, f"{thread_id}.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    @classmethod
    def load_manuscript(cls, thread_id: str) -> str:
        path = cls._manuscript_path(thread_id)
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @classmethod
    def manuscript_exists(cls, thread_id: str) -> bool:
        return os.path.exists(cls._manuscript_path(thread_id))

    @classmethod
    def _manuscript_path(cls, thread_id: str) -> str:
        return os.path.join(settings.manuscripts_dir, f"{thread_id}.txt")

    @classmethod
    def save_formatted(cls, thread_id: str, content: str) -> str:
        path = os.path.join(settings.processed_dir, f"{thread_id}_formatted.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    @classmethod
    def save_report(cls, thread_id: str, report: dict) -> str:
        path = os.path.join(settings.reports_dir, f"{thread_id}_report.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        return path

    @classmethod
    def load_report(cls, thread_id: str) -> dict:
        path = os.path.join(settings.reports_dir, f"{thread_id}_report.json")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
