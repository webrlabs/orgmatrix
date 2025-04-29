# OrgMatrix Cloud Deployment Guide

This guide provides step-by-step instructions for deploying the OrgMatrix application to various cloud platforms. The app includes user authentication and uses PostgreSQL for the database in production.

## Prerequisites

1. A GitHub account (for version control)
2. An account on your chosen cloud platform
3. Basic familiarity with command line tools
4. Required API keys for LLM providers (if using AI features)

## Preparing the Application for Deployment

Before deploying to any platform, let's make some necessary changes to the application:

### 1. Update Settings for Production

Update your `orgmatrix/settings.py` file with production-ready settings:

```python
# settings.py adjustments for production

import os
import dj_database_url
from decouple import config

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = config('SECRET_KEY', default='django-insecure-v2f%r0n2c5pinhfo%a!nrx(hu(qc-*%wny5x&sje0$tb3t7nvf')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = config('DEBUG', default=False, cast=bool)

ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='*', cast=lambda v: [s.strip() for s in v.split(',')])

# Database configuration
DATABASES = {
    'default': dj_database_url.config(
        default=config('DATABASE_URL', default='sqlite:///db.sqlite3'),
        conn_max_age=600,
        ssl_require=not DEBUG,
    )
}

# Static files serving
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Security settings
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
```

### 2. Add User Authentication URLs

Create a new file `app/auth_urls.py`:

```python
from django.urls import path
from django.contrib.auth import views as auth_views
from app.views import register

urlpatterns = [
    path('login/', auth_views.LoginView.as_view(template_name='app/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),
    path('register/', register, name='register'),
]
```

### 3. Create User Registration View and Templates

In `app/views.py`, add:

```python
from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login

def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'app/register.html', {'form': form})
```

### 4. Add Authentication Templates

Create a login template at `templates/app/login.html`:

```html
{% extends 'base.html' %}

{% block content %}
<div class="container my-5">
    <div class="row justify-content-center">
        <div class="col-md-6">
            <div class="card">
                <div class="card-header">
                    <h3 class="text-center">Login</h3>
                </div>
                <div class="card-body">
                    <form method="post">
                        {% csrf_token %}
                        <div class="mb-3">
                            <label for="id_username" class="form-label">Username</label>
                            <input type="text" name="username" class="form-control" id="id_username" required>
                        </div>
                        <div class="mb-3">
                            <label for="id_password" class="form-label">Password</label>
                            <input type="password" name="password" class="form-control" id="id_password" required>
                        </div>
                        <div class="d-grid">
                            <button type="submit" class="btn btn-primary">Login</button>
                        </div>
                    </form>
                </div>
                <div class="card-footer text-center">
                    <p>Don't have an account? <a href="{% url 'register' %}">Register</a></p>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
```

Create a registration template at `templates/app/register.html`:

```html
{% extends 'base.html' %}

{% block content %}
<div class="container my-5">
    <div class="row justify-content-center">
        <div class="col-md-6">
            <div class="card">
                <div class="card-header">
                    <h3 class="text-center">Register</h3>
                </div>
                <div class="card-body">
                    <form method="post">
                        {% csrf_token %}
                        <div class="mb-3">
                            <label for="id_username" class="form-label">Username</label>
                            <input type="text" name="username" class="form-control" id="id_username" required>
                            {% if form.username.errors %}
                            <div class="text-danger">
                                {{ form.username.errors }}
                            </div>
                            {% endif %}
                        </div>
                        <div class="mb-3">
                            <label for="id_password1" class="form-label">Password</label>
                            <input type="password" name="password1" class="form-control" id="id_password1" required>
                            {% if form.password1.errors %}
                            <div class="text-danger">
                                {{ form.password1.errors }}
                            </div>
                            {% endif %}
                        </div>
                        <div class="mb-3">
                            <label for="id_password2" class="form-label">Confirm Password</label>
                            <input type="password" name="password2" class="form-control" id="id_password2" required>
                            {% if form.password2.errors %}
                            <div class="text-danger">
                                {{ form.password2.errors }}
                            </div>
                            {% endif %}
                        </div>
                        <div class="d-grid">
                            <button type="submit" class="btn btn-primary">Register</button>
                        </div>
                    </form>
                </div>
                <div class="card-footer text-center">
                    <p>Already have an account? <a href="{% url 'login' %}">Login</a></p>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
```

### 5. Update Main URLs 

Update `orgmatrix/urls.py` to include authentication URLs:

```python
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('auth/', include('app.auth_urls')),  # Add auth URLs
    path('', include('app.urls')),
]

# Add media url patterns in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

### 6. Update Requirements

Add the following to `requirements.txt`:

```
dj-database-url==2.1.0
```

### 7. Update Procfile for Heroku/Render Deployment

Create a `Procfile` in the project root directory:

```
release: python manage.py migrate
web: gunicorn orgmatrix.wsgi --log-file -
```

## Deployment Options

### Option 1: Heroku Deployment

1. **Install the Heroku CLI**:
   Download and install from: https://devcenter.heroku.com/articles/heroku-cli

2. **Login to Heroku**:
   ```
   heroku login
   ```

3. **Create a new Heroku app**:
   ```
   heroku create orgmatrix-app
   ```

4. **Add a PostgreSQL database**:
   ```
   heroku addons:create heroku-postgresql:mini
   ```

5. **Configure environment variables**:
   ```
   heroku config:set SECRET_KEY=your_secret_key
   heroku config:set DEBUG=False
   heroku config:set ALLOWED_HOSTS=orgmatrix-app.herokuapp.com
   heroku config:set OPENAI_API_KEY=your_openai_key
   heroku config:set DEFAULT_LLM_PROVIDER=openai
   heroku config:set DEFAULT_MODEL_NAME=gpt-4o
   ```

6. **Deploy the application**:
   ```
   git add .
   git commit -m "Prepare for Heroku deployment"
   git push heroku main
   ```

7. **Create a superuser**:
   ```
   heroku run python manage.py createsuperuser
   ```

8. **Open the application**:
   ```
   heroku open
   ```

### Option 2: Render Deployment

1. **Sign up for a Render account**: https://render.com

2. **Connect your GitHub repository**:
   - Go to your Render dashboard
   - Click "New" and select "Web Service"
   - Connect your GitHub account and select your repository

3. **Configure the web service**:
   - Name: `orgmatrix`
   - Environment: `Python`
   - Build Command: `pip install -r requirements.txt && python manage.py collectstatic --noinput`
   - Start Command: `gunicorn orgmatrix.wsgi:application`

4. **Add environment variables**:
   - `DATABASE_URL`: (Render will provide this automatically if you add a PostgreSQL database)
   - `SECRET_KEY`: your_secret_key
   - `DEBUG`: False
   - `ALLOWED_HOSTS`: your-app.onrender.com
   - `OPENAI_API_KEY`: your_openai_key
   - `DEFAULT_LLM_PROVIDER`: openai
   - `DEFAULT_MODEL_NAME`: gpt-4o

5. **Add a PostgreSQL database**:
   - Go to the "New" button in your dashboard
   - Select "PostgreSQL"
   - Choose a plan that fits your needs
   - Connect it to your web service

6. **Deploy the application**:
   - Click "Create Web Service"
   - Render will automatically deploy your application

7. **Create a superuser**:
   - Go to your web service dashboard
   - Click "Shell"
   - Run: `python manage.py createsuperuser`

### Option 3: Railway Deployment

1. **Sign up for a Railway account**: https://railway.app

2. **Create a new project from GitHub**:
   - Click "New Project"
   - Select "Deploy from GitHub repo"
   - Connect your GitHub account and select your repository

3. **Add a PostgreSQL database**:
   - Click "New" and select "PostgreSQL"
   - Railway will automatically add the database to your project

4. **Configure environment variables**:
   - Go to your web service's "Variables" tab
   - Add the following variables:
     - `SECRET_KEY`: your_secret_key
     - `DEBUG`: False
     - `ALLOWED_HOSTS`: your-railway-domain.up.railway.app
     - `OPENAI_API_KEY`: your_openai_key
     - `DEFAULT_LLM_PROVIDER`: openai
     - `DEFAULT_MODEL_NAME`: gpt-4o

5. **Deploy the application**:
   - Railway will automatically deploy your application
   - You can trigger manual deployments from the "Deployments" tab

6. **Create a superuser**:
   - Go to your service's "Settings" tab
   - Open the "Shell" and run: `python manage.py createsuperuser`

### Option 4: Docker Deployment (Google Cloud Run)

1. **Install Google Cloud SDK**:
   - Follow instructions at: https://cloud.google.com/sdk/docs/install

2. **Initialize gcloud**:
   ```
   gcloud init
   ```

3. **Create a project (if needed)**:
   ```
   gcloud projects create orgmatrix-app
   gcloud config set project orgmatrix-app
   ```

4. **Enable required services**:
   ```
   gcloud services enable cloudbuild.googleapis.com run.googleapis.com artifactregistry.googleapis.com
   ```

5. **Create a database instance**:
   ```
   gcloud sql instances create orgmatrix-db --database-version=POSTGRES_13 \
     --tier=db-f1-micro --region=us-central1
   ```

6. **Create a database and user**:
   ```
   gcloud sql databases create orgmatrix --instance=orgmatrix-db
   gcloud sql users create orgmatrix-user --instance=orgmatrix-db \
     --password=your-secure-password
   ```

7. **Build the Docker image**:
   ```
   gcloud builds submit --tag gcr.io/orgmatrix-app/orgmatrix
   ```

8. **Deploy to Cloud Run**:
   ```
   gcloud run deploy orgmatrix --image gcr.io/orgmatrix-app/orgmatrix \
     --platform managed --region us-central1 --allow-unauthenticated \
     --set-env-vars="DEBUG=False,SECRET_KEY=your-secret-key,ALLOWED_HOSTS=*.run.app,DATABASE_URL=postgres://..."
   ```

## Security Considerations

1. **Set Up HTTPS**: Most platforms handle this automatically, but verify that your site is served over HTTPS.

2. **Secure Environment Variables**: Never commit sensitive information like API keys to your repository.

3. **Regular Backups**: Set up automated backups for your database.

4. **User Permissions**: Configure proper permissions for admin users and regular users.

5. **Update Dependencies**: Regularly update your dependencies to patch security vulnerabilities.

## Ongoing Maintenance

1. **Monitoring**: Set up monitoring for your application to track errors and performance.

2. **Logging**: Configure proper logging to help debug issues.

3. **Updates**: Keep your application and dependencies updated.

4. **Scaling**: Monitor your application's resource usage and scale as needed.

## Conclusion

Your OrgMatrix application is now deployed to the cloud with user authentication! Users can register, log in, and securely use all features of the application.

For additional help or troubleshooting, refer to the documentation of your chosen cloud platform.
