"""检索流水线：缓存 → 内部知识库 → 外部权威源"""

import hashlib
import json
import time
from typing import Optional

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from app.core.llm import get_light_llm
from app.core.document import doc_processor


class RetrievalPipeline:
    """
    多层检索流水线。
    注意：此demo版实现内部知识库检索使用模拟数据，
    生产环境应接入 Chroma/Qdrant 等向量数据库及对应的权威API。
    """

    SOURCE_PRIORITY = {
        "cache": 0,
        "internal_vector": 1,
        "web_search": 5,
    }

    def __init__(self, cache_ttl: int = 3600):
        self.cache: dict = {}
        self.cache_ttl = cache_ttl

    def retrieve(self, query: str, source: str = "auto") -> dict:
        """执行检索，返回结构化结果"""
        # 1. 查缓存
        cache_key = hashlib.md5(query.encode("utf-8")).hexdigest()
        cached = self._check_cache(cache_key)
        if cached:
            return cached

        # 2. 并行检索（demo 版走模拟数据）
        results = {}
        if source in ("auto", "internal"):
            results["internal_vector"] = self._search_internal(query)
        if source in ("auto", "web_search"):
            results["web_search"] = self._search_web(query)

        # 3. 融合
        merged = self._fuse_results(results)
        merged["query"] = query

        # 4. 写入缓存
        self.cache[cache_key] = {"result": merged, "timestamp": time.time()}
        return merged

    def _check_cache(self, cache_key: str) -> Optional[dict]:
        entry = self.cache.get(cache_key)
        if entry and time.time() - entry["timestamp"] < self.cache_ttl:
            return entry["result"]
        return None

    def _search_internal(self, query: str) -> dict:
        """内部知识库检索（demo：使用LLM生成回答）"""
        llm = get_light_llm()
        resp = llm.invoke([
            SystemMessage(content="你是一个专业的图书审校知识库助手。"
                                   "请基于内部知识库回答以下查询。"
                                   "如果不知道，请如实说明。"),
            HumanMessage(content=query),
        ])
        return {
            "items": [{
                "content": resp.content,
                "source": "internal_vector",
                "source_priority": self.SOURCE_PRIORITY["internal_vector"],
            }]
        }

    def _search_web(self, query: str) -> dict:
        """外部检索（demo：使用LLM模拟搜索引擎结果）"""
        llm = get_light_llm()
        resp = llm.invoke([
            SystemMessage(content="你是一个搜索引擎助手。"
                                   "请针对以下查询，提供3-5条相关的搜索结果摘要。"
                                   "每条结果包括标题和摘要。"),
            HumanMessage(content=query),
        ])
        return {
            "items": [{
                "content": resp.content,
                "source": "web_search",
                "source_priority": self.SOURCE_PRIORITY["web_search"],
            }]
        }

    def _fuse_results(self, results: dict) -> dict:
        """多源融合：按优先级排序 + 去重"""
        all_items = []
        for source, data in results.items():
            for item in data.get("items", []):
                item["source_priority"] = self.SOURCE_PRIORITY.get(source, 99)
                all_items.append(item)

        all_items.sort(key=lambda x: x["source_priority"])

        seen = set()
        unique = []
        for item in all_items:
            digest = hashlib.md5(item["content"].encode("utf-8")).hexdigest()
            if digest not in seen:
                seen.add(digest)
                unique.append(item)

        return {"items": unique, "total": len(unique)}

    def generate_answer(self, query: str, fused: dict) -> str:
        """根据融合结果生成最终结构化答案"""
        context = "\n\n".join(
            f"[来源: {item.get('source', 'unknown')}]\n{item['content']}"
            for item in fused.get("items", [])
        )
        llm = get_light_llm()
        resp = llm.invoke([
            SystemMessage(
                content="你是一个专业的检索结果整合助手。"
                        "请基于以下检索结果，生成结构化的回答。"
                        "包含：摘要、要点列表、可信度评估。"
            ),
            HumanMessage(content=f"查询: {query}\n\n检索结果:\n{context}"),
        ])
        return resp.content


retrieval_pipeline = RetrievalPipeline()
