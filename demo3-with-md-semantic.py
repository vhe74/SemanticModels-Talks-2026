import duckdb
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

# Schéma brut envoyé au LLM
schema = """
# Metriques

Chiffre d'affaires (revenue)
La somme du champ amount_eur des commandes dont le champ status vaut 'paid'. Les commandes en attente ou annulées sont donc exclues du calcul. Cet indicateur peut être découpé par date, par pays et par segment client.

Nombre de commandes (order_count)
Le comptage des valeurs distinctes du champ order_id, sans doublon.

Panier moyen (average_basket)
Le rapport entre revenue et order_count — autrement dit, le montant moyen dépensé par commande.

Marge brute (margin)
La somme des différences entre amount_eur (montant encaissé) et cost_eur (coût associé) pour chaque commande — ce qu'il reste après avoir soustrait les coûts directs.

# Dimensions

Date (date → colonne order_date) : regroupement possible par jour, semaine, mois, trimestre ou année.
Pays de livraison (country → colonne shipping_country) : le pays de destination de chaque commande.
Segment client (customer_segment → colonne cust_segment) : chaque client est classé en trois catégories — premium, standard ou new.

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

Réponds avec :
1. Les métriques utilisées
2. Les dimensions utilisées  
3. La requête SQL générée"""
    }]
)

print(response.content[0].text)