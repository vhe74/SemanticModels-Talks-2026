# agent/tools_definition.py
"""
Définition des outils disponibles pour l'agent.
Organisés en 4 catégories : Discovery, Query, Analysis, Validation.
"""

AGENT_TOOLS = [
    # ═══════════════════════════════════════════════════════════════
    # DISCOVERY TOOLS - Comprendre le modèle de données
    # ═══════════════════════════════════════════════════════════════
    {
        "name": "list_metrics",
        "description": """Liste toutes les métriques disponibles dans le modèle sémantique.
Retourne le nom, la description, et les dimensions compatibles pour chaque métrique.
Utilise cet outil en PREMIER pour savoir quelles métriques existent avant de répondre.""",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "list_dimensions",
        "description": """Liste toutes les dimensions disponibles pour découper les métriques.
Retourne le nom, la description, le type (categorical, time) et les valeurs possibles.""",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_metric_details",
        "description": """Récupère les détails complets d'une métrique spécifique.
Inclut la formule de calcul, les filtres appliqués, et les dimensions compatibles.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Nom de la métrique"
                }
            },
            "required": ["metric_name"]
        }
    },
    {
        "name": "get_dimension_values",
        "description": """Récupère toutes les valeurs distinctes d'une dimension.
Utile pour connaître les pays disponibles, les segments clients, etc.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "dimension_name": {
                    "type": "string",
                    "description": "Nom de la dimension"
                }
            },
            "required": ["dimension_name"]
        }
    },
    {
        "name": "get_date_range",
        "description": """Récupère la plage de dates disponible dans les données.
Retourne la date minimale et maximale, utile pour valider les filtres temporels.""",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    
    # ═══════════════════════════════════════════════════════════════
    # QUERY TOOLS - Récupérer des données
    # ═══════════════════════════════════════════════════════════════
    {
        "name": "get_metric",
        "description": """Récupère la valeur d'une métrique, optionnellement découpée par dimensions.
C'est l'outil principal pour obtenir des données chiffrées.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Nom de la métrique (ex: revenue, order_count, margin)"
                },
                "group_by": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Liste des dimensions pour grouper (ex: ['country', 'date'])"
                },
                "filters": {
                    "type": "object",
                    "description": "Filtres à appliquer. Format: {dimension: valeur} ou {dimension: [val1, val2]}"
                },
                "time_period": {
                    "type": "string",
                    "enum": ["current_quarter", "previous_quarter", "current_year", "previous_year", "last_30_days", "last_90_days", "last_12_months"],
                    "description": "Période temporelle pré-définie"
                },
                "date_from": {
                    "type": "string",
                    "description": "Date de début (YYYY-MM-DD). Alternative à time_period."
                },
                "date_to": {
                    "type": "string",
                    "description": "Date de fin (YYYY-MM-DD). Alternative à time_period."
                },
                "time_grain": {
                    "type": "string",
                    "enum": ["day", "week", "month", "quarter", "year"],
                    "description": "Granularité si group_by contient 'date'"
                },
                "order_by": {
                    "type": "string",
                    "enum": ["metric_asc", "metric_desc", "dimension_asc", "dimension_desc"],
                    "description": "Tri des résultats (défaut: metric_desc)"
                },
                "limit": {
                    "type": "integer",
                    "description": "Nombre max de lignes (défaut: 20, max: 100)"
                }
            },
            "required": ["metric_name"]
        }
    },
    {
        "name": "get_multiple_metrics",
        "description": """Récupère plusieurs métriques en une seule requête.
Utile pour les tableaux de bord ou les comparaisons multi-indicateurs.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_names": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Liste des métriques à récupérer"
                },
                "group_by": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Dimensions communes pour grouper"
                },
                "filters": {
                    "type": "object",
                    "description": "Filtres communs à appliquer"
                },
                "time_period": {
                    "type": "string",
                    "description": "Période temporelle"
                }
            },
            "required": ["metric_names"]
        }
    },
    {
        "name": "get_top_n",
        "description": """Récupère le top N ou bottom N pour une métrique selon une dimension.
Ex: Top 5 pays par CA, Bottom 3 produits par marge.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Métrique à classer"
                },
                "dimension": {
                    "type": "string",
                    "description": "Dimension de classement"
                },
                "n": {
                    "type": "integer",
                    "description": "Nombre de résultats (défaut: 5)"
                },
                "order": {
                    "type": "string",
                    "enum": ["top", "bottom"],
                    "description": "Top (plus élevés) ou Bottom (plus bas)"
                },
                "filters": {
                    "type": "object",
                    "description": "Filtres optionnels"
                },
                "time_period": {
                    "type": "string",
                    "description": "Période temporelle"
                }
            },
            "required": ["metric_name", "dimension"]
        }
    },
    
    # ═══════════════════════════════════════════════════════════════
    # ANALYSIS TOOLS - Calculer et comparer
    # ═══════════════════════════════════════════════════════════════
    {
        "name": "compare_periods",
        "description": """Compare une métrique entre deux périodes.
Calcule la valeur pour chaque période et la variation (absolue et %).""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Métrique à comparer"
                },
                "period_1": {
                    "type": "string",
                    "enum": ["current_quarter", "previous_quarter", "current_year", "previous_year"],
                    "description": "Première période"
                },
                "period_2": {
                    "type": "string",
                    "enum": ["current_quarter", "previous_quarter", "current_year", "previous_year"],
                    "description": "Deuxième période (référence)"
                },
                "group_by": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Dimensions pour décomposer la comparaison"
                },
                "filters": {
                    "type": "object",
                    "description": "Filtres à appliquer"
                }
            },
            "required": ["metric_name", "period_1", "period_2"]
        }
    },
    {
        "name": "compare_segments",
        "description": """Compare une métrique entre différentes valeurs d'une dimension.
Ex: Comparer le CA entre clients Premium vs Standard.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Métrique à comparer"
                },
                "dimension": {
                    "type": "string",
                    "description": "Dimension de comparaison"
                },
                "values": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Valeurs à comparer (optionnel, sinon toutes)"
                },
                "time_period": {
                    "type": "string",
                    "description": "Période temporelle"
                }
            },
            "required": ["metric_name", "dimension"]
        }
    },
    {
        "name": "calculate_share",
        "description": """Calcule la part (%) de chaque valeur d'une dimension dans le total.
Ex: Part de chaque pays dans le CA total.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Métrique pour calculer les parts"
                },
                "dimension": {
                    "type": "string",
                    "description": "Dimension de découpage"
                },
                "filters": {
                    "type": "object",
                    "description": "Filtres optionnels"
                },
                "time_period": {
                    "type": "string",
                    "description": "Période temporelle"
                }
            },
            "required": ["metric_name", "dimension"]
        }
    },
    {
        "name": "detect_anomalies",
        "description": """Détecte les valeurs anormales pour une métrique.
Identifie les points qui s'écartent significativement de la moyenne.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Métrique à analyser"
                },
                "dimension": {
                    "type": "string",
                    "description": "Dimension d'analyse"
                },
                "time_period": {
                    "type": "string",
                    "description": "Période temporelle"
                },
                "threshold": {
                    "type": "number",
                    "description": "Seuil d'écart-type pour anomalie (défaut: 2)"
                }
            },
            "required": ["metric_name", "dimension"]
        }
    },
    {
        "name": "get_trend",
        "description": """Analyse la tendance d'une métrique sur une période.
Retourne l'évolution temporelle et la direction générale (hausse/baisse/stable).""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Métrique à analyser"
                },
                "time_grain": {
                    "type": "string",
                    "enum": ["day", "week", "month", "quarter"],
                    "description": "Granularité temporelle"
                },
                "time_period": {
                    "type": "string",
                    "description": "Période d'analyse"
                },
                "filters": {
                    "type": "object",
                    "description": "Filtres optionnels"
                }
            },
            "required": ["metric_name", "time_grain"]
        }
    },
    
    # ═══════════════════════════════════════════════════════════════
    # VALIDATION TOOLS - Vérifier et expliquer
    # ═══════════════════════════════════════════════════════════════
    {
        "name": "validate_query",
        "description": """Valide qu'une combinaison métrique/dimensions/filtres est correcte.
Utilise cet outil si tu as un doute sur la faisabilité d'une requête.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string"
                },
                "dimensions": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "filters": {
                    "type": "object"
                }
            },
            "required": ["metric_name"]
        }
    },
    {
        "name": "explain_metric",
        "description": """Explique en langage naturel comment une métrique est calculée.
Utile pour répondre aux questions sur la définition des indicateurs.""",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric_name": {
                    "type": "string",
                    "description": "Métrique à expliquer"
                }
            },
            "required": ["metric_name"]
        }
    }
]