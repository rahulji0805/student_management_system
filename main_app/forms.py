from django import forms
from django.contrib.auth.password_validation import validate_password
from .models import Course, Session, Subject, CustomUser, FeedbackStudent

GENDERS = [('M', 'Male'), ('F', 'Female'), ('O', 'Other')]
MAX_AVATAR = 2 * 1024 * 1024


def _check_avatar(f):
    if f and f.size > MAX_AVATAR:
        raise forms.ValidationError('Image must be under 2 MB')
    return f


class StyledMixin:
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in self.fields.values():
            f.widget.attrs.setdefault('class', 'form-control')


class CourseForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ['name']


class SessionForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Session
        fields = ['start_year', 'end_year']
        widgets = {'start_year': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
                   'end_year': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')}


class SubjectForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Subject
        fields = ['name', 'course', 'staff']


class FeedbackForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = FeedbackStudent
        fields = ['feedback']
        widgets = {'feedback': forms.Textarea(attrs={'rows': 4})}


class UserBaseForm(StyledMixin, forms.Form):
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput, required=False)
    gender = forms.ChoiceField(choices=GENDERS)
    address = forms.CharField(widget=forms.Textarea(attrs={'rows': 2}), required=False)
    profile_pic = forms.ImageField(required=False)
    course = forms.ModelChoiceField(Course.objects.all())

    def __init__(self, *a, instance=None, **kw):
        self.instance = instance  # profile object (Staff/Student) when editing
        super().__init__(*a, **kw)
        self.fields['profile_pic'].widget.attrs['class'] = 'form-control-file'
        if instance:
            self.fields['password'].help_text = 'Leave blank to keep current password'

    def clean_profile_pic(self):
        return _check_avatar(self.cleaned_data.get('profile_pic'))

    def clean_password(self):
        p = self.cleaned_data.get('password')
        if p:
            validate_password(p)
        return p

    def clean_email(self):
        e = self.cleaned_data['email']
        qs = CustomUser.objects.filter(email__iexact=e)
        if self.instance:
            qs = qs.exclude(pk=self.instance.admin_id)
        if qs.exists():
            raise forms.ValidationError('Email already registered')
        return e

    def clean(self):
        d = super().clean()
        if not self.instance and not d.get('password'):
            self.add_error('password', 'Password required')
        return d


class StaffForm(UserBaseForm):
    pass


class StudentForm(UserBaseForm):
    session = forms.ModelChoiceField(Session.objects.all(), widget=forms.Select(attrs={'class': 'form-control'}))


class ProfileForm(StyledMixin, forms.Form):
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60, required=False)
    gender = forms.ChoiceField(choices=GENDERS)
    address = forms.CharField(widget=forms.Textarea(attrs={'rows': 2}), required=False)
    profile_pic = forms.ImageField(required=False)
    current_password = forms.CharField(widget=forms.PasswordInput, required=False)
    new_password = forms.CharField(widget=forms.PasswordInput, required=False, help_text='Leave blank to keep your password')

    def __init__(self, *a, user, **kw):
        self.user = user
        super().__init__(*a, **kw)
        self.fields['profile_pic'].widget.attrs['class'] = 'form-control-file'

    def clean_profile_pic(self):
        return _check_avatar(self.cleaned_data.get('profile_pic'))

    def clean(self):
        d = super().clean()
        if d.get('new_password'):
            if not self.user.check_password(d.get('current_password') or ''):
                self.add_error('current_password', 'Current password is incorrect')
            else:
                try:
                    validate_password(d['new_password'], self.user)
                except forms.ValidationError as e:
                    self.add_error('new_password', e)
        return d
