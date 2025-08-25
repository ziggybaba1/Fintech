from math import e
from ninja import Router
from .endpoints import auth, profile

router = Router()
router.add_router('/auth', auth.router)
router.add_router('/profile', profile.router)
