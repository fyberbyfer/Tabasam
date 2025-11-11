The `command` attribute specifies the command that Firebase Studio will run to start your application's web server. The `manager = "web";` line indicates that this is a web preview.
import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SESSION_SECRET') or 'dev-secret-key-change-in-production'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///tabasamu.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)
    
    OFFICES = [
        "Nairobi",
        "Mombasa",
        "Tanga",
        "Arusha",
        "Moshi",
        "Dar es Salaam",
        "Holili"
    ]
    
    ROLES = ["user", "admin"]
    PAYMENT_METHODS = ["CASH", "MPESA", "TO PAY"]
