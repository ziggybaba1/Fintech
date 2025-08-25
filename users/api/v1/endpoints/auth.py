from ninja import Router
from django.contrib.auth import authenticate
from django.conf import settings
from ....schemas import AuthResponse, LoginSchema, RegisterSchema
from ....services import AuthService, NotificationService

router = Router(tags=['Authentication'])

@router.post('/register', response=AuthResponse, auth=None)
def register(request, payload: RegisterSchema):
    """Register a new user with email verification"""
    user = AuthService.create_user(
        email=payload.email,
        password=payload.password,
        first_name=payload.first_name,
        last_name=payload.last_name
    )
    
    tokens = AuthService.generate_user_tokens(user)
    NotificationService.send_welcome_email.delay(user.id)
    
    return {
        'user': user,
        'tokens': tokens,
        'message': 'Registration successful'
    }

@router.post('/login', response=AuthResponse, auth=None)
def login(request, payload: LoginSchema):
    """Authenticate user and return JWT tokens"""
    user = authenticate(request, email=payload.email, password=payload.password)
    
    if not user or not user.is_active:
        return {'error': 'Invalid credentials'}, 401
    
    tokens = AuthService.generate_user_tokens(user)
    return {'user': user, 'tokens': tokens}