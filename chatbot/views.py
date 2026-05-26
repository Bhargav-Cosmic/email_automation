import re
from functools import lru_cache
from pathlib import Path

import google.generativeai as genai
from django.conf import settings
from django.core.mail import send_mail
from django.http import JsonResponse
from django.shortcuts import render

from .ai_engine.embeddings import create_embeddings, model
from .ai_engine.pdf_reader import extract_text_from_pdf, split_text
from .ai_engine.search import search, store_embeddings
from .models import Client, Lead


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_PDF_PATH = BASE_DIR / "sample.pdf"

hot_keywords = ["buy", "price", "cost", "interested", "demo"]
medium_keywords = ["details", "services", "how"]


GEMINI_API_KEY = settings.GEMINI_API_KEY
gemini_model = None

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    gemini_model = genai.GenerativeModel("gemini-2.5-flash")


@lru_cache(maxsize=16)
def get_client_knowledge(pdf_path_str):
    pdf_text = extract_text_from_pdf(pdf_path_str)
    chunks = split_text(pdf_text)
    embeddings = create_embeddings(chunks)
    index = store_embeddings(embeddings)
    return chunks, index


def get_active_client(request):
    client_id = request.GET.get("client_id")
    client_name = request.GET.get("client")

    if client_id:
        return Client.objects.filter(id=client_id).first()
    if client_name:
        return Client.objects.filter(name__iexact=client_name).first()
    return Client.objects.order_by("id").first()


def get_pdf_path_for_client(client):
    if client:
        client_pdf = BASE_DIR / f"{client.name}.pdf"
        if client_pdf.exists():
            return client_pdf
    return DEFAULT_PDF_PATH


def classify_lead_status(user_query):
    lowered_query = user_query.lower()
    status = "cold"

    if any(word in lowered_query for word in hot_keywords):
        status = "hot"
    elif any(word in lowered_query for word in medium_keywords):
        status = "medium"

    return status


def extract_contact_details(user_query):
    email_match = re.search(r"\b[\w\.-]+@[\w\.-]+\.\w+\b", user_query)
    phone_match = re.search(r"(?:\+?\d[\d\-\s\(\)]{8,}\d)", user_query)

    email = email_match.group() if email_match else None
    phone = None

    if phone_match:
        raw_phone = phone_match.group().strip()
        has_plus_prefix = raw_phone.startswith("+")
        digits_only = re.sub(r"\D", "", raw_phone)

        if has_plus_prefix and digits_only:
            phone = f"+{digits_only}"
        elif len(digits_only) == 10:
            phone = f"+91{digits_only}"
        elif len(digits_only) > 10:
            phone = f"+{digits_only}"

    return email, phone


def send_lead_email(email, user_query):
    if not email:
        return

    send_mail(
        subject="Thanks for contacting us",
        message=f"""Hi,

Thanks for your interest.

We received your message:
{user_query}

Our team will contact you soon.
""",
        from_email=settings.EMAIL_HOST_USER,
        recipient_list=[email],
        fail_silently=False,
    )


def home(request):
    return render(request, "index.html")


def chat(request):
    user_query = request.GET.get("message")

    if not user_query:
        return JsonResponse({"error": "Please provide ?message=your_query"}, status=400)

    try:
        if gemini_model is None:
            return JsonResponse(
                {"error": "Gemini API key is missing. Set GEMINI_API_KEY or GOOGLE_API_KEY in .env."},
                status=500,
            )

        client = get_active_client(request)
        pdf_path = get_pdf_path_for_client(client)
        chunks, index = get_client_knowledge(str(pdf_path))

        query_embedding = model.encode([user_query])
        relevant_chunks = search(query_embedding, index, chunks)
        context = " ".join(relevant_chunks)

        prompt = f"""
You are a business AI assistant.

Goals:
- Answer clearly
- If the user shows interest and has not shared contact details, politely ask for email and phone
- Collect contact details

Context:
{context}

User:
{user_query}
"""

        response = gemini_model.generate_content(prompt)
        email, phone = extract_contact_details(user_query)
        status = classify_lead_status(user_query)

        lead = None
        if email or phone:
            lead = Lead.objects.create(
                client=client,
                message=user_query,
                email=email,
                phone=phone,
                response=response.text,
                status=status,
            )
        elif status in {"hot", "medium"}:
            lead = Lead.objects.create(
                client=client,
                message=user_query,
                email=None,
                phone=None,
                response=response.text,
                status=status,
            )

        if lead:
            send_lead_email(email, user_query)

        return JsonResponse(
            {
                "question": user_query,
                "reply": response.text,
                "email": email,
                "phone": phone,
                "status": status,
                "client": client.name if client else "default",
                "captured_contact": bool(email or phone),
            }
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
