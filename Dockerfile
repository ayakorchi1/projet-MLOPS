# Image de l'API et de l'application « Atlas des écoles » : modèle + code + bibliothèques, identique partout
FROM python:3.12-slim
WORKDIR /app
# Bibliothèques d'abord : cette couche reste en cache tant que requirements-api.txt ne change pas
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY src/variables.py src/variables.py
COPY api/ api/
# Modèle en production, table des communes et adresses des écoles
COPY models/ models/
# Graphiques et résumés affichés par les pages « Modèles » et « Explications »
COPY reports/figures/ reports/figures/
COPY reports/resume_modeles.json reports/fusion.json reports/shap_global.png reports/shap_local.png reports/
# Utilisateur sans privilèges
RUN useradd -m app
USER app
EXPOSE 8000
# La clé d'API arrive au lancement (docker run -e API_KEY=... ou Secret Kubernetes), jamais dans l'image
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
