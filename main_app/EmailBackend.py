from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailBackend(ModelBackend):
    def authenticate(self, request, email=None, password=None, username=None, **kw):
        User = get_user_model()
        email = email or username  # django-admin login passes `username`
        try:
            user = User.objects.get(email__iexact=email)
        except (User.DoesNotExist, User.MultipleObjectsReturned):
            return None
        return user if user.check_password(password) and self.user_can_authenticate(user) else None
