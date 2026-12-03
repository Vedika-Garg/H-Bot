
"""Hospital FAQ agent using MongoDB RAG and Groq."""

from langchain_core.messages import SystemMessage, HumanMessage
from embeddings.vector_search import similarity_search
from agents.llm import llm


FALLBACK = "I couldn't find this information in the available hospital documentation."


def answer(query):
    # Retrieve relevant PDF chunks.
    chunks = similarity_search(query, top_k=5)

    # Return fallback if no sufficiently similar chunks are found.
    if not chunks or max(c.get("score", 0) for c in chunks) < 0.55:
        return FALLBACK

    # Combine retrieved text with page references.
    context = "\n\n".join(
        f"[Page {c['page']}] {c['text']}"
        for c in chunks
    )

    # Instructions for the LLM.
    system_prompt = (
        "You are the HBot hospital FAQ assistant. "
        "Answer only using the provided hospital handbook excerpts. "
        "Do not invent information. "
        "If the excerpts do not contain the answer, respond exactly: "
        + FALLBACK + " "
        "Cite the relevant handbook page numbers. "
        "Do not provide medical diagnoses."
    )

    # Generate the answer.
    response = llm().invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=f"HANDBOOK EXCERPTS:\n{context}\n\nQUESTION: {query}"
        )
    ])

    return str(response.content)
