# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions, generics
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken
from .serializers import RegisterSerializer, UserSerializer
from django.contrib.auth import get_user_model






class LoginView(TokenObtainPairView):
    """
    Accepts either {username, password} or {email, password}.
    Returns: {"access": "..."} and sets refresh cookie (HttpOnly).
    """
    def post(self, request, *args, **kwargs):
        data = request.data.copy()
        if "email" in data and "username" not in data:
            data["username"] = data["email"]
        request._full_data = data  # pass to SimpleJWT serializer

        response = super().post(request, *args, **kwargs)
        if response.status_code == 200 and "refresh" in response.data:
            refresh = response.data.pop("refresh")
            response.set_cookie(
                key="refresh_token",
                value=refresh,
                httponly=True,
                secure=False,        # True in production (HTTPS)
                samesite="Lax",      # "None" + HTTPS if cross-site
                path="/api/auth/",
                max_age=60*60*24*7,
            )
        return response

class CookieRefreshView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        token = request.COOKIES.get("refresh_token")
        if not token:
            return Response({"detail": "No refresh token"}, status=401)
        try:
            rt = RefreshToken(token)
            return Response({"access": str(rt.access_token)})
        except Exception:
            return Response({"detail": "Invalid refresh token"}, status=401)

class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        token = request.COOKIES.get("refresh_token")
        if token:
            try: RefreshToken(token).blacklist()
            except Exception: pass
        resp = Response({"ok": True})
        resp.delete_cookie("refresh_token", path="/api/auth/")
        return resp

class MeView(generics.RetrieveAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_object(self):
        return self.request.user





User = get_user_model()

class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        # Run default create()
        response = super().create(request, *args, **kwargs)
        # Auto‑login: mint tokens for the new user
        user = User.objects.get(email=request.data.get("email"))
        refresh = RefreshToken.for_user(user)
        access = str(refresh.access_token)

        # Set refresh cookie like /login
        response.set_cookie(
            key="refresh_token",
            value=str(refresh),
            httponly=True,
            secure=False,       # set True in production (HTTPS)
            samesite="Lax",     # use "None" + HTTPS if cross-site
            path="/api/auth/",
            max_age=60*60*24*7,
        )
        # Replace body with access + basic profile
        response.data = {
            "access": access,
            "user": UserSerializer(user).data
        }
        return response
