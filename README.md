# 🤖 HireLens

### AI-Powered Recruitment Assistant | Multi-Agent Recruitment Automation

<div align="center">

**Smarter Screening. Explainable Matching. Human-Centred Hiring.**

An intelligent recruitment platform that streamlines resume screening, job matching, candidate ranking and interview coordination using a modular multi-agent architecture.

<br/>

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.62+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![MCP](https://img.shields.io/badge/Integration-MCP-315B52?style=for-the-badge)
![License](https://img.shields.io/badge/Project-Academic%20%7C%20Portfolio-8A6DB1?style=for-the-badge)

</div>

---

## 📖 Overview

**HireLens** is an AI-powered recruitment decision-support system designed to simplify and organize the hiring workflow.

The platform uses a multi-agent architecture in which specialized agents collaborate to perform different recruitment tasks, including resume screening, job compatibility analysis, candidate ranking and interview scheduling.

Instead of relying on opaque automated decisions, HireLens provides explainable matching scores backed by resume evidence, allowing recruiters to review candidates and retain complete control over hiring decisions.

## ✨ Key Features

<table>
<tr>
<td width="50%">

### 📄 Resume Screening
Upload PDF, DOCX and TXT resumes with automated information extraction and profile correction.

</td>
<td width="50%">

### 🎯 Intelligent Job Matching
Evaluate candidate profiles against job descriptions, required skills and job criteria.

</td>
</tr>
<tr>
<td>

### 📊 Candidate Ranking
Generate candidate rankings with explainable scores and supporting resume evidence.

</td>
<td>

### 🤖 Multi-Agent Architecture
Four specialized agents coordinate recruitment tasks through a central orchestrator.

</td>
</tr>
<tr>
<td>

### 🔌 MCP Integration
Dedicated MCP servers for resume parsing, ATS operations and calendar coordination.

</td>
<td>

### 📅 Interview Coordination
Schedule candidate interviews while checking for scheduling conflicts.

</td>
</tr>
<tr>
<td>

### 📝 Interview Feedback
Record interview feedback and evaluation details for candidates.

</td>
<td>

### 📈 Reports & Analytics
Generate and export job-wise recruitment reports in CSV format.

</td>
</tr>
</table>

## 🏗️ System Architecture

HireLens follows a modular architecture that separates the user interface, orchestration layer, specialized agents, supporting services and database operations.

### 🧠 Specialized Agents

| Agent | Responsibility |
|:---|:---|
| Resume Screening Agent | Resume processing and candidate information extraction |
| Job Matching Agent | Candidate-to-job compatibility evaluation |
| Candidate Ranking Agent | Candidate scoring, ranking and evidence-based explanations |
| Interview Coordination Agent | Interview scheduling and coordination |

### 🔗 MCP Servers

| Server | Responsibility |
|:---|:---|
| Resume Parser MCP | Resume parsing and extraction tools |
| ATS MCP | Candidate and recruitment operations |
| Calendar MCP | Interview scheduling and calendar operations |

### 🔄 Recruitment Workflow

```mermaid
flowchart TD
    A[Recruiter] --> B[Streamlit UI]
    B --> C[Central Orchestrator]
    C --> D[Resume Screening Agent]
    D --> E[Job Matching Agent]
    E --> F[Candidate Ranking Agent]
    F --> G[Interview Coordination Agent]
    D --> H[Resume Parser MCP]
    E --> I[ATS MCP]
    G --> J[Calendar MCP]
    F --> K[Evidence-Based Results]
    K --> L[Recruiter Review]
    G --> L
```

## 📁 Project Structure

```text
HireLens/
│
├── agents/                  # Specialized recruitment agents
│   ├── resume_screening_agent.py
│   ├── job_matching_agent.py
│   ├── candidate_ranking_agent.py
│   └── interview_coordination_agent.py
│
├── core/                    # Agent communication and A2A-style messaging
│
├── database/                # SQLite database and repository
│
├── mcp_servers/             # MCP servers and gateway
│
├── services/                # Business logic and supporting services
│
├── ui/                      # Streamlit interface and application pages
│   └── pages/
│
├── assets/                  # Logos, banners and illustrations
│
├── tests/                   # Automated test suite
│
├── tools/                   # Supporting utilities
│
├── app.py                   # Application entry point
├── config.py                # Application configuration
├── orchestrator.py          # Central workflow orchestration
│
├── requirements.txt          # Core dependencies
└── requirements-dev.txt      # Development dependencies
```

## 🛠️ Tech Stack

| Category | Technology | Purpose |
|:---|:---|:---|
| Language | Python | Core application development |
| Frontend | Streamlit | Interactive recruitment dashboard |
| Database | SQLite | Persistent candidate and recruitment data |
| Agent Architecture | Multi-Agent System | Specialized task execution |
| Communication | A2A-style messaging | Agent-to-agent coordination |
| Tool Integration | Model Context Protocol (MCP) | Structured tool access |
| Resume Processing | PyMuPDF, python-docx | PDF and DOCX extraction |
| Data Processing | Pandas | Data handling and reporting |
| Retrieval | Keyword + Vector Search | Candidate evidence retrieval |
| Vector Database | ChromaDB (optional) | Vector-based retrieval |
| Testing | Pytest | Automated testing |

## 🚀 Installation & Setup

### 1️⃣ Clone the repository

```bash
git clone https://github.com/Jeevidhaa/Hirelens.git
cd Hirelens
```

### 2️⃣ Create a virtual environment

```bash
python -m venv .venv
```

Activate on Windows:

```powershell
.venv\Scripts\activate
```

### 3️⃣ Install dependencies

```bash
pip install -r requirements-dev.txt
```

### 4️⃣ Configure environment variables

Create a `.env` file in the project root using `.env.example` as a reference.

Gemini integration is optional. The application can run without an API key.

### 5️⃣ Launch HireLens

```bash
python -m streamlit run app.py
```

Open the application at:

`http://localhost:8501`

### 6️⃣ Run automated tests

```bash
pytest
```

> **Optional:** Install additional dependencies from `requirements-rag.txt` to enable the optional vector retrieval setup. Keyword-based retrieval remains available without it.

## 🛡️ Design Principles

| Principle | Implementation |
|:---|:---|
| Human-in-the-loop | Recruiters make all final hiring decisions |
| Explainability | Matching scores include supporting resume evidence |
| Modularity | Recruitment responsibilities are separated into specialized agents |
| Separation of Concerns | UI, agents, services, database and tools have distinct responsibilities |
| Responsible AI | The system does not automatically reject candidates |

## 🎯 Project Objective

HireLens explores the application of multi-agent systems, AI-assisted recruitment workflows, explainable candidate evaluation and standardized tool integration.

The goal is to make recruitment workflows more organized and transparent while keeping human judgment at the centre of the hiring process.

---

<div align="center">

###  Built with Python, Streamlit & Multi-Agent Architecture

**HireLens — Bringing Intelligence and Transparency to Recruitment.**

⭐ If you find this project interesting, consider giving it a star!

</div>
