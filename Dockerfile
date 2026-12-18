# Image officielle Playwright : Chromium et ses dépendances déjà installés
FROM mcr.microsoft.com/playwright/python:v1.48.0-jammy
WORKDIR /app
# Polices de secours : arabe (Amiri) et lettres du haoussa (ɓ ɗ ƙ ƴ) pour les affiches traduites
RUN apt-get update && apt-get install -y --no-install-recommends fonts-hosny-amiri fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Modèle de détourage téléchargé pendant la construction (évite l'attente au premier usage)
ENV U2NET_HOME=/app/.u2net
RUN python -c "from rembg import new_session; new_session('isnet-general-use')" || true
# Serveur renforcé : le modèle de transcription mot à mot se télécharge au premier usage (pas sur l'offre gratuite)
ENV WHISPER_CACHE=/app/.whisper
COPY . .
ENV PORT=10000
CMD gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 150
