"""
agents/query.py
─────────────────────────────────────────────────────────────────────────────
Vendor Query Handling Agent.

FIX: Was instantiated but never used in original workflow.
     Now properly retrieves RFP context from ChromaDB (same as LawyerAgent)
     and returns structured response with section citations.

All vendor interactions are logged via AuditLogger.log_vendor_query().
─────────────────────────────────────────────────────────────────────────────
"""

import logging
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_chroma import Chroma

from core.llm_client import invoke_with_retry
from core.config import (
    CHROMA_PATH, COLLECTION_NAME, EMBEDDING_MODEL,
    RETRIEVAL_K, LLM_TEMPERATURE_DEFAULT,
)

logger = logging.getLogger("rfp_system")

SYSTEM_PROMPT = """\
You are an Information Officer at Indian Bank's Procurement Department.

You handle vendor queries about active RFPs. Your answers must be:
1. Based SOLELY on the provided RFP context — do NOT invent facts.
2. Professionally worded using formal banking language.
3. Cite the specific section or clause number whenever possible.
4. If the answer cannot be found in the context, state:
   "This query cannot be answered from the available RFP document.
    Please contact the procurement cell at [procurement@indianbank.in]."

RESPONSE FORMAT:

**Response to Vendor Query:**
[Your answer]

**RFP Sections Referenced:**
[Section numbers / clause titles cited]

**Important Note:**
[Any caveats, deadlines, or escalation instructions if applicable]
"""


class QueryAgent:
    def __init__(self):
        self._embeddings = None
        self._db = None

    def _get_db(self) -> Chroma:
        if self._db is None:
            if self._embeddings is None:
                self._embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
            self._db = Chroma(
                persist_directory=CHROMA_PATH,
                embedding_function=self._embeddings,
                collection_name=COLLECTION_NAME,
            )
        return self._db

    def _retrieve_rfp_context(self, question: str) -> tuple[str, str]:
        """Returns (context_text, sections_cited_str)."""
        try:
            db = self._get_db()
            docs = db.similarity_search(question, k=RETRIEVAL_K)
            if not docs:
                return "No RFP documents found in knowledge base.", ""
            context_parts = []
            sections = []
            for d in docs:
                src = d.metadata.get("source", "unknown")
                page = d.metadata.get("page", "?")
                context_parts.append(f"[Source: {src} | Page: {page}]\n{d.page_content}")
                sections.append(f"{src} p.{page}")
            return "\n\n---\n\n".join(context_parts), "; ".join(sections)
        except Exception as exc:
            logger.error(f"QueryAgent retrieval failed: {exc}")
            return f"Knowledge base unavailable: {exc}", ""

    def answer_query(self, question: str, vendor_id: str = "ANONYMOUS") -> tuple[str, str]:
        """
        Returns (answer_text, sections_cited).
        Caller is responsible for logging via AuditLogger.log_vendor_query().
        """
        rfp_context, sections_cited = self._retrieve_rfp_context(question)

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=(
                f"RFP CONTEXT:\n{rfp_context}\n\n"
                f"VENDOR QUERY:\n{question}"
            )),
        ]

        answer = invoke_with_retry(
            messages,
            temperature=LLM_TEMPERATURE_DEFAULT,
            agent_name="QueryAgent",
            fallback_msg=(
                "Unable to process your query at this time. "
                "Please contact procurement@indianbank.in"
            ),
        )

        logger.info(f"QueryAgent answered query for vendor={vendor_id}")
        return answer, sections_cited
