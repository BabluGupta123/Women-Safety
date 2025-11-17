
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.contrib.auth.models import User, auth
from django.core.mail import EmailMessage
from django.views import View
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.contrib.sites.shortcuts import get_current_site
from django.urls import reverse
from django.http import JsonResponse
import json
import urllib

from .forms import ContactForm, UserCreateForm, LoginForm
from .models import contact
from .mail import send_email
from .whatsapp import send_whatsapp
from .location import lat, log
from .utils import account_activation_token


# ----------------------- Home Page -----------------------
def home(request):
    return render(request, "main_app/home.html")


# ----------------------- Registration -----------------------
def register(request):
    if request.method == "POST":
        form = UserCreateForm(request.POST)
        username = request.POST.get("username")
        email = request.POST.get("email")

        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False
            user.save()

            uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
            domain = get_current_site(request).domain
            link = reverse(
                "main_app:activate",
                kwargs={
                    "uidb64": uidb64,
                    "token": account_activation_token.make_token(user),
                },
            )
            activate_url = f"http://{domain}{link}"

            email_subject = "Rescue - Activate your Account!"
            email_body = (
                f"Hi {user.username},\n\n"
                f"Please click the link below to verify your account:\n{activate_url}"
            )

            email_message = EmailMessage(
                email_subject,
                email_body,
                "noreply@gmail.com",
                [email],
            )
            email_message.send(fail_silently=False)

            messages.success(request, f"Account created for {username}.")
            messages.info(request, "Check your email to activate your account.")
            return redirect("main_app:email_sent")

        elif User.objects.filter(username=username).exists():
            messages.warning(request, "Username already taken. Please choose another.")
        elif User.objects.filter(email=email).exists():
            messages.warning(request, "Email already registered.")
        else:
            for msg in form.error_messages:
                messages.warning(request, f"{form.error_messages[msg]}")
    else:
        form = UserCreateForm()

    return render(request, "main_app/register.html", {"form": form})


# ----------------------- Account Verification -----------------------
class VerificationView(View):
    def get(self, request, uidb64, token):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)

            if user.is_active:
                messages.info(request, "User already activated.")
                return redirect("main_app:login")

            if account_activation_token.check_token(user, token):
                user.is_active = True
                user.save()
                messages.success(request, "Account activated successfully!")
                return redirect("main_app:login")

        except Exception:
            messages.error(request, "Activation link is invalid or expired.")

        return redirect("main_app:login")


# ----------------------- Logout -----------------------
def logout_request(request):
    logout(request)
    messages.info(request, "Logged out successfully.")
    return redirect("main_app:home")


# ----------------------- Delete Account -----------------------
@login_required(login_url='/login/')
def delete_account(request, username):
    try:
        user = User.objects.get(username=username)
        user.delete()
        messages.success(request, f"{username}, your account has been deleted.")
    except User.DoesNotExist:
        messages.error(request, "User does not exist.")
    return redirect("main_app:home")


# ----------------------- Login -----------------------
def login_request(request):
    if request.method == "POST":
        form = LoginForm(request.POST)
        username = request.POST.get("Username_or_Email")
        password = request.POST.get("password")

        recaptcha_response = request.POST.get("g-recaptcha-response", "")
        verified = False

        if recaptcha_response:
            try:
                url = "https://www.google.com/recaptcha/api/siteverify"
                values = {
                    "secret": settings.GOOGLE_RECAPTCHA_SECRET_KEY,
                    "response": recaptcha_response,
                }
                data = urllib.parse.urlencode(values).encode()
                req = urllib.request.Request(url, data=data)
                response = urllib.request.urlopen(req, timeout=5)
                result = json.loads(response.read().decode())
                verified = result.get("success", False)
            except Exception:
                verified = False

        # Allow login if DEBUG=True (local)
        if verified or settings.DEBUG:
            user = None
            if User.objects.filter(username=username).exists():
                user = auth.authenticate(username=username, password=password)
            elif User.objects.filter(email=username).exists():
                u = User.objects.get(email=username)
                user = auth.authenticate(username=u.username, password=password)

            if user:
                if user.is_active:
                    login(request, user)
                    messages.success(request, f"Welcome, {user.username}!")
                    return redirect("main_app:home")
                messages.error(request, "Account not activated. Check your email.")
            else:
                messages.error(request, "Invalid username or password.")
        else:
            messages.error(request, "Invalid reCAPTCHA. Please try again.")

    form = LoginForm()
    return render(request, "main_app/login.html", {"form": form})


# ----------------------- Emergency Contacts -----------------------
@login_required(login_url='/login/')
def emergency_contact(request):
    contacts = contact.objects.filter(user=request.user)
    total_contacts = contacts.count()
    return render(request, "main_app/emergency_contact.html", {
        "contacts": contacts,
        "total_contacts": total_contacts
    })


# ✅ FIXED: Create Contact (now saves properly)
@login_required(login_url='/login/')
def create_contact(request):
    inst = contact(user=request.user)
    form = ContactForm(instance=inst)

    if request.method == "POST":
        form = ContactForm(request.POST, instance=inst)
        if form.is_valid():
            form.save()
            messages.success(request, "New contact created successfully!")
            return redirect("main_app:emergency_contact")
        else:
            messages.error(request, "Please correct the form errors below.")

    return render(request, "main_app/create_contact.html", {
        "form": form,
        "recaptcha_site_key": settings.GOOGLE_RECAPTCHA_SITE_KEY,
    })


@login_required(login_url='/login/')
def update_contact(request, pk):
    curr_contact = get_object_or_404(contact, id=pk, user=request.user)

    if request.method == "POST":
        form = ContactForm(request.POST, instance=curr_contact)
        if form.is_valid():
            form.save()
            messages.success(request, "Contact updated successfully!")
            return redirect("main_app:emergency_contact")
    else:
        form = ContactForm(instance=curr_contact)

    return render(request, "main_app/create_contact.html", {"form": form})


@login_required(login_url='/login/')
def delete_contact(request, pk):
    curr_contact = get_object_or_404(contact, id=pk, user=request.user)

    if request.method == "POST":
        curr_contact.delete()
        messages.success(request, "Contact deleted successfully!")
        return redirect("main_app:emergency_contact")

    return render(request, "main_app/delete_contact.html", {"item": curr_contact})


# ----------------------- Emergency Alert -----------------------
@login_required(login_url='/login/')
def emergency(request):
    contacts = contact.objects.filter(user=request.user)
    link = f"http://www.google.com/maps/place/{lat},{log}"

    for c in contacts:
        send_email(request.user.username, c.email, link)
        try:
            send_whatsapp([c.mobile_no], request.user.username, link)
        except Exception:
            messages.error(request, f"Failed to send WhatsApp to {c.name}.")

    messages.success(request, "Emergency alerts sent successfully!")
    return redirect("main_app:emergency_contact")


# ----------------------- Password Change -----------------------
@login_required(login_url='/login/')
def change_password(request):
    if request.method == "POST":
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Password updated successfully!")
            return redirect("main_app:home")
    else:
        form = PasswordChangeForm(request.user)
    return render(request, "main_app/change_password.html", {"form": form})


# ----------------------- Static Pages -----------------------
def helpline_numbers(request):
    return render(request, "main_app/helpline_numbers.html")

def ngo_details(request):
    return render(request, "main_app/ngo_details.html")

def gallery(request):
    return render(request, "main_app/gallery.html")

def FAQ(request):
    return render(request, "main_app/FAQ.html")

def women_laws(request):
    return render(request, "main_app/women_laws.html")

def developers(request):
    return render(request, "main_app/developers.html")

def women_rights(request):
    return render(request, "main_app/women_rights.html")


# ----------------------- Error & Validation -----------------------
def page_not_found(request, exception=None):
    return render(request, "main_app/404.html", status=404)


def check_username(request):
    username = request.GET.get("name")
    exists = User.objects.filter(username=username).exists()
    return JsonResponse({"exists": "yes" if exists else "no"})


def check_email(request):
    email = request.GET.get("email")
    exists = User.objects.filter(email=email).exists()
    return JsonResponse({"exists": "yes" if exists else "no"})


# ----------------------- Contact Page -----------------------
def contact_user(request):
    if request.method == "POST":
        message_name = request.POST.get("message-name")
        message_email = request.POST.get("message-email")
        message = request.POST.get("message")

        send_email(message_name, message, message_email, ["rescue@gmail.com"])
        return render(
            request, "main_app/contact_user.html", {"message_name": message_name}
        )
    return render(request, "main_app/contact_user.html")
