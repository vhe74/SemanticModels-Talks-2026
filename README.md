# Demos du talk "Modeles Sémantiques"

Ce talk a été donné à :

- Devoxx Paris 2026
- Voxxed Days Luxembourg 2026

## Prérequis

```bash
uv sync
```

Créer un fichier `.env` avec votre clé API Anthropic :

```
ANTHROPIC_API_KEY=sk-...
```

## Structure des démos

Les démos illustrent une progression : du schéma brut au modèle sémantique complet avec agent.

### Demo 1 — Sans modèle sémantique (`demo1-without-semantic.py`)

Le LLM reçoit directement un schéma de base de données brut (noms de tables, colonnes) et doit déduire comment calculer les métriques. Problème : le LLM peut inventer des formules, utiliser de mauvaises colonnes ou ignorer des filtres critiques (ex. exclure les commandes non payées du CA).

### Demo 2 — Avec modèle sémantique YAML (`demo2-with-semantic.py`)

Le modèle sémantique (`semantic_model.yaml`) est chargé et formaté avant d'être injecté dans le prompt. Le LLM dispose de définitions explicites : formules, filtres, dimensions autorisées. La qualité des requêtes générées est nettement supérieure.

### Demo 3 — Avec modèle sémantique en Markdown (`demo3-with-md-semantic.py`)

Variante de la demo 2 : le modèle sémantique est décrit en Markdown plutôt qu'en YAML structuré. Montre qu'un texte bien rédigé peut suffire comme couche sémantique, sans outillage supplémentaire.

### Demo 4 — Requête complexe avec ambiguïté (`demo4-complex-query.py`)

Illustre comment le modèle sémantique gère une question ambiguë ("Montre-moi les ventes de décembre") : au lieu de deviner, le LLM demande des précisions, car les règles le contraignent à ne pas utiliser de dates en dur.

### Demo 5 — Agent avec outils (`Agentic/`)

Pattern agent complet : le LLM orchestre plusieurs appels d'outils pour répondre à des questions analytiques complexes (comparaisons temporelles, multi-métriques, détection d'anomalies). La `MetricsAPI` expose les métriques comme des outils typés — le LLM n'écrit plus de SQL, il appelle une API.

**Fichiers :**
- `Agentic/semantic_agent.py` — agent principal avec boucle outil
- `Agentic/tools_definition.py` / `tools_executor.py` — définition et exécution des outils
- `Agentic/demo.py` — point d'entrée (mode démonstration ou interactif)
- `Agentic/metrics_catalog.yaml` — catalogue de métriques pour l'agent

### API de métriques (`MetricAPi/`)

Couche d'abstraction entre le LLM et DuckDB. Expose des métriques pré-définies via une interface typée (`MetricRequest` / `MetricResponse`). Le LLM ne peut interroger que ce qui est défini dans le catalogue — impossible de faire de l'injection SQL ou d'accéder à des colonnes non exposées.

**Fichiers :**
- `MetricAPi/metrics_api.py` — API principale
- `MetricAPi/llm_orchestrator.py` — orchestration LLM + API
- `MetricAPi/execution.md` — traces d'exécution

## Modèle sémantique (`semantic_model.yaml`)

Définit les métriques et dimensions disponibles :

| Métrique | Formule | Filtre |
|---|---|---|
| `revenue` | `SUM(amount_eur)` | `status = 'paid'` |
| `order_count` | `COUNT(DISTINCT order_id)` | — |
| `average_basket` | `revenue / order_count` | — |
| `margin` | `SUM(amount_eur - cost_eur)` | — |

Dimensions : `date` (order_date), `country` (shipping_country), `customer_segment` (premium / standard / new)
