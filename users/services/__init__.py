from django.contrib.auth import get_user_model
from django.conf import settings
from celery import shared_task
import jwt
from datetime import datetime, timedelta

User = get_user_model()

class AuthService:
    @staticmethod
    def create_user(email, password, first_name, last_name):
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        return user
    
    @staticmethod
    def generate_user_tokens(user):
        access_token = jwt.encode(
            {'user_id': user.id, 'exp': datetime.utcnow() + timedelta(hours=1)},
            settings.SECRET_KEY,
            algorithm='HS256'
        )
        refresh_token = jwt.encode(
            {'user_id': user.id, 'exp': datetime.utcnow() + timedelta(days=7)},
            settings.SECRET_KEY,
            algorithm='HS256'
        )
        return {'access': access_token, 'refresh': refresh_token}

class NotificationService:
    @staticmethod
    @shared_task
    def send_welcome_email(user_id):
        # Implement email sending
        pass
    
    @staticmethod
    def emit_profile_updated(user_id, updated_fields):
        # Implement real-time notification
        pass