# demo_with_semantic.py
import duckdb
import yaml
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()


# Chargement du modèle sémantique
with open('semantic_model.yaml', 'r') as f:
    semantic_model = yaml.safe_load(f)

def format_semantic_context(model):
    """Formate le modèle sémantique pour le prompt."""
    context = "## Métriques disponibles\n\n"
    for metric in model['metrics']:
        context += f"- **{metric['name']}** : {metric['description']}\n"
        context += f"  - Formule : `{metric['formula']}`\n"
        if 'filters' in metric:
            context += f"  - Filtres appliqués : {metric['filters']}\n"
        context += f"  - Dimensions : {metric.get('dimensions', [])}\n\n"
    
    context += "## Dimensions disponibles\n\n"
    for dim in model['dimensions']:
        context += f"- **{dim['name']}** : {dim['description']}\n"
        if 'values' in dim:
            context += f"  - Valeurs possibles : {dim['values']}\n"
    
    return context

client = Anthropic()

question = "Quel est le chiffre d'affaires par pays ce trimestre pour les clients premium ?"

semantic_context = format_semantic_context(semantic_model)

#print(semantic_context)
print("-------------------------------------")

response = client.messages.create(
    model="claude-sonnet-4-5",
    max_tokens=1024,
    messages=[{
        "role": "user",
        "content": f"""Tu es un assistant analytique. Tu dois répondre aux questions en utilisant UNIQUEMENT les métriques et dimensions définies ci-dessous.

{semantic_context}

## Règles
- Utilise TOUJOURS les formules et filtres définis pour chaque métrique
- Ne fais JAMAIS de calcul qui n'est pas défini dans le modèle
- Si la question est ambiguë, demande des précisions
- Pour les dates, utilise des fonctions dynamiques (pas de dates en dur)

## Question
{question}

Réponds avec :
1. Les métriques utilisées
2. Les dimensions utilisées  
3. La requête SQL générée"""
    }]
)

print(response.content[0].text)