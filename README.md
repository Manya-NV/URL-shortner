# URL Shortener

A web-based URL Shortener built using Python and FastAPI. The application allows registered users to create short URLs, manage their URL history, track clicks, and control link expiration.

## Features

- User registration and login
- Password hashing for secure credential storage
- JWT-based authentication
- Forgot Password with time-limited reset tokens
- Generate random short URLs
- Create custom short URLs
- Set URL expiration (1, 7, or 30 days)
- Track URL clicks
- View user-specific URL history
- Delete URLs with ownership validation
- Redirect short URLs to original destinations

## Technology Stack

- **Backend:** Python, FastAPI
- **Database:** SQLite
- **ORM:** SQLAlchemy
- **Authentication:** JWT
- **Password Security:** Argon2 password hashing
- **Frontend:** HTML, CSS, JavaScript
- **Templating:** Jinja2

## Project Structure

```text
URL-shortener/
│
├── main.py
├── auth.py
├── security.py
├── database.py
├── models.py
├── schemas.py
├── urls.db
│
├── templates/
│   ├── index.html
│   └── reset_password.html
│
├── .env
├── .gitignore
└── requirements.txt
```

## Installation and Setup

1. Clone the repository:

```bash
git clone https://github.com/Manya-NV/URL-shortner.git
```

2. Navigate to the project directory:

```bash
cd URL-shortner
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Create a `.env` file in the project root:

```env
PASSWORD_RESET_SECRET=your_secure_random_secret
```

5. Start the application:

```bash
uvicorn main:app --reload
```

6. Open the application:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/register` | Register a user |
| POST | `/login` | Authenticate a user |
| GET | `/me` | Get logged-in user details |
| POST | `/forgot-password` | Generate password reset link |
| GET | `/reset-password` | Display password reset page |
| POST | `/reset-password` | Update password |
| POST | `/shorten` | Create a short URL |
| GET | `/api/history` | Retrieve user's URL history |
| DELETE | `/api/urls/{url_id}` | Delete an owned URL |
| GET | `/{short_code}` | Redirect to original URL |

## Authentication and Security

- Passwords are stored as hashes rather than plain text.
- JWT tokens are used to authenticate protected API requests.
- Users can access and delete only their own URLs.
- Password reset tokens expire after 30 minutes.
- Previously used password reset tokens become invalid after a successful password change.

## Database

SQLite is used to store user accounts and shortened URL records. SQLAlchemy handles database operations and relationships.

## Future Improvements

- Email-based password recovery
- Deployment to a cloud hosting platform
- Additional URL analytics

## Author

**Manya N V**

GitHub: https://github.com/Manya-NV
