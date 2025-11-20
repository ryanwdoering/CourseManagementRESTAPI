# Course Management REST API

A fully authenticated, cloud-hosted REST API used to manage a simple course management system for instructors and students. This project implements **11 REST endpoints**, supports entity relationships, enforces authenticated access through **Auth0 JWTs**, and is deployed on **Google App Engine** with **Google Cloud Datastore** for scalable persistence. (No longer Deployed due to budgetary constraints)


---

## 🚀 Features

### ✔ 11 RESTful Endpoints
- CRUD operations for core resources (e.g., courses, users, enrollments)
- Pagination for list endpoints
- Relationship-aware logic (instructors ↔ courses, students ↔ enrollments)

### ✔ Full Authentication & Authorization
- JWT-based authentication using Auth0
- Token verification: signature, expiration, audience, issuer
- Role-aware endpoint behavior (instructors vs. students)

### ✔ Cloud-Native Persistence
- Google Cloud Datastore for scalable NoSQL storage
- Clean separation between routing, business logic, and data access

### ✔ Robust Error Handling
- Uniform JSON error responses
- Defensive request validation
- Clear 400/401/403/404 messaging

### ✔ Production Deployment
- Google App Engine Standard Environment
- Gunicorn WSGI server
- Dependency pinning with requirements.txt

### ✔ Automated Testing
- Postman collection verifying:
  - Endpoint correctness
  - Pagination
  - Authentication behavior
  - Relationship constraints
  - Error and edge cases

---

## 🧱 Tech Stack

**Backend**
- Python 3
- Flask
- Gunicorn
- Google Cloud Datastore
- Google App Engine

**Authentication**
- Auth0
- JWT Access Tokens (Python-JOSE / Authlib)

---

## 📁 Project Structure

```
project/
├── main.py
├── requirements.txt
├── app.yaml
└── (additional modules and helpers)
```

---

## 🔐 Authentication

All protected endpoints require:

```
Authorization: Bearer <JWT_ACCESS_TOKEN>
```

Tokens are validated for:
- Issuer (Auth0)
- Audience
- Valid signature
- Expiration
- Optional permissions/scopes

---

## 📚 Endpoints Overview

### Courses
- POST /courses
- GET /courses
- GET /courses/<id>
- PATCH /courses/<id>
- DELETE /courses/<id>

### Enrollments / Students
- GET /courses/<course_id>/students
- POST /courses/<course_id>/students/<student_id>
- DELETE /courses/<course_id>/students/<student_id>

### User Views
- GET /instructors/<id>/courses
- GET /students/<id>/courses

---

## 🛠 Local Development

### 1. Install Dependencies
```
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Create a .env or export:
- AUTH0_DOMAIN
- AUTH0_AUDIENCE
- AUTH0_CLIENT_ID
- GOOGLE_CLOUD_PROJECT

### 3. Run the App
```
export FLASK_APP=main.py
flask run
```

or

```
gunicorn -b :8080 main:app
```

---

## ☁️ Deployment (Google App Engine)

```
gcloud auth login
gcloud config set project <project-id>
gcloud app deploy
```

Access at:
```
https://<project-id>.appspot.com
```

---

## 🧪 Testing

A full Postman test suite validates:
- Authentication flows  
- CRUD operations  
- Pagination  
- Error responses  
- Relationship consistency  

---

## 📌 What This Project Demonstrates

- Cloud-ready REST API design  
- Secure Auth0 JWT integration  
- Entity modeling with relationships  
- Scalable Datastore persistence  
- Strong error-handling patterns  
- Automated Postman-based verification  

---

## 📈 Future Improvements
- OpenAPI/Swagger documentation  
- Enhanced instructor/student permissions  
- Cloud Logging integration  
- Optional frontend client  

---

## 📄 License

This project is for educational and portfolio use only.
