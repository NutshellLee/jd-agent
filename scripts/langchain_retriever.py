#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LangChain Retriever 封装：把 filter_search 包装成 LangChain 标准 Retriever"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from typing import List
from langchain_core.retrievers import BaseRetriever
from langchain_core.documents import Document
from pydantic import Field
from filter_search import search_filtered

class JobRetriever(BaseRetriever):
    """岗位检索 Retriever：调用项目自建过滤检索（向量+BM25+RRF）"""
    k: int = Field(default=5)

    def _get_relevant_documents(self, query: str, *, run_manager=None) -> List[Document]:
        res, p, sem, n, reasons = search_filtered(query, k=self.k)
        docs = []
        for score, m in res:
            docs.append(Document(
                page_content=(m.get("company","") + " | " + m.get("title","") + "\n" + (m.get("jd") or "")[:800]),
                metadata={
                    "company": m.get("company"), "title": m.get("title"),
                    "salary": m.get("salary"), "exp": m.get("exp"),
                    "edu": m.get("edu"), "area": m.get("area"),
                    "url": m.get("url"), "score": round(score, 3),
                },
            ))
        return docs

def get_retriever(k=5):
    return JobRetriever(k=k)

if __name__ == "__main__":
    r = get_retriever()
    docs = r.invoke("深圳 AI Agent 岗位")
    for d in docs[:3]:
        print(d.metadata.get("title"), "|", d.metadata.get("salary"), "| score", d.metadata.get("score"))
