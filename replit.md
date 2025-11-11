# Tabasamu Logistics Management System

## Overview
Tabasamu Logistics Ltd. is a Flask-based parcel and logistics management system that allows users to track and manage parcels across multiple offices. The system supports user authentication, parcel creation and tracking, delivery notes, and comprehensive reporting features.

## Project Structure
- **app.py** - Main Flask application with all routes and business logic
- **models.py** - Database models (User, Parcel, Item)
- **config.py** - Application configuration
- **templates/** - HTML templates for the web interface
- **instance/** - SQLite database storage
- **requirements.txt** - Python package dependencies

## Features
- User authentication with role-based access (admin/user)
- Parcel management (create, edit, delete, track)
- Multi-office support (Nairobi, Mombasa, Tanga, Arusha, Moshi, Dar es Salaam, Holili)
- Incoming/outgoing parcel tracking
- Status updates (In Transit, Arrived, Picked Up)
- Payment tracking (CASH, MPESA, TO PAY)
- Advanced reporting with filters
- Export functionality (PDF, Excel, Print)
- Receipt generation
- Delivery notes

## Technology Stack
- **Backend**: Flask, Flask-SQLAlchemy, Flask-Login
- **Database**: SQLite
- **Frontend**: HTML, Bootstrap (Flask-Bootstrap)
- **PDF Generation**: WeasyPrint
- **Excel Export**: Pandas, openpyxl
- **Security**: Flask-WTF CSRF protection, Werkzeug password hashing

## Default Credentials
- **Username**: admin
- **Password**: admin
- **Important**: Change the admin password immediately after first login

## Development Setup
The application runs on port 5000 and is configured for the Replit environment:
- Host: 0.0.0.0
- Port: 5000
- Debug: Enabled in development

## Database
The application uses SQLite with the database file located at `instance/tabasamu.db`. The database is automatically initialized on first run with the default admin user.

## Recent Changes (2025-11-11)
- Removed ngrok dependency (not needed in Replit)
- Configured Flask to run on 0.0.0.0:5000 for Replit compatibility
- Set up proper workflow configuration
- Added comprehensive .gitignore for Python projects
- Fixed config.py formatting issues
