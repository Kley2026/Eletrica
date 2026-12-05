from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

# Extensões inicializadas dentro de create_app().
db = SQLAlchemy()
csrf = CSRFProtect()
