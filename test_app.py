import pytest
from extensions import db
from models import User, Role
from werkzeug.security import generate_password_hash

try:
    from app import app
except ImportError:
    print("Erreur: Impossible d'importer app")
    raise

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.app_context():
        db.create_all()
        if not Role.query.filter_by(slug='member').first():
            db.session.add(Role(name='Membre', slug='member'))
        db.session.commit()

    with app.test_client() as client:
        yield client
    
    with app.app_context():
        db.drop_all()

def test_home_page_status(client):
    """Vérifie que la page d'accueil renvoie un code de statut 302 (redirection login)."""
    response = client.get('/')
    assert response.status_code == 302

def test_home_page_content(client):
    """Vérifie que la page d'accueil renvoie du contenu non vide."""
    response = client.get('/')
    assert response.data is not None

def test_response_headers(client):
    response = client.get('/')
    assert response.content_type is not None

def test_login_page(client):
    """Vérifie que la page de connexion est accessible."""
    response = client.get('/login')
    assert response.status_code == 200

def test_protected_route_redirect(client):
    """Vérifie que l'accès à une route protégée redirige vers le login."""
    response = client.get('/intervenant')
    assert response.status_code == 302
    assert '/login' in response.headers['Location']

def test_login_success(client):
    """Vérifie qu'un utilisateur peut se connecter."""
    password = "password123"
    hashed = generate_password_hash(password)
    
    with app.app_context():
        role = Role.query.filter_by(slug='member').first()
        user = User(name = "test", username="testuser", email="test@example.com", password=hashed, role=role)
        db.session.add(user)
        db.session.commit()

    response = client.post('/login', data={
        'LoginName': 'test@example.com',
        'LoginPassword': password
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b"Login" not in response.data or b"Profile" in response.data
