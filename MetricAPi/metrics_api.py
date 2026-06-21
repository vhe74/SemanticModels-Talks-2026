# api/metrics_api.py
import duckdb
import yaml
from dataclasses import dataclass
from typing import Optional
from enum import Enum


class TimeGrain(str, Enum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


@dataclass
class MetricRequest:
    """Requête pour récupérer une métrique."""
    metric_name: str
    group_by: list[str] = None
    filters: dict = None
    time_filter: str = None
    time_grain: TimeGrain = None
    limit: int = 100


@dataclass
class MetricResponse:
    """Réponse de l'API de métriques."""
    metric_name: str
    metric_display_name: str
    data: list[dict]
    query_executed: str  # Pour transparence / debug
    success: bool
    error: str = None


class MetricsAPI:
    """API pour interroger les métriques définies dans la semantic layer."""
    
    def __init__(self, db_path: str, catalog_path: str):
        self.conn = duckdb.connect(db_path)
        with open(catalog_path, 'r') as f:
            self.catalog = yaml.safe_load(f)
        self._build_indexes()
    
    def _build_indexes(self):
        """Construit des index pour accès rapide."""
        self.metrics = {m['name']: m for m in self.catalog['metrics']}
        self.dimensions = {d['name']: d for d in self.catalog['dimensions']}
        self.time_filters = {t['name']: t for t in self.catalog.get('time_filters', [])}
    
    def list_metrics(self) -> list[dict]:
        """Liste toutes les métriques disponibles."""
        return [
            {
                "name": m['name'],
                "display_name": m['display_name'],
                "description": m['description'],
                "available_dimensions": m['dimensions']
            }
            for m in self.catalog['metrics']
        ]
    
    def list_dimensions(self) -> list[dict]:
        """Liste toutes les dimensions disponibles."""
        return [
            {
                "name": d['name'],
                "display_name": d['display_name'],
                "description": d['description'],
                "type": d['type'],
                "values": d.get('values')
            }
            for d in self.catalog['dimensions']
        ]
    
    def list_time_filters(self) -> list[dict]:
        """Liste les filtres temporels pré-définis."""
        return [
            {
                "name": t['name'],
                "display_name": t['display_name']
            }
            for t in self.catalog.get('time_filters', [])
        ]
    
    def get_dimension_values(self, dimension_name: str) -> list[str]:
        """Récupère les valeurs possibles d'une dimension."""
        if dimension_name not in self.dimensions:
            return []
        
        dim = self.dimensions[dimension_name]
        
        # Si les valeurs sont pré-définies
        if 'values' in dim:
            return dim['values']
        
        # Sinon, requête pour les récupérer
        query = f"SELECT DISTINCT {dim['column']} FROM fact_orders ORDER BY 1 LIMIT 100"
        result = self.conn.execute(query).fetchall()
        return [row[0] for row in result if row[0] is not None]
    
    def get_metric(self, request: MetricRequest) -> MetricResponse:
        """Récupère une métrique avec les paramètres spécifiés."""
        
        # Validation
        if request.metric_name not in self.metrics:
            return MetricResponse(
                metric_name=request.metric_name,
                metric_display_name="",
                data=[],
                query_executed="",
                success=False,
                error=f"Métrique '{request.metric_name}' non trouvée. Métriques disponibles : {list(self.metrics.keys())}"
            )
        
        metric = self.metrics[request.metric_name]
        
        # Validation des dimensions
        if request.group_by:
            invalid_dims = [d for d in request.group_by if d not in metric['dimensions']]
            if invalid_dims:
                return MetricResponse(
                    metric_name=request.metric_name,
                    metric_display_name=metric['display_name'],
                    data=[],
                    query_executed="",
                    success=False,
                    error=f"Dimensions non supportées pour cette métrique : {invalid_dims}. Dimensions disponibles : {metric['dimensions']}"
                )
        
        # Construction de la requête
        query = self._build_query(metric, request)
        
        try:
            result = self.conn.execute(query).fetchdf()
            data = result.to_dict(orient='records')
            
            return MetricResponse(
                metric_name=request.metric_name,
                metric_display_name=metric['display_name'],
                data=data,
                query_executed=query,
                success=True
            )
        except Exception as e:
            return MetricResponse(
                metric_name=request.metric_name,
                metric_display_name=metric['display_name'],
                data=[],
                query_executed=query,
                success=False,
                error=str(e)
            )
    
    def _build_query(self, metric: dict, request: MetricRequest) -> str:
        """Construit la requête SQL à partir des paramètres."""
        
        # SELECT
        select_parts = []
        
        # Colonnes de groupement
        if request.group_by:
            for dim_name in request.group_by:
                dim = self.dimensions[dim_name]
                if dim['type'] == 'time' and request.time_grain:
                    select_parts.append(
                        f"DATE_TRUNC('{request.time_grain.value}', {dim['column']}) AS {dim_name}"
                    )
                else:
                    select_parts.append(f"{dim['column']} AS {dim_name}")
        
        # Métrique
        select_parts.append(f"{metric['sql']} AS {metric['name']}")
        
        select_clause = ", ".join(select_parts)
        
        # FROM
        from_clause = "fact_orders"
        
        # WHERE
        where_parts = []
        
        # Filtre temporel pré-défini
        if request.time_filter and request.time_filter in self.time_filters:
            where_parts.append(self.time_filters[request.time_filter]['sql'])
        
        # Filtres personnalisés
        if request.filters:
            for dim_name, value in request.filters.items():
                if dim_name in self.dimensions:
                    dim = self.dimensions[dim_name]
                    if isinstance(value, list):
                        values_str = ", ".join([f"'{v}'" for v in value])
                        where_parts.append(f"{dim['column']} IN ({values_str})")
                    else:
                        where_parts.append(f"{dim['column']} = '{value}'")
        
        where_clause = " AND ".join(where_parts) if where_parts else "1=1"
        
        # GROUP BY
        group_clause = ""
        if request.group_by:
            group_indices = [str(i+1) for i in range(len(request.group_by))]
            group_clause = f"GROUP BY {', '.join(group_indices)}"
        
        # ORDER BY
        order_clause = f"ORDER BY {metric['name']} DESC"
        
        # LIMIT
        limit_clause = f"LIMIT {request.limit}"
        
        query = f"""
SELECT {select_clause}
FROM {from_clause}
WHERE {where_clause}
{group_clause}
{order_clause}
{limit_clause}
        """.strip()
        
        return query


# Fonctions exposées comme "tools" pour le LLM
def create_metrics_tools(api: MetricsAPI) -> list[dict]:
    """Crée les définitions d'outils pour le LLM."""
    
    return [
        {
            "name": "list_available_metrics",
            "description": "Liste toutes les métriques disponibles avec leur description. Utilise cet outil en premier pour savoir quelles métriques existent.",
            "input_schema": {
                "type": "object",
                "properties": {},
                "required": []
            }
        },
        {
            "name": "list_available_dimensions",
            "description": "Liste toutes les dimensions disponibles pour découper les métriques (pays, segment client, date, etc.)",
            "input_schema": {
                "type": "object",
                "properties": {},
                "required": []
            }
        },
        {
            "name": "list_time_filters",
            "description": "Liste les filtres temporels pré-définis (ce trimestre, année en cours, etc.)",
            "input_schema": {
                "type": "object",
                "properties": {},
                "required": []
            }
        },
        {
            "name": "get_dimension_values",
            "description": "Récupère les valeurs possibles pour une dimension donnée",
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
            "name": "get_metric",
            "description": "Récupère les valeurs d'une métrique, optionnellement découpée par dimensions et filtrée",
            "input_schema": {
                "type": "object",
                "properties": {
                    "metric_name": {
                        "type": "string",
                        "description": "Nom de la métrique à récupérer"
                    },
                    "group_by": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Dimensions par lesquelles grouper les résultats"
                    },
                    "filters": {
                        "type": "object",
                        "description": "Filtres à appliquer (ex: {\"country\": \"France\"})"
                    },
                    "time_filter": {
                        "type": "string",
                        "description": "Filtre temporel pré-défini (ex: current_quarter)"
                    },
                    "time_grain": {
                        "type": "string",
                        "enum": ["day", "week", "month", "quarter", "year"],
                        "description": "Granularité temporelle si group_by contient 'date'"
                    }
                },
                "required": ["metric_name"]
            }
        }
    ]