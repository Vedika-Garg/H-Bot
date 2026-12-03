# HBot — Himalayan Crest Multispeciality Hospital

A modular **educational prototype** using the uploaded 2026–27 hospital handbook. The FAQ knowledge base and doctor directory both originate from that document. This is not a live integration with the real hospital.

## Stack

- Streamlit frontend, FastAPI REST API
- PostgreSQL / SQLAlchemy for patient, doctor, schedule, slot, appointment records
- MongoDB Atlas Vector Search (cosine) for hospital handbook FAQ retrieval
- Local `all-MiniLM-L6-v2` sentence embeddings (384 dimensions)
- LangGraph router with three specialist nodes: FAQ, doctor and appointment
- Groq or Gemini free-tier API (availability, eligibility and rate limits vary)
- LangGraph SQLite checkpointer for persistent human confirmation

## Setup (Python 3.11 recommended)

1. Create a virtual environment and install packages:

   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env`, set your PostgreSQL credentials, MongoDB Atlas connection string and a free-tier Groq or Gemini API key. **Do not commit `.env`.**

3. Create the PostgreSQL database `hbot` (or update `DATABASE_URL`). Then from the **HBot project root** run:

   ```bash
   python -m data.seed
   ```

   This creates the tables, seeds **28 handbook-listed doctors**, their documented recurring OPD schedules, and generates **30 days of 30-minute slots**. The emergency physician has no routine OPD slots because the handbook specifies rotational duty.

4. In MongoDB Atlas, create a Vector Search index named `faq_vector_index` on `hbot.faq_chunks` using this definition:

   ```json
   {"fields":[{"type":"vector","path":"embedding","numDimensions":384,"similarity":"cosine"}]}
   ```

   Wait until the index is READY. MongoDB Atlas must support `$vectorSearch` for your cluster and plan.

5. Ingest the **included handbook PDF** into MongoDB:

   ```bash
   python -m embeddings.create_embeddings --pdf data/hospital_faq.pdf
   ```

6. Start the backend and frontend in separate terminals from the project root:

   ```bash
   uvicorn backend.main:app --reload
   streamlit run frontend/app.py
   ```

   Swagger API docs: `http://localhost:8000/docs`.

## APIs

- `POST /patients/` registration, `POST /patients/verify`, `GET /patients/{patient_id}?phone=...`
- `GET /departments/`
- `GET /doctors/`, `GET /doctors/search?department=...`, `GET /doctors/{doctor_id}`
- `POST /schedules/`, `PUT /schedules/{schedule_id}`, `GET /schedules/doctor/{doctor_id}`
- `POST /slots/generate`, `GET /slots/available?doctor_id=...&slot_date=YYYY-MM-DD`
- `POST /appointments/`, `GET /appointments/patient/{patient_id}?phone=...`, `GET /appointments/{id}?patient_id=...&phone=...`, `PUT /appointments/{id}`, `DELETE /appointments/{id}`

## Example chatbot prompts

- “What are the ICU visiting hours?”
- “Which doctors are available in cardiology?”
- “I have a recurring skin rash. Which department should I visit?”
- “Register a patient named Ravi Sharma, age 24, phone 9876543210.”
- “Show available slots for doctor 1.”
- “Book appointment for patient 1, phone 9876543210, doctor 1, slot 12.”
- “View appointments for patient 1, phone 9876543210.”
- “Reschedule appointment 1 to slot 20; patient 1, phone 9876543210.”
- “Cancel appointment 1; patient 1, phone 9876543210.”

For booking, updating and cancelling, the agent **pauses for confirmation**. Type `CONFIRM` or `NO`. Patient registration is a separate API operation. The model extracts structured IDs from natural language; when information is missing it asks for details.

## File responsibilities

- `embeddings/create_embeddings.py`: PDF → chunks → local embeddings → MongoDB Atlas
- `embeddings/vector_search.py`: reusable `similarity_search(query, top_k)` using Atlas cosine vector index
- `agents/faq.py`: handbook-only RAG response with abstention when evidence is missing
- `agents/doctor.py`: API-grounded doctor information and cautious department navigation
- `agents/appointment.py`: structured appointment commands and LangGraph human interrupts
- `agents/workflow.py`: router, three specialized nodes, persistent checkpointer
- `backend/main.py`: REST API endpoints
- `backend/service.py`: booking transactions and slot generation
- `data/seed.py`: doctor data transcribed from handbook pp. 4–5

## Limitations and safeguards

- **Prototype only**: patient ID plus phone number is not production-grade authentication. Use verified login/OTP, RBAC, audit logs, encryption, rate limiting and privacy review before handling real patient information.
- LLM free tiers are limited and can change. No paid API fallback is configured.
- The doctor agent does not diagnose or prescribe. Emergency symptoms should be referred to emergency services.
- The FAQ agent uses handbook retrieval; it cannot guarantee zero hallucinations. Verify sensitive answers against cited pages.
- The schedule update endpoint is a demo admin endpoint without authentication. Protect it before deployment.
- Slot-generation dates use local hospital time; this baseline assumes Asia/Kolkata. Schedule edits preserve booked slots, so staff must reconcile existing bookings when changing schedules.
- The handbook states a two-hour advance-cancellation refund rule. This prototype does not process payments or refunds; those require a separate billing integration.
- The first run downloads the embedding model. Scanned PDFs need OCR.
- The bundled PDF and sample records are for demonstration, not a verified live directory.
