# demo_without_semantic.py
import duckdb
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

# Schéma brut envoyé au LLM
schema = """
Tables:
- fact_orders (id, cust_id, ord_date, amt_net_eur, amt_gross_eur, amt_eur, cost_eur, status, ship_country)
- dim_customers (id, name, segment, created_at)
- dim_products (id, sku, category, price)
"""

client = Anthropic()

question = "Quel est le chiffre d'affaires par pays ce trimestre pour les clients premium ?"

response = client.messages.create(
    model="claude-sonnet-4-5",
    max_tokens=1024,
    messages=[{
        "role": "user",
        "content": f"""Tu es un assistant SQL. Génère une requête pour répondre à cette question.
        
Schéma : {schema}

Question : {question}

Réponds uniquement avec la rexquête SQL."""
    }]
)

print(response.content[0].text)