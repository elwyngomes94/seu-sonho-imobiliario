from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.utils import timezone

from apps.core.forms import BootstrapFormMixin, HoneypotMixin, consent_field
from apps.core.validators import validate_phone

from .models import DataDeletionRequest, User


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    username = forms.EmailField(label="E-mail", widget=forms.EmailInput(attrs={"autofocus": True,
                                                                             "autocomplete": "email"}))
    error_messages = {
        "invalid_login": "E-mail ou senha incorretos.",
        "inactive": "Esta conta está inativa.",
    }


class SignupForm(HoneypotMixin, BootstrapFormMixin, forms.ModelForm):
    password1 = forms.CharField(label="Senha", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
                                help_text=password_validation.password_validators_help_text_html())
    password2 = forms.CharField(label="Confirme a senha", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    consent = consent_field()

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone", "whatsapp", "marketing_opt_in"]
        labels = {"first_name": "Nome", "last_name": "Sobrenome"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["phone"].required = True

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta com este e-mail. Faça login ou recupere sua senha.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        validate_phone(phone)
        return phone

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "As senhas não conferem.")
        if p1:
            temp = User(email=data.get("email", ""), first_name=data.get("first_name", ""))
            try:
                password_validation.validate_password(p1, temp)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.CLIENT
        user.set_password(self.cleaned_data["password1"])
        user.privacy_accepted_at = timezone.now()
        if commit:
            user.save()
        return user


class ProfileForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone", "whatsapp", "marketing_opt_in"]
        labels = {"first_name": "Nome", "last_name": "Sobrenome"}


class StyledPasswordChangeForm(BootstrapFormMixin, PasswordChangeForm):
    pass


class StyledPasswordResetForm(BootstrapFormMixin, PasswordResetForm):
    pass


class StyledSetPasswordForm(BootstrapFormMixin, SetPasswordForm):
    pass


class PanelUserForm(BootstrapFormMixin, forms.ModelForm):
    new_password = forms.CharField(label="Nova senha", required=False, widget=forms.PasswordInput,
                                   help_text="Preencha apenas para definir/alterar a senha.")

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "phone", "whatsapp", "is_active"]
        labels = {"first_name": "Nome", "last_name": "Sobrenome", "is_active": "Ativo"}

    def clean_new_password(self):
        pwd = self.cleaned_data.get("new_password")
        if pwd:
            password_validation.validate_password(pwd, self.instance)
        elif not self.instance.pk:
            raise forms.ValidationError("Defina uma senha para o novo usuário.")
        return pwd

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = user.email.lower()
        user.is_staff = user.role == User.Role.ADMIN
        if self.cleaned_data.get("new_password"):
            user.set_password(self.cleaned_data["new_password"])
        if commit:
            user.save()
        return user


class DataDeletionRequestForm(BootstrapFormMixin, forms.ModelForm):
    confirm = forms.BooleanField(
        label="Entendo que dados necessários ao cumprimento de obrigações legais (ex.: contratos e registros "
              "fiscais) poderão ser mantidos pelo prazo legal.",
        required=True,
    )

    class Meta:
        model = DataDeletionRequest
        fields = ["name", "email", "reason"]
        widgets = {"reason": forms.Textarea(attrs={"rows": 3})}


class DeletionProcessForm(BootstrapFormMixin, forms.ModelForm):
    anonymize_now = forms.BooleanField(label="Anonimizar os dados do titular agora", required=False)

    class Meta:
        model = DataDeletionRequest
        fields = ["status", "response"]
        widgets = {"response": forms.Textarea(attrs={"rows": 4})}
