from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class LoginUserForm(AuthenticationForm):
    username = forms.CharField(
        label="", widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "Логин"})
    )
    password = forms.CharField(
        label="", widget=forms.PasswordInput(attrs={"class": "form-input", "placeholder": "Пароль"})
    )

    class Meta:
        model = get_user_model()
        fields = ["username", "password"]


class RegisterUserForm(UserCreationForm):

    password1 = forms.CharField(
        label="",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-input",
                "placeholder": "Пароль",
                "autocomplete": "new-password",
            }
        ),
    )
    password2 = forms.CharField(
        label="",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-input",
                "placeholder": "Повторите пароль",
                "autocomplete": "new-password",
            }
        ),
    )
    first_name = None
    last_name = None
    username = forms.CharField(
        label="",
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "Логин"}),
    )

    class Meta:
        model = get_user_model()
        fields = [
            "Name_User",
            "Number_of_group",
            "VK_id",
            "email",
            "username",
            "password1",
            "password2",
        ]
        labels = {
            "Name_User": "",
            "Number_of_group": "",
            "email": "",
            "VK_id": "",
            "username": "",
            "password1": "",
            "password2": "",
        }
        widgets = {
            "Name_User": forms.TextInput(
                attrs={
                    "class": "form-input",
                    "placeholder": "ФИО",
                    "autofocus": "autofocus",
                }
            ),
            "email": forms.TextInput(attrs={"class": "form-input", "placeholder": "E-mail"}),
            "Number_of_group": forms.TextInput(
                attrs={"class": "form-input", "placeholder": "Номер группы"}
            ),
            "VK_id": forms.TextInput(attrs={"class": "form-input", "placeholder": "ВК ID"}),
        }

    def clean_email(self):
        email = self.cleaned_data["email"]
        if get_user_model().objects.filter(email=email).exists():
            raise forms.ValidationError("Такой E-mail уже существует!")
        return email


class UserSettingsForm(forms.ModelForm):
    Name_User = forms.CharField(max_length=30, label="ФИО")
    VK_id = forms.CharField(max_length=30, label="ВК ID")
    Number_of_group = forms.CharField(max_length=30, label="Номер группы")
    email = forms.EmailField(label="Email")
    Avatar = forms.ImageField(required=False, label="Аватарка")

    class Meta:
        model = User
        fields = ["Name_User", "VK_id", "Number_of_group", "email", "Avatar"]
