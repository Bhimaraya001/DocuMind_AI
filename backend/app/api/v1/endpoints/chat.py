"""Chat and RAG Question Answering API endpoints."""

from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.core.database import get_database
from app.models.chat import AskRequest, AskResponse, QueryRequest, QueryResponse
from app.services.document_service import document_service
from app.services.rag_service import rag_service

router = APIRouter()


@router.post(
    "/ask",
    response_model=AskResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask Question Against a Specific Document",
)
def ask_document(request: AskRequest) -> AskResponse:
    """Validate document ID and question, run RAG orchestration, and return answer, citations, and source metadata."""
    if not ObjectId.is_valid(request.document_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document_id format. Expected a 24-character hexadecimal ObjectId.",
        )

    try:
        doc = document_service.get_document_detail(request.document_id)
    except RuntimeError as db_err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(db_err),
        )

    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with ID '{request.document_id}' not found.",
        )

    if doc.status.value != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Document '{request.document_id}' is not ready for querying (status: {doc.status.value}).",
        )

    try:
        rag_res = rag_service.answer_question(
            question=request.question,
            top_k=request.top_k,
            document_ids=[request.document_id],
            persist_history=False,
        )
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(ve),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process question: {type(exc).__name__}",
        )

    if rag_res.validation_status == "generation_failed":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=rag_res.answer,
        )

    answer_text = rag_res.answer
    if rag_res.validation_status == "no_sources":
        answer_text = "No relevant content found in the specified document for your question."

    return AskResponse(
        document_id=request.document_id,
        question=rag_res.query,
        answer=answer_text,
        citations=rag_res.citations,
        rejected_citations=rag_res.rejected_citations,
        validation_status=rag_res.validation_status,
        model_used=rag_res.model_used,
        sources=rag_res.sources,
    )


@router.post(
    "/query",
    response_model=QueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask Question with Source Citations",
)
def query_documents(request: QueryRequest) -> QueryResponse:
    """Submit a user question to be answered using dense vector search and Google Gemini.

    Returns the generated answer along with page-level citations and retrieved source passages.
    """
    try:
        return rag_service.answer_query(request)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate answer: {str(e)}",
        )


@router.post(
    "/stream",
    summary="Stream Answer Tokens via Server-Sent Events (SSE)",
)
def stream_query_documents(request: QueryRequest) -> StreamingResponse:
    """Stream AI answer tokens in real-time, followed by verified citations payload."""
    return StreamingResponse(
        rag_service.answer_query_stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/history",
    summary="Get Conversation History",
)
def get_chat_history(
    session_id: Optional[str] = Query(default=None),
    limit: int = Query(default=20, le=50),
) -> dict:
    """Fetch recent questions, answers, and citations."""
    db = get_database()
    if db is None:
        return {"history": []}

    query_filter = {}
    if session_id:
        query_filter["session_id"] = session_id

    records = list(
        db["chat_history"].find(query_filter, {"_id": 0}).sort("created_at", -1).limit(limit)
    )
    return {"history": records}
