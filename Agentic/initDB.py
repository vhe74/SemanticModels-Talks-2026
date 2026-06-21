#!/usr/bin/env python3
"""
Création de la base de données DuckDB pour les démos Semantic Layer.

Dataset e-commerce avec :
- fact_orders : commandes (2023-2024)
- dim_customers : clients avec segments
- dim_products : produits avec catégories

Les données sont générées de manière réaliste avec :
- Saisonnalité (pics en décembre, creux en été)
- Variations par pays et segment
- Quelques anomalies pour les démos de détection
"""

import duckdb
import random
from datetime import datetime, timedelta
from pathlib import Path

# Configuration
DB_PATH = Path(__file__).parent / "ecommerce.duckdb"
SEED = 42
random.seed(SEED)

# ═══════════════════════════════════════════════════════════════════════════
# DONNÉES DE RÉFÉRENCE
# ═══════════════════════════════════════════════════════════════════════════

COUNTRIES = {
    "France": {"weight": 0.35, "avg_basket_mult": 1.0},
    "Germany": {"weight": 0.25, "avg_basket_mult": 1.1},
    "Belgium": {"weight": 0.10, "avg_basket_mult": 0.95},
    "Spain": {"weight": 0.12, "avg_basket_mult": 0.85},
    "Italy": {"weight": 0.10, "avg_basket_mult": 0.90},
    "Netherlands": {"weight": 0.08, "avg_basket_mult": 1.05},
}

CUSTOMER_SEGMENTS = {
    "premium": {"weight": 0.15, "basket_mult": 2.5, "order_freq": 3.0},
    "standard": {"weight": 0.55, "basket_mult": 1.0, "order_freq": 1.0},
    "new": {"weight": 0.30, "basket_mult": 0.7, "order_freq": 0.5},
}

PRODUCT_CATEGORIES = {
    "Electronics": {"weight": 0.25, "avg_price": 250, "margin_rate": 0.15},
    "Fashion": {"weight": 0.30, "avg_price": 80, "margin_rate": 0.45},
    "Home": {"weight": 0.20, "avg_price": 120, "margin_rate": 0.35},
    "Sports": {"weight": 0.15, "avg_price": 95, "margin_rate": 0.40},
    "Beauty": {"weight": 0.10, "avg_price": 45, "margin_rate": 0.55},
}

ORDER_STATUSES = ["paid", "paid", "paid", "paid", "pending", "cancelled", "refunded"]

# Saisonnalité par mois (multiplicateur)
SEASONALITY = {
    1: 0.85,   # Janvier - post-fêtes
    2: 0.80,   # Février
    3: 0.90,   # Mars
    4: 0.95,   # Avril
    5: 1.00,   # Mai
    6: 0.90,   # Juin
    7: 0.75,   # Juillet - vacances
    8: 0.70,   # Août - vacances
    9: 1.05,   # Septembre - rentrée
    10: 1.10,  # Octobre
    11: 1.30,  # Novembre - Black Friday
    12: 1.50,  # Décembre - Noël
}


def weighted_choice(options: dict) -> str:
    """Sélection pondérée."""
    items = list(options.keys())
    weights = [options[k]["weight"] for k in items]
    return random.choices(items, weights=weights, k=1)[0]


def generate_customers(n: int = 5000) -> list[dict]:
    """Génère les clients."""
    customers = []
    
    first_names = ["Jean", "Marie", "Pierre", "Sophie", "Lucas", "Emma", "Hugo", "Léa", 
                   "Thomas", "Chloé", "Nicolas", "Julie", "Antoine", "Camille", "Maxime",
                   "Hans", "Anna", "Klaus", "Maria", "Carlos", "Isabella", "Marco", "Elena"]
    
    last_names = ["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard", "Petit",
                  "Müller", "Schmidt", "García", "Rossi", "De Vries", "Janssen", "Lopez"]
    
    for i in range(n):
        segment = weighted_choice(CUSTOMER_SEGMENTS)
        country = weighted_choice(COUNTRIES)
        
        # Date de création : plus ancienne pour premium, récente pour new
        if segment == "premium":
            days_ago = random.randint(365, 730)
        elif segment == "standard":
            days_ago = random.randint(90, 500)
        else:  # new
            days_ago = random.randint(1, 120)
        
        created_at = datetime.now() - timedelta(days=days_ago)
        
        customers.append({
            "id": f"CUST_{i+1:05d}",
            "name": f"{random.choice(first_names)} {random.choice(last_names)}",
            "email": f"customer_{i+1}@example.com",
            "segment": segment,
            "country": country,
            "created_at": created_at.strftime("%Y-%m-%d"),
        })
    
    return customers


def generate_products(n: int = 500) -> list[dict]:
    """Génère les produits."""
    products = []
    
    product_names = {
        "Electronics": ["Smartphone", "Laptop", "Tablet", "Headphones", "Smartwatch", "Camera", "Speaker", "Monitor"],
        "Fashion": ["Jacket", "Sneakers", "Dress", "Jeans", "Shirt", "Bag", "Watch", "Sunglasses"],
        "Home": ["Lamp", "Chair", "Table", "Rug", "Vase", "Mirror", "Cushion", "Blanket"],
        "Sports": ["Running Shoes", "Yoga Mat", "Dumbbells", "Bicycle", "Tennis Racket", "Backpack", "Water Bottle"],
        "Beauty": ["Perfume", "Skincare Set", "Makeup Kit", "Hair Dryer", "Shampoo", "Face Cream", "Lipstick"],
    }
    
    brands = ["Premium Brand", "Standard Co", "Value Plus", "Elite", "Basic", "Pro Series"]
    
    for i in range(n):
        category = weighted_choice(PRODUCT_CATEGORIES)
        cat_info = PRODUCT_CATEGORIES[category]
        
        # Prix avec variation
        base_price = cat_info["avg_price"]
        price = round(base_price * random.uniform(0.5, 2.0), 2)
        cost = round(price * (1 - cat_info["margin_rate"]) * random.uniform(0.9, 1.1), 2)
        
        name = f"{random.choice(brands)} {random.choice(product_names[category])}"
        
        products.append({
            "id": f"PROD_{i+1:05d}",
            "sku": f"SKU-{category[:3].upper()}-{i+1:04d}",
            "name": name,
            "category": category,
            "price": price,
            "cost": cost,
        })
    
    return products


def generate_orders(
    customers: list[dict], 
    products: list[dict],
    start_date: str = "2023-01-01",
    end_date: str = "2024-12-31",
    base_orders_per_day: int = 150
) -> list[dict]:
    """Génère les commandes."""
    
    orders = []
    order_id = 0
    
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    current = start
    
    # Index clients par segment pour accès rapide
    customers_by_segment = {seg: [] for seg in CUSTOMER_SEGMENTS}
    for c in customers:
        customers_by_segment[c["segment"]].append(c)
    
    while current <= end:
        # Nombre de commandes ce jour (avec saisonnalité)
        month = current.month
        seasonality = SEASONALITY[month]
        
        # Moins de commandes le week-end
        day_of_week = current.weekday()
        if day_of_week >= 5:  # Samedi, Dimanche
            day_mult = 0.7
        else:
            day_mult = 1.0
        
        # Tendance croissante sur 2024
        if current.year == 2024:
            trend = 1.0 + (current.month - 1) * 0.02  # +2% par mois
        else:
            trend = 1.0
        
        n_orders = int(base_orders_per_day * seasonality * day_mult * trend * random.uniform(0.8, 1.2))
        
        for _ in range(n_orders):
            order_id += 1
            
            # Sélection client pondérée par fréquence de commande
            segment = weighted_choice(CUSTOMER_SEGMENTS)
            customer = random.choice(customers_by_segment[segment])
            
            # Produit
            product = random.choice(products)
            category_info = PRODUCT_CATEGORIES[product["category"]]
            
            # Quantité (premium achète plus)
            segment_info = CUSTOMER_SEGMENTS[segment]
            qty = max(1, int(random.gauss(2, 1) * segment_info["basket_mult"]))
            
            # Montants
            country_info = COUNTRIES[customer["country"]]
            base_amount = product["price"] * qty
            amount_eur = round(base_amount * country_info["avg_basket_mult"] * segment_info["basket_mult"], 2)
            cost_eur = round(product["cost"] * qty, 2)
            
            # Status
            status = random.choice(ORDER_STATUSES)
            
            # Heure de commande (distribution réaliste)
            hour = int(random.gauss(14, 4))  # Pic à 14h
            hour = max(8, min(22, hour))
            minute = random.randint(0, 59)
            
            order_datetime = current.replace(hour=hour, minute=minute)
            
            orders.append({
                "id": f"ORD_{order_id:07d}",
                "order_date": order_datetime.strftime("%Y-%m-%d %H:%M:%S"),
                "customer_id": customer["id"],
                "product_id": product["id"],
                "product_category": product["category"],
                "quantity": qty,
                "amount_eur": amount_eur,
                "cost_eur": cost_eur,
                "status": status,
                "shipping_country": customer["country"],
                "customer_segment": customer["segment"],
            })
        
        current += timedelta(days=1)
    
    # Ajouter quelques anomalies pour la démo
    # Grosse commande en Espagne
    orders.append({
        "id": f"ORD_{order_id+1:07d}",
        "order_date": "2024-10-15 11:30:00",
        "customer_id": "CUST_00001",
        "product_id": "PROD_00001",
        "product_category": "Electronics",
        "quantity": 50,
        "amount_eur": 125000.00,
        "cost_eur": 100000.00,
        "status": "paid",
        "shipping_country": "Spain",
        "customer_segment": "premium",
    })
    
    return orders


def create_database():
    """Crée la base de données DuckDB."""
    
    print("🦆 Création de la base de données DuckDB...")
    print(f"   Chemin : {DB_PATH}")
    
    # Supprimer si existe
    if DB_PATH.exists():
        DB_PATH.unlink()
    
    # Génération des données
    print("\n📊 Génération des données...")
    
    print("   → Clients...", end=" ")
    customers = generate_customers(5000)
    print(f"✓ {len(customers)} clients")
    
    print("   → Produits...", end=" ")
    products = generate_products(500)
    print(f"✓ {len(products)} produits")
    
    print("   → Commandes...", end=" ")
    orders = generate_orders(customers, products)
    print(f"✓ {len(orders)} commandes")
    
    # Création de la base
    print("\n💾 Insertion dans DuckDB...")
    
    conn = duckdb.connect(str(DB_PATH))
    
    # Table customers
    conn.execute("""
        CREATE TABLE dim_customers (
            id VARCHAR PRIMARY KEY,
            name VARCHAR,
            email VARCHAR,
            segment VARCHAR,
            country VARCHAR,
            created_at DATE
        )
    """)
    
    conn.executemany(
        "INSERT INTO dim_customers VALUES (?, ?, ?, ?, ?, ?)",
        [(c["id"], c["name"], c["email"], c["segment"], c["country"], c["created_at"]) 
         for c in customers]
    )
    print(f"   → dim_customers : {len(customers)} lignes")
    
    # Table products
    conn.execute("""
        CREATE TABLE dim_products (
            id VARCHAR PRIMARY KEY,
            sku VARCHAR,
            name VARCHAR,
            category VARCHAR,
            price DECIMAL(10,2),
            cost DECIMAL(10,2)
        )
    """)
    
    conn.executemany(
        "INSERT INTO dim_products VALUES (?, ?, ?, ?, ?, ?)",
        [(p["id"], p["sku"], p["name"], p["category"], p["price"], p["cost"]) 
         for p in products]
    )
    print(f"   → dim_products : {len(products)} lignes")
    
    # Table orders
    conn.execute("""
        CREATE TABLE fact_orders (
            id VARCHAR PRIMARY KEY,
            order_date TIMESTAMP,
            customer_id VARCHAR,
            product_id VARCHAR,
            product_category VARCHAR,
            quantity INTEGER,
            amount_eur DECIMAL(12,2),
            cost_eur DECIMAL(12,2),
            status VARCHAR,
            shipping_country VARCHAR,
            customer_segment VARCHAR
        )
    """)
    
    conn.executemany(
        "INSERT INTO fact_orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(o["id"], o["order_date"], o["customer_id"], o["product_id"], 
          o["product_category"], o["quantity"], o["amount_eur"], o["cost_eur"],
          o["status"], o["shipping_country"], o["customer_segment"]) 
         for o in orders]
    )
    print(f"   → fact_orders : {len(orders)} lignes")
    
    # Créer des vues pratiques
    conn.execute("""
        CREATE VIEW v_orders_with_details AS
        SELECT 
            o.*,
            c.name as customer_name,
            c.email as customer_email,
            p.name as product_name,
            p.sku as product_sku
        FROM fact_orders o
        LEFT JOIN dim_customers c ON o.customer_id = c.id
        LEFT JOIN dim_products p ON o.product_id = p.id
    """)
    print("   → v_orders_with_details : vue créée")
    
    # Statistiques
    print("\n📈 Statistiques de la base :")
    
    stats = conn.execute("""
        SELECT 
            COUNT(*) as total_orders,
            COUNT(DISTINCT customer_id) as unique_customers,
            COUNT(DISTINCT product_id) as unique_products,
            SUM(CASE WHEN status = 'paid' THEN amount_eur ELSE 0 END) as total_revenue,
            MIN(order_date) as first_order,
            MAX(order_date) as last_order
        FROM fact_orders
    """).fetchone()
    
    print(f"   • Commandes totales : {stats[0]:,}")
    print(f"   • Clients uniques : {stats[1]:,}")
    print(f"   • Produits uniques : {stats[2]:,}")
    print(f"   • CA total (payé) : {stats[3]:,.2f} €")
    print(f"   • Période : {stats[4]} → {stats[5]}")
    
    # CA par pays
    print("\n   CA par pays :")
    country_stats = conn.execute("""
        SELECT 
            shipping_country,
            SUM(CASE WHEN status = 'paid' THEN amount_eur ELSE 0 END) as revenue
        FROM fact_orders
        GROUP BY shipping_country
        ORDER BY revenue DESC
    """).fetchall()
    
    for country, revenue in country_stats:
        print(f"     • {country}: {revenue:,.2f} €")
    
    conn.close()
    
    print(f"\n✅ Base de données créée : {DB_PATH}")
    print(f"   Taille : {DB_PATH.stat().st_size / 1024 / 1024:.2f} MB")


if __name__ == "__main__":
    create_database()