# Image de l'API : modèle + code + bibliothèques, identique partout
FROM python:3.12-slim
WORKDIR /app
# Bibliothèques d'abord : cette couche reste en cache tant que requirements-api.txt ne change pas
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY src/variables.py src/variables.py
COPY api/ api/
COPY models/ models/
# Utilisateur sans privilèges
RUN useradd -m app
USER app
EXPOSE 8000
# La clé d'API arrive au lancement (docker run -e API_KEY=... ou Secret Kubernetes), jamais dans l'image
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
