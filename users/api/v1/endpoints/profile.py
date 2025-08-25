from ninja import Router
from ....schemas import ProfileResponse, ProfileUpdateSchema
from ....services import NotificationService

router = Router(tags=['Profile'])

@router.get('/me', response=ProfileResponse)
def get_profile(request):
    """Get current user profile"""
    return request.auth

@router.put('/me', response=ProfileResponse)
def update_profile(request, payload: ProfileUpdateSchema):
    """Update user profile information"""
    user = request.auth
    for field, value in payload.dict(exclude_unset=True).items():
        setattr(user, field, value)
    user.save()
    
    NotificationService.emit_profile_updated(user.id, list(payload.dict().keys()))
    return user