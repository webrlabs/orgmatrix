# Requirements Document: AI-Powered Personnel and Project Management Platform

**Version:** 1.0  
**Author:** Justin Weber  
**Date:** 2025-04-15

---

## 1. Purpose

This application assists government R&D organizations in identifying and assigning the best-fit personnel to projects based on expertise and experience. It automatically creates structured personnel profiles from uploaded resumes and matches them to projects using skill alignment.


---

## 2. User Roles

| Role                | Description                                                                 |
|---------------------|-----------------------------------------------------------------------------|
| **Admin**           | Full access. Manages all users, profiles, and projects.                     |
| **Project Manager** | Creates projects and views match results.                                   |
| **User (Employee)** | Uploads resume and views/edits their own profile.                           |

---

## 3. Functional Requirements

### 3.1 Profile Management
- Users can create, view and edit their own profile.
- Admins can view and edit all profiles.
- Profiles are auto-generated from resumes but can be manually edited.
- Profile fields include:
  - Name
  - Email
  - Education
  - Experience
  - Skills
  - Certifications
  - Current projects (based on project assignments)
    - Title
    - Hours worked / Hours allotted
  - Previous projects (based on project assignments)
    - Title
    - Hours worked / Hours allotted
  - Supervisor
  - Availability (full-time, part-time, in hours)
- Optional fields:
  - LinkedIn URL
  - GitHub username
  - ORCID iD

### 3.2 Resume Upload and Parsing
- Users can upload a resume in PDF format.
- The system parses the resume to extract (Using a LLM):
  - Full name
  - Email address
  - Education
  - Work experience (title, company, years)
  - Skills
  - Certifications
- Data is stored in a structured format (JSON and database).

### 3.3 Project Management
- Project Managers can create new projects with:
  - Title
  - Description
  - Start and end dates (computed from tasks if not provided)
  - List of tags for easy searching (e.g., "FWP", "MYRP", "BIL", "R&D", "AI", "ML")
- For each project, they can add Tasks, which include:
  - Title
  - Description
  - Required skills
  - Start and end dates
  - Status (Not started, In progress, Completed, Blocked)
  - Task assignees
    - Mark one as lead
    - Provide estimated hours
  - Budget (optional)
  - Task dependencies (optional)
  - Subcontracts (optional)
    - Title
    - Description
    - Start and end dates
    - Required skills
    - Status (Not started, In progress, Completed, Blocked)
    - Statement of Work (SOW)
    - Budget
- Projects are stored in a structured format (JSON and database).
- Projects are versioned to track changes over time.

### 3.4 Gantt Chart
- Visual representation of project timelines and task dependencies.
- Interactive Gantt chart showing:
  - Project start and end dates
  - Task start and end dates
  - Task dependencies (arrows between tasks)
  - Task assignees (color-coded by role)
  - Task status (color-coded: red for blocked, green for completed, yellow for in progress)
  - Milestones (optional)
  - Deliverables (optional)
  - Hover-over tooltips with task details
  - Clickable tasks to view/edit details
  - The Current date line (vertical line) to indicate the current date
- Users can zoom in/out and pan the Gantt chart.
- Users can click on tasks to view details and edit them.
- User can create new tasks, Milestones, and deliverables  from the Gantt chart interface.

### 3.5 Personnel Matching
- System calculates a match score using rule-based logic (skill overlap).
- For each project, returns a ranked list of top-matching personnel.
- Match score is based on percentage of shared skills.

### 3.6 Match Results UI
- Displays ranked personnel list per task.
- Shows:
  - Person name
  - Skill matches
  - Match score
  - Link to full profile

### 3.7 Personal Dashboard
- Custom dashboard for each user, shows:
  - Current projects and tasks
    - Four columns for Not started, In progress, Completed, Blocked, tasks with:
      - Project name
      - Task name
      - Hours allotted
      - Percentage of hours worked
  - Total hours worked vs. hours allotted, with FTE (Full-Time Equivalent) calculation
  - Skill gaps (skills needed for current projects but not in profile)
  - Previous projects and tasks
  - Performance metrics (e.g., task completion rate, hours worked)

### 3.8 Staffing Dashboard
- Organizational view for managers to see:
  - Staffing levels (FTE) per project
  - Skill gaps across the organization
    - Hiring needs based on project requirements
    - Skill shortages
    - Skill surpluses
    - Upskilling opportunities

### 3.9 Document Parser
- System parses documents (e.g., reports, presentations) to extract key information using a large language model.
- Extracted data includes:
  - Title
  - Authors
  - Abstract (if applicable), otherwise generate a summary using LLM
  - Keywords
  - Publication date
  - Publication venue (Must be one of conference, journal, news article, report, or book)
  - Document type (report, presentation, etc.)
  - DOI (if applicable)
  - URL (if applicable)
  - Project name (if applicable)
  - Task name (if applicable)
- Uses an LLM to generate the following from the document:
  - Summary
  - Key points
  - Takeaways
  - Keywords
- User an upload documents in PDF, DOC, DOCX, PPT, PPTX, or TXT format.
- Data is stored in a structured format (JSON and database).

### 3.10 Knowledge Management
- Users can upload documents (e.g., reports, presentations) related to projects.
- Documents are tagged with project and task names for easy retrieval.
- Documents are stored in a structured format (JSON and database).
- Search functionality to find documents by:
  - Project name
  - Task name
  - Milestone name (optional)
  - Keywords in the document title or content
  - Tags
  - Date uploaded
  - Uploader name
  - Document type (report, presentation, etc.)
  - Document status (draft, final, etc.)
  - Approval status (approved, pending, rejected)
- Document approval workflow:
  - User submits document for approval
  - Admin receives notification of pending document
  - Admin reviews and approves/rejects document
  - User receives notification of approval/rejection
  - If rejected, user can edit and resubmit document
  - If approved, document is marked as final and stored in the system
- Internally create a knowledge graph connecting:
  - Employees → Skills → Past Projects → Publications
  - Allow dynamic search: "Who has experience with 'reacting flow modeling' and 'OpenFOAM'?"
  - Visualize the connections between people and projects.
  - Helps in faster staffing, proposal teaming, and cross-project collaboration.
  - Graph visualization tool to show connections between employees, skills, and projects.

### 3.11 Time Sheet Management
- Users can log hours worked on tasks.
- Admins can approve or reject timesheets.
- Timesheet includes:
  - Task name
  - Hours worked
  - Date worked
  - Comments (optional)
- Users can view their own timesheets.
- Admins can view all timesheets.
- Timesheet approval workflow:
  - User submits timesheet for approval
  - Admin receives notification of pending timesheet
  - Admin reviews and approves/rejects timesheet
  - User receives notification of approval/rejection
  - If rejected, user can edit and resubmit timesheet
  - If approved, hours are added to the project budget and user profile
- Timesheet history is maintained for auditing purposes.
- Leave requests can be submitted through the timesheet interface.
- Leave requests include:
  - Type of leave (sick, vacation, etc.)
  - Start and end dates
  - Comments (optional)

### 3.12 Admin Features
- Admin dashboard for full CRUD (Create, Read, Update, Delete) on:
  - Users
  - Profiles
  - Projects
- Can review, edit, or delete uploaded data.

### 3.13 Authentication & Authorization
- Email/password login.
- Role-based access control:
  - Admin, Project Manager, and User roles

---

## 4. Non-Functional Requirements

| Category           | Requirement |
|--------------------|-------------|
| **Performance**    | Match queries complete in < 1 second for < 100 profiles |
| **Scalability**    | Support 1000 users and 500 projects |
| **Security**       | HTTPS encryption, role-based access, no public access |
| **Maintainability**| Modular code with clear documentation |
| **Portability**    | Dockerized for local or cloud deployment |
| **Availability**   | 99% uptime during working hours (MVP goal) |

---

## 5. Tech Stack (Phase 1)

| Component      | Technology            |
|----------------|------------------------|
| Backend        | Python + Django (or Flask) |
| Frontend       | Django Templates + HTMX |
| NLP            | spaCy + pdfminer.six   |
| Database       | PostgreSQL             |
| Deployment     | Docker + Railway/Heroku/Render |

---

## 6. Deliverables

- ✅ Resume upload interface
- ✅ Resume parsing and structured profile generation
- ✅ Project creation form
- ✅ Rule-based matching engine
- ✅ Match results interface
- ✅ Admin dashboard with data management
- ✅ Role-based login system
- ✅ Dockerized deployment for cloud or on-prem use

---

## 7. Future Enhancements (Planned for Phase 2+)

- GitHub and ORCID integration
- Semantic skill extraction using NLP embeddings
- ML-based matching and scoring
- Project forecasting: cost, timeline, risk
- Team planning simulations with what-if analysis

---
