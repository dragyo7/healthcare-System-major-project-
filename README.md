# Multilingual Clinical Decision Support System

An evidence-grounded clinical decision support (CDS) platform for doctors, front-desk staff and patients. It pairs a fast, deterministic drug-safety engine with a retrieval-augmented (RAG) assistant that refuses to answer when it can't cite a source, and it works in English, Hindi, Marathi and Gujarati.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-CDS%20gateway-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Express](https://img.shields.io/badge/Express-EHR%20API-000000?logo=express&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8-4479A1?logo=mysql&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-hybrid%20retrieval-008080)

Final-year major project, Computer Engineering, 2026. A research prototype, not a medical device.

**[Interface preview](https://healthcare-system-major-project-one.vercel.app)**: the web app only. Signing in needs the backend, which runs on your own computer (see [Run it](#run-it)).

## What it does

| Who | Workflow |
|---|---|
| **Doctor** | Screens prescriptions for drug–drug interactions and allergies before saving, sees citation-backed evidence quoted from FDA DailyMed labels, writes prescriptions and discharge summaries |
| **Patient** | Reviews active prescriptions and follow-up instructions in their own language, and asks recovery questions answered only from their doctor's care plan |
| **Front desk** | Registers patients, books appointments and issues single-use account activation links, with no access to clinical records |

## How it works

- **Deterministic drug safety:** 8 interaction rules, each quoting its DailyMed label passage, evaluated in memory. The rules are not yet clinician-reviewed, and the app says so. Medicine pairs with no rule are reported as unchecked, never as safe. Recognised allergy conflicts are rejected before a prescription can be saved; a medicine name the system does not know needs a written reason if the patient has a recorded medicine allergy. Pregnancy, kidney function (eGFR) and daily dose are compared with the medicine's own FDA label where the label states a limit, and anything that could not be compared is listed. Medicines of the same FDA class are pointed out. Existing conditions, liver function, age and weight are not checked.
- **Label quotes:** a question that names a medicine is answered by quoting its own FDA label word for word (`data/corpus_real`: 40,490 passages from 711 FDA labels for 708 medicines, 1,014 MedlinePlus topics, 5 CDC clinical pages and 5 Government of India treatment guidelines (2017) in `data/knowledge_sources/`), in any of the four languages. An unknown name is refused. Clinics add names, medicines and source pages without code changes: see `docs/CLINIC_KNOWLEDGE_GUIDE.md`.
- **Hybrid search for everything else:** dense embeddings (`bge-small-en`, FAISS) and BM25 search all 40,490 passages, reciprocal rank fusion merges them and a cross-encoder reranks. Up to 3 passages are quoted word for word, only when the reranker scores them as relevant; otherwise the app says it found no source. On 96 developer-written questions (not clinician reviewed) it answered none of the 40 unanswerable ones, but gave the key fact for only 28 of 56 answerable ones, refused 19 and quoted passages without the key fact for 9. Current ICMR guidelines are missing (copying them needs permission), and questions that describe a medicine without naming it are still sometimes answered from the wrong medicine ([DEC-108](DECISIONS.md)). On 34 questions about the five Indian guidelines that are included, it gave the key fact for 18 of 22 and refused all 12 it should ([DEC-107](DECISIONS.md)).
- **Safety guards:** anyone describing self-harm or an emergency happening now is routed straight to emergency numbers (108 / 112). General questions about an emergency are answered, with a call-108/112 line first. Prompt-injection attempts are rejected.
- **Multilingual:** questions are understood in all four languages, with drug names, doses and frequencies kept exact. Fixed messages are translated; quoted medical text stays in English.
- **Prescription OCR:** offline Tesseract.js reads printed prescription images; results stay drafts until a doctor confirms them. Tested only on generated images of one printed prescription, not on handwriting or real prescriptions.
- **Security:** role-based access on the doctor, patient and front-desk routes, per-user scoping against object-level access attacks, MySQL advisory locks so duplicate submissions create one record, and 48-hour single-use activation tokens.

## Architecture

```
React 19 + Vite frontend  (5173)
        │
Express EHR & security gateway  (5000) ── MySQL 8
        │   patient names and IDs removed before CDS calls
FastAPI CDS gateway  (8000)
   ├── drug_module           deterministic interaction + allergy engine
   ├── rag_module            hybrid retrieval, reranker, grounding verifier
   └── multilingual_module   query understanding + translated fixed messages
(prescription OCR and extraction run in the Express backend)
```

## Run it

Needs Node 20+, Python 3.11–3.12, MySQL 8 and about 8 GB of RAM.

```powershell
# one command (Windows PowerShell): checks MySQL, starts all three services, opens the app
npm start
```

Or start each service:

```bash
python -m uvicorn rag_module.api:app --host 127.0.0.1 --port 8000      # CDS gateway
cd "Portal Major P/Bhumi/Doctor portal/backend" && node server.js       # EHR API
cd frontend && npm run dev                                              # web app
```

Copy `.env.example` to `.env` and set your MySQL password and JWT secret first. Full steps: [docs/HOW_TO_RUN.md](docs/HOW_TO_RUN.md). Demo walkthroughs and test accounts: [docs/USER_STORIES_AND_DEMO_WORKFLOWS.md](docs/USER_STORIES_AND_DEMO_WORKFLOWS.md).

## Tests

The project ships integration and security suites: route authorisation and object-level access checks, prescription locking under concurrent requests, activation-token isolation, RAG regression, CDS gateway, multilingual and frontend build checks. See the [technical overview](docs/TECHNICAL_OVERVIEW.md#9-automated-test-suites--empirical-verification) for the commands.

## Limitations

- Research prototype: no clinical trials or regulatory clearance; it supports, never replaces, a clinician.
- The deterministic engine covers 8 interaction rules; other pairs are reported as unchecked.
- Answer accuracy is measured by `evaluation/run_answer_facts.py` and is not 100%; the question sets were written by the developers, not clinicians, and the Hindi, Marathi and Gujarati text has not been checked by native speakers.
- Answers are quoted from sources, not written by a language model. The small local generator was measured and is not good enough to use. Method, results and gaps: [RAG evaluation](docs/RAG_EVALUATION.md).

## Documentation

[Technical overview](docs/TECHNICAL_OVERVIEW.md) · [Architecture](docs/ARCHITECTURE.md) · [API reference](docs/API_REFERENCE.md) · [How to run](docs/HOW_TO_RUN.md)

## Team

Major project, Department of Computer Engineering, SVPCET Nagpur. Repository maintained by [Abhyudaya Aware](https://github.com/dragyo7).
