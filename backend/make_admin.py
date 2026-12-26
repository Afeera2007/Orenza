"""Give or remove administrator access for an existing account. Run it on the server:

    .runtime\\python\\python.exe backend\\make_admin.py student@example.com
    .runtime\\python\\python.exe backend\\make_admin.py student@example.com --remove

The account must already exist (sign up on the website first). There is deliberately no way to do this from the browser.
"""
from pathlib import Path
import sys

# The bundled .runtime Python does not add the script's folder to the import path, so add it here.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import create_app  # noqa: E402
from admin_api import access, set_access  # noqa: E402


def main(arguments):
    flags = [item for item in arguments if item.startswith('--')]
    emails = [item for item in arguments if not item.startswith('--')]
    if len(emails) != 1 or set(flags) - {'--remove'}:
        print(__doc__)
        return 2
    email, grant = emails[0].strip().lower(), '--remove' not in flags
    app = create_app()
    app.check_database()
    with app.app_context():
        user = app.query(f'SELECT {app.user_key} AS id FROM users WHERE email=?', (email,), one=True)
        if not user:
            print(f'No account uses {email}. Sign up on the website first.')
            return 1
        set_access(app.query, user['id'], is_admin=grant, **({'blocked': False} if grant else {}))
        app.connection().commit()
        state = access(app.query, user['id'])
    print(f'{email} is {"now an administrator" if state["admin"] else "no longer an administrator"}. '
          'Reload the website to see the change.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
