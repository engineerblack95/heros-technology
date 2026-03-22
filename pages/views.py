from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.generic import TemplateView
from .forms import ContactForm
from .models import FAQ


# 💌 Contact Page — handles contact form submission
def contact_view(request):
    """
    Handles the contact form submission.
    Saves valid messages to the database and displays success notification.
    """
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "✅ Your message has been sent successfully! We'll get back to you soon."
            )
            return redirect('pages:contact')
        else:
            messages.error(request, "❌ Please correct the errors below.")
    else:
        form = ContactForm()

    return render(request, 'pages/contact.html', {'form': form})


# ❓ FAQ Page — displays list of frequently asked questions
def faq_view(request):
    """
    Displays all FAQ entries stored in the database.
    """
    faqs = FAQ.objects.all().order_by('id')  # optional: keeps consistent order
    return render(request, 'pages/faq.html', {'faqs': faqs})


# 🏢 About Page — static content via TemplateView
class AboutView(TemplateView):
    """
    Static 'About Us' page.
    You can also add context data dynamically later if needed (e.g., team members).
    """
    template_name = "pages/about.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # You can pass extra data to template here
        # Example: context['team'] = Team.objects.all()
        return context
