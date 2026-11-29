import os
from flask_sqlalchemy import SQLAlchemy 
from flask_admin import Admin 
from flask_dance.contrib.google import make_google_blueprint

db = SQLAlchemy()
admin = Admin()
google_blueprint = make_google_blueprint(
    client_id=os.environ.get("GOOGLE_OAUTH_CLIENT_ID"),
    client_secret=os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET"),
    scope=[
        "https://www.googleapis.com/auth/userinfo.email",
        "https://www.googleapis.com/auth/userinfo.profile",
        "openid"
    ],
    redirect_to="auth.login"
)
