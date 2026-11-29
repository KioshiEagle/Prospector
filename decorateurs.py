from functools import wraps
from flask import abort, redirect, url_for
from flask_login import current_user


def auth_role(role_slug):
    def decorateur(f):
        @wraps(f)
        def decorateur_function(*args, **kwargs):
            USER_ROLES = {"admin": 2, "member" : 1}
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login"))
            user_level = USER_ROLES[current_user.get_role()]
            print(user_level)
            level_needed = USER_ROLES[role_slug]
            if not user_level >= level_needed:
                abort(403)

            return f(*args, **kwargs)
        return decorateur_function
    return decorateur