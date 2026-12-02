\# DocuMind AI – Intelligent Document Analysis \& Question Answering



DocuMind AI is an AI-powered document intelligence system that allows users to upload documents and ask questions in natural language. It uses Retrieval-Augmented Generation (RAG) to retrieve relevant information and generate context-aware answers with source citations.



\## Features



\- \*\*Document Upload:\*\* Upload PDF and DOCX documents.

\- \*\*Text Extraction:\*\* Extract text from digital PDFs and DOCX files.

\- \*\*OCR Support:\*\* Extract text from scanned PDF documents.

\- \*\*Document Chunking:\*\* Split extracted text into smaller, overlapping chunks.

\- \*\*Semantic Search:\*\* Generate embeddings and retrieve relevant content using FAISS.

\- \*\*AI Question Answering:\*\* Use Google's Gemini API to generate answers grounded in retrieved document content.

\- \*\*Source Citations:\*\* Display source filenames, page numbers, and relevant text snippets.

\- \*\*Document Management:\*\* View, upload, and delete documents through the dashboard.



\## Tech Stack



| Layer | Technologies |

|---|---|

| Frontend | React, Vite, Tailwind CSS |

| Backend | Python, FastAPI |

| Database | MongoDB |

| Document Processing | PyMuPDF, python-docx |

| OCR | Tesseract, pytesseract, Poppler |

| Embeddings | Sentence Transformers (`all-MiniLM-L6-v2`) |

| Vector Search | FAISS |

| Generative AI | Google Gemini API |

| API Testing | Swagger UI, pytest |



\## Architecture



```text

&#x20;               User

&#x20;                |

&#x20;                v

&#x20;         React Frontend

&#x20;                |

&#x20;                v

&#x20;         FastAPI Backend

&#x20;                |

&#x20;       Document Processing

&#x20;                |

&#x20;       Text Extraction / OCR

&#x20;                |

&#x20;          Text Chunking

&#x20;                |

&#x20;         Embedding Model

&#x20;                |

&#x20;            FAISS

&#x20;                |

&#x20;         Relevant Chunks

&#x20;                |

&#x20;         Gemini API

&#x20;                |

&#x20;      Citation Validation

&#x20;                |

&#x20;       Answer with Sources

&#x20;                |

&#x20;                v

&#x20;          React Frontend

```



\## RAG Workflow



1\. User uploads a PDF or DOCX document.

2\. The backend extracts text from the document.

3\. Extracted text is divided into overlapping chunks.

4\. Sentence Transformers generates vector embeddings.

5\. Embeddings are stored and indexed using FAISS.

6\. User submits a question.

7\. The system retrieves relevant chunks using semantic similarity search.

8\. Retrieved content is passed to Gemini as context.

9\. Gemini generates an answer based on the retrieved information.

10\. The system validates citations and returns the answer with source references.



\## Project Structure



```text

DocuMind-AI/

│

├── backend/

│   ├── app/

│   │   ├── api/v1/endpoints/

│   │   ├── core/

│   │   ├── models/

│   │   └── services/

│   │       └── parsers/

│   ├── requirements.txt

│   └── .env.example

│

├── frontend/

│   ├── src/

│   │   ├── components/

│   │   ├── pages/

│   │   └── services/

│   ├── package.json

│   └── .env.example

│

├── data/

│   ├── uploads/

│   └── faiss\_indexes/

│

└── README.md

```
<img width="1361" height="641" alt="image" src="https://github.com/user-attachments/assets/7d3fecc1-263f-49bc-af98-ac1e2a36b0a6" />
<img width="1364" height="676" alt="image" src="https://github.com/user-attachments/assets/eda27fae-d659-484f-8540-c118775a5a6e" />

<img width="1340" height="632" alt="image" src="https://github.com/user-attachments/assets/846a2389-943e-4418-9082-04e3386fc937" />


\## Getting Started



\### Prerequisites



\- Python 3.12

\- Node.js and npm

\- MongoDB

\- Tesseract OCR and Poppler (for scanned PDF processing)

\- Google Gemini API key



\### 1. Clone the repository



```bash

git clone https://github.com/YOUR\_USERNAME/DocuMind-AI.git

cd DocuMind-AI

```



\### 2. Configure the backend



```bash

cd backend

python -m venv .venv

```



Activate the virtual environment on Windows:



```powershell

.venv\\Scripts\\Activate.ps1

```



Install dependencies:



```bash

pip install -r requirements.txt

```



Configure your environment variables using `backend/.env.example`. Add your MongoDB connection settings and Gemini API key. Never commit your actual `.env` file.



Start MongoDB and run the backend:



```bash

uvicorn app.main:app --reload

```



Backend: `http://localhost:8000`



API documentation: `http://localhost:8000/docs`



\### 3. Configure the frontend



Open another terminal:



```bash

cd frontend

npm install

```



Create a `.env` file based on `frontend/.env.example` and configure:



```env

VITE\_API\_BASE\_URL=http://localhost:8000

```



Start the frontend:



```bash

npm run dev

```



Frontend: `http://localhost:5173`



\## API Endpoints



| Method | Endpoint | Description |

|---|---|---|

| POST | `/api/v1/documents/upload` | Upload a document |

| GET | `/api/v1/documents` | List documents |

| GET | `/api/v1/documents/{doc\_id}` | Get document details |

| DELETE | `/api/v1/documents/{doc\_id}` | Delete a document |

| GET | `/api/v1/documents/{doc\_id}/file` | Retrieve original file |

| POST | `/api/v1/chat/ask` | Ask a question about a document |

| POST | `/api/v1/chat/query` | Submit a general or multi-document query |



\## Testing



The backend includes tests for its foundation, document ingestion, chunking, embeddings, and RAG functionality.



Run the test suite from the backend directory:



```bash

pytest

```



\## Current Status



The core application workflow has been implemented and tested locally, including document upload, processing, semantic retrieval, AI question answering, source citations, and document deletion.



\## Future Improvements



\- Cloud deployment and production configuration.

\- Authentication and user-specific document management.

\- Improved retrieval and answer evaluation.

\- Support for additional document formats.

\- Performance optimization for large document collections.



\## Author



Developed as a portfolio project to explore Retrieval-Augmented Generation, semantic search, document processing, and full-stack AI application development.

