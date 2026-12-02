"""End-to-end RAG orchestration connecting embedding, FAISS retrieval, MongoDB hydration, context building, Gemini generation, and citation validation."""

from datetime import datetime, timezone
import json
import logging
from typing import Dict, Generator, List, Optional
from bson import ObjectId

from app.core.database import get_database
from app.models.chat import CitationValidationResult, QueryRequest, QueryResponse
from app.models.chunk import SearchResultChunk
from app.services.citation_engine import citation_engine
from app.services.context_builder import StructuredContext, build_rag_context
from app.services.embedding import embedding_service
from app.services.gemini_service import GenerationResult, gemini_service
from app.services.vector_store import vector_store

logger = logging.getLogger("documind.rag_service")


class RAGService:
    """Reusable orchestration service for end-to-end Retrieval-Augmented Generation."""

    def _get_collection(self, name: str):
        db = get_database()
        if db is not None:
            return db[name]
        return None

    def _retrieve_and_hydrate(
        self,
        question: str,
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
    ) -> List[SearchResultChunk]:
        """Embed question, search FAISS index, and hydrate matching chunk records from MongoDB."""
        # Step 2: Query embedding
        query_vector = embedding_service.embed_query(question)

        # Step 3: FAISS semantic retrieval
        faiss_hits: List[SearchResultChunk] = vector_store.search(
            query_embedding=query_vector,
            top_k=top_k,
            document_ids=document_ids,
        )
        if not faiss_hits:
            return []

        # Step 4: MongoDB chunk hydration
        return self._hydrate_chunks_from_mongodb(faiss_hits)

    def _hydrate_chunks_from_mongodb(
        self,
        faiss_hits: List[SearchResultChunk],
    ) -> List[SearchResultChunk]:
        """Hydrate FAISS search hits with canonical chunk text and metadata stored in MongoDB."""
        chunks_col = self._get_collection("document_chunks")
        if chunks_col is None:
            logger.debug("MongoDB unavailable during chunk hydration; using FAISS metadata fallback.")
            return faiss_hits

        chunk_ids = [hit.chunk_id for hit in faiss_hits]
        try:
            cursor = chunks_col.find({"chunk_id": {"$in": chunk_ids}})
            mongo_by_chunk_id: Dict[str, dict] = {doc["chunk_id"]: doc for doc in cursor}
        except Exception as exc:
            logger.warning(f"MongoDB chunk hydration failed ({type(exc).__name__}); using FAISS metadata.")
            return faiss_hits

        hydrated: List[SearchResultChunk] = []
        for hit in faiss_hits:
            doc = mongo_by_chunk_id.get(hit.chunk_id)
            if doc is not None:
                filename = doc.get("filename", hit.filename)
                page_number = int(doc.get("page_number", hit.page_number))
                hydrated.append(
                    SearchResultChunk(
                        chunk_id=doc["chunk_id"],
                        document_id=str(doc.get("document_id", hit.document_id)),
                        filename=filename,
                        page_number=page_number,
                        text=doc.get("text", hit.text),
                        score=hit.score,
                        citation_tag=f"[{filename}, p. {page_number}]",
                    )
                )
            else:
                hydrated.append(hit)

        return hydrated

    def _persist_history(
        self,
        session_id: str,
        question: str,
        answer: str,
        validation: CitationValidationResult,
        sources: List[SearchResultChunk],
    ) -> None:
        """Persist completed Q&A turn to MongoDB chat_history when database is available."""
        history_col = self._get_collection("chat_history")
        if history_col is None:
            return

        try:
            history_col.insert_one(
                {
                    "session_id": session_id,
                    "query": question,
                    "answer": answer,
                    "citations": [c.model_dump() for c in validation.citations],
                    "rejected_citations": [c.model_dump() for c in validation.rejected_citations],
                    "validation_status": validation.validation_status,
                    "source_ids": [s.chunk_id for s in sources],
                    "created_at": datetime.now(timezone.utc),
                }
            )
        except Exception as exc:
            logger.warning(f"Could not persist chat history: {type(exc).__name__}")

    def answer_question(
        self,
        question: str,
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
        session_id: Optional[str] = None,
        persist_history: bool = True,
    ) -> QueryResponse:
        """Run the full 7-step RAG pipeline for a user question."""
        clean_question = (question or "").strip()
        if not clean_question:
            raise ValueError("Question must not be empty.")

        logger.info("Processing RAG query via orchestration service.")

        # Steps 2-4: Embed query, retrieve from FAISS, hydrate from MongoDB
        sources = self._retrieve_and_hydrate(
            question=clean_question,
            top_k=top_k,
            document_ids=document_ids,
        )

        if not sources:
            return QueryResponse(
                query=clean_question,
                answer="No relevant content found in the uploaded documents for your query.",
                citations=[],
                rejected_citations=[],
                validation_status="no_sources",
                model_used=None,
                sources=[],
                session_id=session_id,
            )

        # Step 5: Construct structured RAG context
        structured_context: StructuredContext = build_rag_context(sources)

        # Step 6: Generate grounded answer via Gemini service
        gen_result: GenerationResult = gemini_service.generate_rag_answer(
            question=clean_question,
            context=structured_context,
        )

        if not gen_result.success:
            logger.warning(
                f"RAG generation failed ({gen_result.error_type}): {gen_result.error_message}"
            )
            return QueryResponse(
                query=clean_question,
                answer=(
                    "Unable to generate an answer from the language model at this time. "
                    f"({gen_result.error_type or 'GenerationError'})"
                ),
                citations=[],
                rejected_citations=[],
                validation_status="generation_failed",
                model_used=gen_result.model_used,
                sources=sources,
                session_id=session_id,
            )

        # Step 7: Validate citations against retrieved source metadata
        validation: CitationValidationResult = citation_engine.validate_citations(
            generated_answer=gen_result.answer,
            retrieved_sources=sources,
        )

        active_session_id = session_id or str(ObjectId())
        if persist_history:
            self._persist_history(
                session_id=active_session_id,
                question=clean_question,
                answer=validation.answer,
                validation=validation,
                sources=sources,
            )

        return QueryResponse(
            query=clean_question,
            answer=validation.answer,
            citations=validation.citations,
            rejected_citations=validation.rejected_citations,
            validation_status=validation.validation_status,
            model_used=gen_result.model_used,
            sources=sources,
            session_id=active_session_id,
        )

    def answer_query(self, request: QueryRequest) -> QueryResponse:
        """Execute end-to-end RAG Q&A from a structured QueryRequest."""
        return self.answer_question(
            question=request.query,
            top_k=request.top_k,
            document_ids=request.document_ids,
            session_id=request.session_id,
        )

    def answer_query_stream(self, request: QueryRequest) -> Generator[str, None, None]:
        """Yield Server-Sent Events (SSE) payloads for an orchestrated RAG response."""
        response = self.answer_query(request)
        sources_data = [s.model_dump() for s in response.sources]
        yield f"data: {json.dumps({'type': 'sources', 'sources': sources_data})}\n\n"
        yield f"data: {json.dumps({'type': 'token', 'text': response.answer})}\n\n"
        citations_data = [c.model_dump() for c in response.citations]
        yield f"data: {json.dumps({'type': 'done', 'citations': citations_data})}\n\n"


rag_service = RAGService()
