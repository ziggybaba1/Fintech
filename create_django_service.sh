#!/bin/bash

# create_django_service.sh
# Usage: ./create_django_service.sh <app_name>
# Example: ./create_django_service.sh transactions

set -e  # Exit on any error

# Check if app name is provided
if [ -z "$1" ]; then
    echo "Error: No app name specified."
    echo "Usage: ./create_django_service.sh <app_name>"
    exit 1
fi

APP_NAME="$1"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "Creating enhanced Django service: $APP_NAME"

# Check if we're in a Django project (look for manage.py)
if [ ! -f "manage.py" ]; then
    echo "Error: manage.py not found. Please run this script from your Django project root."
    exit 1
fi

# Create the basic Django app
echo "Creating basic Django app structure..."
poetry run python manage.py startapp "$APP_NAME"

# Navigate to the new app directory
cd "$APP_NAME"

echo "Enhancing with professional service structure..."

# Create advanced test structure
mkdir -p tests
touch tests/__init__.py
touch tests/test_models.py
touch tests/test_services.py
touch tests/test_views.py

# Create services.py for business logic
touch services.py

# Create API directory structure
mkdir -p api/v1/endpoints
touch api/__init__.py
touch api/v1/__init__.py
touch api/v1/routers.py
touch api/v1/endpoints/__init__.py
touch api/v1/endpoints/process_payment.py

# Create utils directory for helpers
mkdir -p utils
touch utils/__init__.py

# Remove the original tests.py (optional)
if [ -f "tests.py" ]; then
    rm tests.py
fi

# Create basic content for key files
cat > services.py << EOF
# $APP_NAME/services.py
# Core business logic for $APP_NAME service

class ${APP_NAME^}Service:
    \"\"\"Service class for ${APP_NAME} business logic\"\"\"
    
    @classmethod
    def process_data(cls, data):
        \"\"\"Main processing method\"\"\"
        # Implement your business logic here
        pass
        
    # Add other service methods below
EOF

cat > api/v1/routers.py << EOF
# $APP_NAME/api/v1/routers.py
# API routers for $APP_NAME service

from rest_framework import routers
from . import endpoints

router = routers.DefaultRouter()
# Register your API endpoints here
# router.register('endpoint', endpoints.YourViewSet)

urlpatterns = router.urls
EOF

cat > api/v1/endpoints/process_payment.py << EOF
# $APP_NAME/api/v1/endpoints/process_payment.py
# Example API endpoint for payment processing

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from ${APP_NAME}.services import ${APP_NAME^}Service

class ProcessPaymentView(APIView):
    \"\"\"API endpoint for payment processing\"\"\"
    
    def post(self, request):
        try:
            # Example service call
            result = ${APP_NAME^}Service.process_data(request.data)
            return Response({"status": "success", "data": result}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
EOF

echo "✅ Successfully created enhanced service: $APP_NAME"
echo "📁 Location: $(pwd)"
echo ""
echo "Next steps:"
echo "1. Add '$APP_NAME' to INSTALLED_APPS in config/settings.py"
echo "2. Define your models in $APP_NAME/models.py"
echo "3. Register models in $APP_NAME/admin.py"
echo "4. Add API URLs to your main urls.py"