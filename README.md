# CIS Degree Planner 🎓

A desktop degree-planning application that helps **California State University San Marcos (CSUSM) Computer Information Systems students** evaluate their academic progress, identify remaining degree requirements, understand prerequisite dependencies, and receive AI-assisted elective recommendations.

Originally developed as a **five-member senior capstone project** at CSUSM. This repository is a portfolio version of the collaborative project, with my individual contributions documented below.

## Project Overview

Planning a degree can require students to manually compare their transcript against degree requirements, prerequisites, electives, and course dependencies.

CIS Degree Planner was developed to make that process easier.

Students can enter their coursework manually or import transcript information from a PDF. The application processes that information against structured CIS degree requirements and presents the results through an interactive dashboard.

The system can identify:

* Completed courses
* Courses currently in progress
* Remaining degree requirements
* Degree completion progress
* Prerequisite relationships
* Potential course-planning bottlenecks
* Elective options based on student interests

The application also includes an **AI-assisted elective recommendation system powered by Groq and Llama 3.3 70B**.

---

## Core Features

### 📄 PDF Transcript Processing

Students can upload an academic transcript as a PDF.

The application uses **pdfplumber** to extract transcript information and convert relevant coursework into structured data that can be evaluated by the degree-planning system.

### ✏️ Manual Course Entry

Students who do not want to upload a transcript can manually enter their academic history.

The interface supports:

* Multiple academic terms
* Dynamic course rows
* Subject and course-number selection
* Custom course entry
* Grade information
* Adding and removing courses
* Editing previously entered coursework

Course information is validated against structured course data before being stored.

### 📊 Degree Progress Dashboard

The dashboard provides students with a centralized view of their academic progress.

Students can review:

* Completed requirements
* In-progress coursework
* Remaining requirements
* Overall degree progress
* Course-planning information

**Matplotlib** is used to visualize degree completion and academic progress.

### 🔗 Prerequisite & Degree Requirement Analysis

The application evaluates coursework against structured CIS degree requirements and prerequisite relationships.

Academic requirement calculations are handled separately from the AI recommendation system so that degree completion is based on predefined academic rules rather than generative AI output.

### 🤖 AI-Assisted Elective Recommendation

The application includes an elective recommendation assistant built using the **Groq Python SDK** and:

`llama-3.3-70b-versatile`

Students answer four questions about:

1. Learning preferences
2. Academic interests
3. Preferred workload
4. Career goals

The application combines these responses with the student's remaining eligible courses and sends the constrained information to the language model.

The model is instructed to recommend **one appropriate elective** and explain why it matches the student's preferences.

---

## AI Design & Safeguards

Generative AI is used only for **elective recommendation**, not for determining whether a student has satisfied graduation requirements.

This separation was intentional.

### Deterministic Degree Auditing

Degree requirements, completed courses, and prerequisite relationships are evaluated using structured application data and program logic.

The LLM does **not** determine whether a student has completed their degree.

### Constrained Recommendation Context

Rather than asking the model to generate arbitrary CS/CIS courses, the recommendation prompt supplies the student's available/remaining course options and approved elective information.

This reduces the possibility of recommending courses outside the application's known course set.

### Structured User Input

The recommendation system gathers information through four predefined questions instead of relying on an unrestricted prompt.

This provides the model with consistent context regarding the student's:

* Interests
* Learning preferences
* Workload preferences
* Career goals

### Single-Course Recommendation

The model is instructed to return one recommendation based on the provided options rather than generating an unrestricted academic plan.

These safeguards keep AI in an **advisory role**, while deterministic program logic remains responsible for academic progress calculations.

---

## Technology Stack

### Application

* **Python**
* **CustomTkinter**
* **Tkinter**

### Data & Document Processing

* **JSON**
* **pdfplumber**

### Data Visualization

* **Matplotlib**

### AI

* **Groq Python SDK**
* **Llama 3.3 70B Versatile**

### Development & Collaboration

* **Git**
* **GitHub**
* **Visual Studio Code**
* **Agile team development**

---

## High-Level System Flow

```text
Student
   │
   ▼
Login / Sign Up
   │
   ▼
Academic History
   │
   ├───────────────┐
   ▼               ▼
Manual Entry    PDF Transcript
   │               │
   └───────┬───────┘
           ▼
     Course Data
           │
           ▼
 Degree Requirement
      Evaluation
           │
     ┌─────┼─────────┐
     ▼     ▼         ▼
Completed In Progress Remaining
     │     │         │
     └─────┼─────────┘
           ▼
    Progress Dashboard
           │
     ┌─────┴─────────────┐
     ▼                   ▼
Degree Planning     AI Elective
                    Recommendation
```

---

# My Contributions

My primary responsibilities centered on **front-end application development, academic-history management, dashboard integration, UI/UX, and systems analysis**.

## Manual Course Entry System

I designed and developed the manual academic-history interface used to enter and modify student coursework.

The feature supports:

* Dynamic course rows
* Multiple academic terms
* Course subject and number selection
* Course descriptions
* Attempted-course information
* Grade entry
* Adding and removing courses
* Custom/"Other" course entry
* Scrollable course-entry interfaces

Course selections are populated using structured course-requirement data rather than requiring users to manually type every course.

## Academic Data Persistence

Implemented functionality for saving manually entered academic information into the application's JSON-based user data.

The system also reloads existing academic history when a student returns to edit their courses, allowing the interface to function as both an **entry and editing workflow**.

## Dashboard Integration

Developed and integrated major portions of the main dashboard and connected academic-history editing to the dashboard workflow.

A student can move through:

```text
Dashboard
    ↓
Edit Courses
    ↓
Manual Academic History
    ↓
Save Changes
    ↓
Dashboard
```

without rebuilding their academic information from scratch.

## UI/UX Development

Worked extensively on improving the usability and consistency of the desktop interface.

This included:

* Dashboard layout
* Manual-entry layout
* Scrollable interfaces
* Dynamic term sections
* Course-row alignment
* Navigation behavior
* Editing workflows
* Reducing unnecessary form fields
* Improving interaction between application screens

## Systems Analysis & Documentation

In addition to development, I contributed to the project's systems-analysis and project-management work, including:

* User requirements
* Activity diagrams
* Process analysis
* Cost-benefit analysis
* Project documentation
* System documentation and report revisions

---

## Data Architecture

The academic prototype uses **JSON-based persistence**.

Student information is organized around data such as:

```text
Student
│
├── Account Information
│
├── Academic History
│   ├── Academic Terms
│   └── Courses
│
└── Degree Progress
```

Course-requirement information is maintained separately from individual student records.

This allows application logic to compare a student's academic history against structured degree requirements.

---

## Engineering Challenges

### Maintaining State Across Interfaces

Academic information needed to remain available as users moved between course entry and the dashboard.

The application persists student records and repopulates previously entered coursework when the editing interface is reopened.

### Dynamic Academic-History Entry

Students may have coursework spanning many semesters with different numbers of courses.

The manual-entry interface therefore needed to dynamically create terms and course rows while maintaining a usable scrollable interface.

### Processing Semi-Structured Transcript Data

PDF transcripts are not inherently structured application data.

The project uses `pdfplumber` to extract transcript content before converting relevant information into data the degree-audit system can evaluate.

### Separating AI From Academic Rules

An important architectural decision was preventing generative AI from becoming the source of truth for graduation progress.

AI recommendations remain advisory, while structured application logic handles degree-requirement evaluation.

---

## Installation

### Requirements

* Python 3
* pip

Clone the repository:

```bash
git clone https://github.com/aaliyab12/cis-degree-planner.git
cd cis-degree-planner
```

Create a virtual environment:

```bash
python3 -m venv venv
```

Activate it on macOS/Linux:

```bash
source venv/bin/activate
```

On Windows:

```bash
venv\Scripts\activate
```

Install the required Python packages:

```bash
pip install customtkinter pdfplumber matplotlib groq
```

---

## Groq API Configuration

The AI elective recommendation feature requires a Groq API key.

For security, API credentials are **not stored in this repository**.

Set your Groq API key as an environment variable before running the application.

### macOS/Linux

```bash
export GROQ_API_KEY="your_api_key_here"
```

### Windows PowerShell

```powershell
$env:GROQ_API_KEY="your_api_key_here"
```

Then start the application:

```bash
python3 main.py
```

---

## Security

API credentials are intentionally excluded from source control.

The application retrieves the Groq credential using:

```python
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
```

`.env` files, virtual environments, IDE configuration files, Python cache files, and other development artifacts are excluded through `.gitignore`.

---

## Project Limitations

This application was developed as an **academic prototype**, not as an official CSUSM advising system.

Degree-planning results should therefore not replace guidance from official university academic advisors or the official university degree-audit system.

---

## Future Improvements

Potential extensions include:

* Integration with official university course/catalog data
* Automated updates when degree requirements change
* Database-backed persistence
* Expanded transcript-format support
* Improved authentication
* Automated unit and integration testing
* Additional validation of AI recommendations
* Advisor-facing functionality
* Cloud or web deployment
* Expanded degree-program support

---

## Team Project & Attribution

CIS Degree Planner was originally developed collaboratively by a **five-member student team** as a senior capstone project at **California State University San Marcos**.

This repository is a **public portfolio version** of that collaborative project.

The application contains work from multiple team members. The **My Contributions** section above describes the areas I personally designed, developed, integrated, or documented.

---

## Academic Context

**Senior Capstone Project**
**Computer Information Systems**
**California State University San Marcos**
