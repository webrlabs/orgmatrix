# OrgMatrix

OrgMatrix is a Django-based project and personnel management system with AI features for enhanced interaction.

## New AI Features

### PydanticAI Integration

We've added AI agent capabilities to OrgMatrix using PydanticAI:

- **AI Chat Interface**: Communicate with the system using natural language
- **Structured Data Operations**: The agent can interact with projects, tasks, and personnel data
- **Type Safety**: Using Pydantic models for reliable agent outputs and communication

### Key Components

1. **AI Interface** (`app/ai_interface.py`):
   - Defines the agent using PydanticAI
   - Creates structured models for projects, tasks, people, etc.
   - Implements tools for project and task management operations
   
2. **Chat Views** (`app/chat_views.py`):
   - Contains Django views for the chat interface
   - Handles async processing of chat messages
   - Communicates with the AI agent

3. **Chat Interface** (`templates/app/chat_interface.html`):
   - Web interface for interacting with the AI
   - Responsive chat UI with real-time feedback
   - Examples of supported operations

### Usage

The AI agent supports operations like:

- Getting information about projects and team members
- Adding tasks to projects
- Updating task status
- Assigning people to tasks
- Searching for projects or people based on skills

## Setup

1. Install required dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Run database migrations:
   ```
   python manage.py migrate
   ```

3. Start the development server:
   ```
   python manage.py runserver
   ```

4. Visit `http://localhost:8000/` to use the application
   - The homepage provides access to the AI chat interface
   - Navigate to `/chat/` for direct access to the chat interface

## Deployment

OrgMatrix can be easily deployed to various cloud platforms. We've included configuration files for several popular hosting services:

- **Heroku**: Use the included `Procfile` and set appropriate environment variables
- **Railway**: Use the included `railway.json` for one-click deployment
- **Render**: Use the included `render.yaml` for automatic setup of web service and database
- **Docker**: Use the included `Dockerfile` for containerized deployment

For detailed deployment instructions, see the [Deployment Guide](deployment_guide.md) which covers:

- Setting up user authentication
- Configuring production settings
- Database migration in production
- Environment variable configuration
- Security best practices

The application is configured to use Django's built-in authentication system with custom login and registration templates.

## Development

To extend the AI capabilities:

1. Add new models to `app/ai_interface.py` for structured data
2. Create additional agent tools with `@org_matrix_agent.tool` decorator
3. Update the agent's system prompt to describe new capabilities

## Dependencies

- Django
- PydanticAI
- Whitenoise (for static file serving)
