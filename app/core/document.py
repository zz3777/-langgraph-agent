"""长文本分块与结果合并"""

import re
from typing import Optional

from app.models.state import ErrorItem


class DocumentProcessor:
    """将长稿件拆分为带重叠的分块，并合并结果"""

    def __init__(self, chunk_size: int = 4000, chunk_overlap: int = 500):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, content: str) -> list[str]:
        """按段落和句子边界拆分，保留上下文重叠"""
        if len(content) <= self.chunk_size:
            return [content]

        # 先按双换行拆为段落
        paragraphs = re.split(r"(\n\s*\n)", content)
        chunks = []
        current = ""

        for para in paragraphs:
            if len(current) + len(para) <= self.chunk_size:
                current += para
            else:
                if current:
                    chunks.append(current.strip())
                # 保留重叠部分：从当前 chunk 末尾取 overlap 字符
                overlap = current[-self.chunk_overlap:] if len(current) > self.chunk_overlap else current
                current = overlap + para

        if current:
            chunks.append(current.strip())

        # 如果分块后仍超过 chunk_size（单个段落超长），按句子拆分
        final_chunks = []
        for chunk in chunks:
            if len(chunk) <= self.chunk_size:
                final_chunks.append(chunk)
            else:
                final_chunks.extend(self._split_by_sentence(chunk))
        return final_chunks

    def _split_by_sentence(self, text: str) -> list[str]:
        """按句子边界拆分超长文本"""
        sentences = re.split(r"([。！？；\n])", text)
        chunks = []
        current = ""
        for sent in sentences:
            if len(current) + len(sent) <= self.chunk_size:
                current += sent
            else:
                if current:
                    chunks.append(current.strip())
                current = sent
        if current:
            chunks.append(current.strip())
        return chunks or [text]

    @staticmethod
    def merge_chunk_results(chunk_results: list[dict]) -> list[ErrorItem]:
        """合并分块结果中的错误列表，按位置+原文去重"""
        seen = set()
        merged = []
        for result in chunk_results:
            for err in result.get("errors", []):
                # 跳过可能格式不完整的条目
                if not isinstance(err, dict) or "original_text" not in err:
                    continue
                dedup_key = f"{err.get('location', '')}:{err.get('original_text', '')}"
                if dedup_key not in seen:
                    seen.add(dedup_key)
                    merged.append(ErrorItem(
                        error_id=err.get("error_id", ""),
                        agent=err.get("agent", ""),
                        round=err.get("round", 0),
                        category=err.get("category", "other"),
                        severity=err.get("severity", "minor"),
                        location=err.get("location", ""),
                        original_text=err.get("original_text", ""),
                        suggested_fix=err.get("suggested_fix", ""),
                        status=err.get("status", "new"),
                        check_count=err.get("check_count", 1),
                    ))
        return merged


# 全局实例
doc_processor = DocumentProcessor()
