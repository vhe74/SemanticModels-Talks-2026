# agent/tools_executor.py
"""
Exécution des outils de l'agent.
Chaque outil traduit les paramètres en requêtes validées par la semantic layer.
"""

import duckdb
import yaml
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Any
import statistics


@dataclass
class ToolResult:
    """Résultat d'un appel d'outil."""
    success: bool
    data: Any
    error: str = None
    metadata: dict = None


class ToolsExecutor:
    """Exécute les outils de l'agent en s'appuyant sur la semantic layer."""
    
    def __init__(self, db_path: str, semantic_model_path: str):
        self.conn = duckdb.connect(db_path)
        with open(semantic_model_path, 'r') as f:
            self.model = yaml.safe_load(f)
        self._build_indexes()
    
    def _build_indexes(self):
        """Construit des index pour accès rapide."""
        self.metrics = {m['name']: m for m in self.model['metrics']}
        self.dimensions = {d['name']: d for d in self.model['dimensions']}
        self.time_periods = {
            'current_quarter': self._current_quarter_filter,
            'previous_quarter': self._previous_quarter_filter,
            'current_year': self._current_year_filter,
            'previous_year': self._previous_year_filter,
            'last_30_days': self._last_n_days_filter(30),
            'last_90_days': self._last_n_days_filter(90),
            'last_12_months': self._last_n_months_filter(12),
        }
    
    # ═══════════════════════════════════════════════════════════════
    # FILTRES TEMPORELS
    # ═══════════════════════════════════════════════════════════════
    
    def _current_quarter_filter(self) -> str:
        return "order_date >= DATE_TRUNC('quarter', CURRENT_DATE) AND order_date < DATE_TRUNC('quarter', CURRENT_DATE) + INTERVAL '3 months'"
    
    def _previous_quarter_filter(self) -> str:
        return "order_date >= DATE_TRUNC('quarter', CURRENT_DATE) - INTERVAL '3 months' AND order_date < DATE_TRUNC('quarter', CURRENT_DATE)"
    
    def _current_year_filter(self) -> str:
        return "order_date >= DATE_TRUNC('year', CURRENT_DATE) AND order_date < DATE_TRUNC('year', CURRENT_DATE) + INTERVAL '1 year'"
    
    def _previous_year_filter(self) -> str:
        return "order_date >= DATE_TRUNC('year', CURRENT_DATE) - INTERVAL '1 year' AND order_date < DATE_TRUNC('year', CURRENT_DATE)"
    
    def _last_n_days_filter(self, n: int):
        def filter_fn() -> str:
            return f"order_date >= CURRENT_DATE - INTERVAL '{n} days'"
        return filter_fn
    
    def _last_n_months_filter(self, n: int):
        def filter_fn() -> str:
            return f"order_date >= CURRENT_DATE - INTERVAL '{n} months'"
        return filter_fn
    
    # ═══════════════════════════════════════════════════════════════
    # DISCOVERY TOOLS
    # ═══════════════════════════════════════════════════════════════
    
    def list_metrics(self, **kwargs) -> ToolResult:
        """Liste toutes les métriques disponibles."""
        metrics_list = [
            {
                "name": m['name'],
                "display_name": m['display_name'],
                "description": m['description'],
                "compatible_dimensions": m['dimensions']
            }
            for m in self.model['metrics']
        ]
        return ToolResult(success=True, data={"metrics": metrics_list})
    
    def list_dimensions(self, **kwargs) -> ToolResult:
        """Liste toutes les dimensions disponibles."""
        dims_list = [
            {
                "name": d['name'],
                "display_name": d['display_name'],
                "description": d['description'],
                "type": d['type'],
                "values": d.get('values', 'dynamic')
            }
            for d in self.model['dimensions']
        ]
        return ToolResult(success=True, data={"dimensions": dims_list})
    
    def get_metric_details(self, metric_name: str, **kwargs) -> ToolResult:
        """Récupère les détails d'une métrique."""
        if metric_name not in self.metrics:
            return ToolResult(
                success=False,
                data=None,
                error=f"Métrique '{metric_name}' non trouvée. Disponibles: {list(self.metrics.keys())}"
            )
        
        m = self.metrics[metric_name]
        return ToolResult(
            success=True,
            data={
                "name": m['name'],
                "display_name": m['display_name'],
                "description": m['description'],
                "formula": m['sql'],
                "filters_applied": m.get('filters', []),
                "compatible_dimensions": m['dimensions'],
                "format": m.get('formats', {}).get('value', 'number')
            }
        )
    
    def get_dimension_values(self, dimension_name: str, **kwargs) -> ToolResult:
        """Récupère les valeurs d'une dimension."""
        if dimension_name not in self.dimensions:
            return ToolResult(
                success=False,
                data=None,
                error=f"Dimension '{dimension_name}' non trouvée. Disponibles: {list(self.dimensions.keys())}"
            )
        
        dim = self.dimensions[dimension_name]
        
        # Valeurs pré-définies
        if 'values' in dim:
            return ToolResult(
                success=True,
                data={"dimension": dimension_name, "values": dim['values']}
            )
        
        # Valeurs dynamiques
        query = f"SELECT DISTINCT {dim['column']} FROM fact_orders WHERE {dim['column']} IS NOT NULL ORDER BY 1 LIMIT 50"
        result = self.conn.execute(query).fetchall()
        values = [row[0] for row in result]
        
        return ToolResult(
            success=True,
            data={"dimension": dimension_name, "values": values}
        )
    
    def get_date_range(self, **kwargs) -> ToolResult:
        """Récupère la plage de dates disponible."""
        query = "SELECT MIN(order_date) as min_date, MAX(order_date) as max_date FROM fact_orders"
        result = self.conn.execute(query).fetchone()
        
        return ToolResult(
            success=True,
            data={
                "min_date": str(result[0]),
                "max_date": str(result[1])
            }
        )
    
    # ═══════════════════════════════════════════════════════════════
    # QUERY TOOLS
    # ═══════════════════════════════════════════════════════════════
    
    def get_metric(
        self,
        metric_name: str,
        group_by: list = None,
        filters: dict = None,
        time_period: str = None,
        date_from: str = None,
        date_to: str = None,
        time_grain: str = None,
        order_by: str = "metric_desc",
        limit: int = 20,
        **kwargs
    ) -> ToolResult:
        """Récupère une métrique avec les paramètres spécifiés."""
        
        # Validation
        if metric_name not in self.metrics:
            return ToolResult(
                success=False,
                data=None,
                error=f"Métrique '{metric_name}' non trouvée"
            )
        
        metric = self.metrics[metric_name]
        
        # Validation des dimensions
        if group_by:
            invalid = [d for d in group_by if d not in metric['dimensions']]
            if invalid:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"Dimensions non compatibles avec {metric_name}: {invalid}. Compatibles: {metric['dimensions']}"
                )
        
        # Construction de la requête
        query = self._build_metric_query(
            metric, group_by, filters, time_period, 
            date_from, date_to, time_grain, order_by, limit
        )
        
        try:
            result = self.conn.execute(query).fetchdf()
            data = result.to_dict(orient='records')
            
            return ToolResult(
                success=True,
                data={
                    "metric": metric['display_name'],
                    "rows": data,
                    "row_count": len(data)
                },
                metadata={"query": query}
            )
        except Exception as e:
            return ToolResult(success=False, data=None, error=str(e))
    
    def _build_metric_query(
        self, metric, group_by, filters, time_period,
        date_from, date_to, time_grain, order_by, limit
    ) -> str:
        """Construit la requête SQL pour une métrique."""
        
        select_parts = []
        
        # Dimensions de groupement
        if group_by:
            for dim_name in group_by:
                dim = self.dimensions[dim_name]
                if dim['type'] == 'time' and time_grain:
                    select_parts.append(f"DATE_TRUNC('{time_grain}', {dim['column']})::DATE AS {dim_name}")
                else:
                    select_parts.append(f"{dim['column']} AS {dim_name}")
        
        # Métrique
        select_parts.append(f"{metric['sql']} AS value")
        
        # WHERE
        where_parts = []
        
        # Filtres de la métrique
        if 'filters' in metric:
            where_parts.extend(metric['filters'])
        
        # Filtre temporel
        if time_period and time_period in self.time_periods:
            where_parts.append(self.time_periods[time_period]())
        elif date_from or date_to:
            if date_from:
                where_parts.append(f"order_date >= '{date_from}'")
            if date_to:
                where_parts.append(f"order_date <= '{date_to}'")
        
        # Filtres personnalisés
        if filters:
            for dim_name, value in filters.items():
                if dim_name in self.dimensions:
                    dim = self.dimensions[dim_name]
                    if isinstance(value, list):
                        vals = ", ".join([f"'{v}'" for v in value])
                        where_parts.append(f"{dim['column']} IN ({vals})")
                    else:
                        where_parts.append(f"{dim['column']} = '{value}'")
        
        where_clause = " AND ".join(where_parts) if where_parts else "1=1"
        
        # GROUP BY
        group_clause = ""
        if group_by:
            group_clause = f"GROUP BY {', '.join([str(i+1) for i in range(len(group_by))])}"
        
        # ORDER BY
        if order_by == "metric_desc":
            order_clause = "ORDER BY value DESC"
        elif order_by == "metric_asc":
            order_clause = "ORDER BY value ASC"
        elif order_by == "dimension_asc" and group_by:
            order_clause = "ORDER BY 1 ASC"
        elif order_by == "dimension_desc" and group_by:
            order_clause = "ORDER BY 1 DESC"
        else:
            order_clause = "ORDER BY value DESC"
        
        query = f"""
SELECT {', '.join(select_parts)}
FROM fact_orders
WHERE {where_clause}
{group_clause}
{order_clause}
LIMIT {min(limit, 100)}
        """.strip()
        
        return query
    
    def get_multiple_metrics(
        self,
        metric_names: list,
        group_by: list = None,
        filters: dict = None,
        time_period: str = None,
        **kwargs
    ) -> ToolResult:
        """Récupère plusieurs métriques en une requête."""
        
        # Validation
        invalid_metrics = [m for m in metric_names if m not in self.metrics]
        if invalid_metrics:
            return ToolResult(
                success=False,
                data=None,
                error=f"Métriques non trouvées: {invalid_metrics}"
            )
        
        # Construction SELECT
        select_parts = []
        
        if group_by:
            for dim_name in group_by:
                dim = self.dimensions[dim_name]
                select_parts.append(f"{dim['column']} AS {dim_name}")
        
        for metric_name in metric_names:
            metric = self.metrics[metric_name]
            select_parts.append(f"{metric['sql']} AS {metric_name}")
        
        # WHERE
        where_parts = []
        if time_period and time_period in self.time_periods:
            where_parts.append(self.time_periods[time_period]())
        if filters:
            for dim_name, value in filters.items():
                if dim_name in self.dimensions:
                    dim = self.dimensions[dim_name]
                    where_parts.append(f"{dim['column']} = '{value}'")
        
        where_clause = " AND ".join(where_parts) if where_parts else "1=1"
        
        # GROUP BY
        group_clause = ""
        if group_by:
            group_clause = f"GROUP BY {', '.join([str(i+1) for i in range(len(group_by))])}"
        
        query = f"SELECT {', '.join(select_parts)} FROM fact_orders WHERE {where_clause} {group_clause} LIMIT 50"
        
        try:
            result = self.conn.execute(query).fetchdf()
            return ToolResult(
                success=True,
                data={"rows": result.to_dict(orient='records')}
            )
        except Exception as e:
            return ToolResult(success=False, data=None, error=str(e))
    
    def get_top_n(
        self,
        metric_name: str,
        dimension: str,
        n: int = 5,
        order: str = "top",
        filters: dict = None,
        time_period: str = None,
        **kwargs
    ) -> ToolResult:
        """Récupère le top/bottom N."""
        
        result = self.get_metric(
            metric_name=metric_name,
            group_by=[dimension],
            filters=filters,
            time_period=time_period,
            order_by="metric_desc" if order == "top" else "metric_asc",
            limit=n
        )
        
        if result.success:
            result.data["ranking_type"] = f"{'Top' if order == 'top' else 'Bottom'} {n}"
        
        return result
    
    # ═══════════════════════════════════════════════════════════════
    # ANALYSIS TOOLS
    # ═══════════════════════════════════════════════════════════════
    
    def compare_periods(
        self,
        metric_name: str,
        period_1: str,
        period_2: str,
        group_by: list = None,
        filters: dict = None,
        **kwargs
    ) -> ToolResult:
        """Compare une métrique entre deux périodes."""
        
        # Récupérer les données pour chaque période
        result_1 = self.get_metric(
            metric_name=metric_name,
            group_by=group_by,
            filters=filters,
            time_period=period_1
        )
        
        result_2 = self.get_metric(
            metric_name=metric_name,
            group_by=group_by,
            filters=filters,
            time_period=period_2
        )
        
        if not result_1.success or not result_2.success:
            return ToolResult(
                success=False,
                data=None,
                error=f"Erreur: {result_1.error or result_2.error}"
            )
        
        # Calculer les variations
        if group_by:
            # Comparaison par dimension
            data_1 = {tuple(row.get(d) for d in group_by): row['value'] for row in result_1.data['rows']}
            data_2 = {tuple(row.get(d) for d in group_by): row['value'] for row in result_2.data['rows']}
            
            comparison = []
            all_keys = set(data_1.keys()) | set(data_2.keys())
            
            for key in all_keys:
                val_1 = data_1.get(key, 0)
                val_2 = data_2.get(key, 0)
                variation = val_1 - val_2
                variation_pct = (variation / val_2 * 100) if val_2 != 0 else None
                
                row = {group_by[i]: key[i] for i in range(len(group_by))}
                row.update({
                    f"{period_1}": val_1,
                    f"{period_2}": val_2,
                    "variation": variation,
                    "variation_pct": round(variation_pct, 2) if variation_pct else None
                })
                comparison.append(row)
            
            # Trier par variation
            comparison.sort(key=lambda x: abs(x.get('variation', 0)), reverse=True)
            
        else:
            # Comparaison globale
            val_1 = result_1.data['rows'][0]['value'] if result_1.data['rows'] else 0
            val_2 = result_2.data['rows'][0]['value'] if result_2.data['rows'] else 0
            variation = val_1 - val_2
            variation_pct = (variation / val_2 * 100) if val_2 != 0 else None
            
            comparison = [{
                f"{period_1}": val_1,
                f"{period_2}": val_2,
                "variation": variation,
                "variation_pct": round(variation_pct, 2) if variation_pct else None
            }]
        
        return ToolResult(
            success=True,
            data={
                "metric": metric_name,
                "period_1": period_1,
                "period_2": period_2,
                "comparison": comparison
            }
        )
    
    def compare_segments(
        self,
        metric_name: str,
        dimension: str,
        values: list = None,
        time_period: str = None,
        **kwargs
    ) -> ToolResult:
        """Compare une métrique entre segments."""
        
        filters = None
        if values:
            filters = {dimension: values}
        
        result = self.get_metric(
            metric_name=metric_name,
            group_by=[dimension],
            filters=filters,
            time_period=time_period,
            order_by="metric_desc"
        )
        
        if result.success and result.data['rows']:
            # Ajouter le total et les parts
            total = sum(row['value'] for row in result.data['rows'])
            for row in result.data['rows']:
                row['share_pct'] = round(row['value'] / total * 100, 2) if total > 0 else 0
            result.data['total'] = total
        
        return result
    
    def calculate_share(
        self,
        metric_name: str,
        dimension: str,
        filters: dict = None,
        time_period: str = None,
        **kwargs
    ) -> ToolResult:
        """Calcule les parts de chaque valeur."""
        
        result = self.get_metric(
            metric_name=metric_name,
            group_by=[dimension],
            filters=filters,
            time_period=time_period
        )
        
        if result.success and result.data['rows']:
            total = sum(row['value'] for row in result.data['rows'])
            shares = [
                {
                    dimension: row[dimension],
                    "value": row['value'],
                    "share_pct": round(row['value'] / total * 100, 2) if total > 0 else 0
                }
                for row in result.data['rows']
            ]
            shares.sort(key=lambda x: x['share_pct'], reverse=True)
            
            return ToolResult(
                success=True,
                data={
                    "metric": metric_name,
                    "dimension": dimension,
                    "total": total,
                    "shares": shares
                }
            )
        
        return result
    
    def detect_anomalies(
        self,
        metric_name: str,
        dimension: str,
        time_period: str = None,
        threshold: float = 2.0,
        **kwargs
    ) -> ToolResult:
        """Détecte les anomalies."""
        
        result = self.get_metric(
            metric_name=metric_name,
            group_by=[dimension],
            time_period=time_period,
            limit=100
        )
        
        if not result.success or not result.data['rows']:
            return result
        
        values = [row['value'] for row in result.data['rows']]
        mean = statistics.mean(values)
        stdev = statistics.stdev(values) if len(values) > 1 else 0
        
        anomalies = []
        for row in result.data['rows']:
            if stdev > 0:
                z_score = (row['value'] - mean) / stdev
                if abs(z_score) > threshold:
                    anomalies.append({
                        dimension: row[dimension],
                        "value": row['value'],
                        "z_score": round(z_score, 2),
                        "type": "high" if z_score > 0 else "low"
                    })
        
        return ToolResult(
            success=True,
            data={
                "metric": metric_name,
                "mean": round(mean, 2),
                "std_dev": round(stdev, 2),
                "threshold": threshold,
                "anomalies": anomalies,
                "anomaly_count": len(anomalies)
            }
        )
    
    def get_trend(
        self,
        metric_name: str,
        time_grain: str,
        time_period: str = "last_12_months",
        filters: dict = None,
        **kwargs
    ) -> ToolResult:
        """Analyse la tendance d'une métrique."""
        
        result = self.get_metric(
            metric_name=metric_name,
            group_by=["date"],
            filters=filters,
            time_period=time_period,
            time_grain=time_grain,
            order_by="dimension_asc",
            limit=100
        )
        
        if not result.success or len(result.data['rows']) < 2:
            return result
        
        # Calculer la tendance
        rows = result.data['rows']
        values = [row['value'] for row in rows]
        
        first_half = values[:len(values)//2]
        second_half = values[len(values)//2:]
        
        first_avg = statistics.mean(first_half) if first_half else 0
        second_avg = statistics.mean(second_half) if second_half else 0
        
        if first_avg > 0:
            trend_pct = (second_avg - first_avg) / first_avg * 100
        else:
            trend_pct = 0
        
        if trend_pct > 5:
            direction = "hausse"
        elif trend_pct < -5:
            direction = "baisse"
        else:
            direction = "stable"
        
        return ToolResult(
            success=True,
            data={
                "metric": metric_name,
                "time_grain": time_grain,
                "data_points": rows,
                "trend": {
                    "direction": direction,
                    "variation_pct": round(trend_pct, 2),
                    "first_period_avg": round(first_avg, 2),
                    "second_period_avg": round(second_avg, 2)
                }
            }
        )
    
    # ═══════════════════════════════════════════════════════════════
    # VALIDATION TOOLS
    # ═══════════════════════════════════════════════════════════════
    
    def validate_query(
        self,
        metric_name: str,
        dimensions: list = None,
        filters: dict = None,
        **kwargs
    ) -> ToolResult:
        """Valide une combinaison métrique/dimensions/filtres."""
        
        errors = []
        warnings = []
        
        # Métrique existe ?
        if metric_name not in self.metrics:
            errors.append(f"Métrique '{metric_name}' non trouvée")
        else:
            metric = self.metrics[metric_name]
            
            # Dimensions compatibles ?
            if dimensions:
                invalid = [d for d in dimensions if d not in metric['dimensions']]
                if invalid:
                    errors.append(f"Dimensions non compatibles: {invalid}")
            
            # Filtres valides ?
            if filters:
                for dim_name in filters:
                    if dim_name not in self.dimensions:
                        errors.append(f"Dimension de filtre inconnue: {dim_name}")
        
        return ToolResult(
            success=len(errors) == 0,
            data={
                "valid": len(errors) == 0,
                "errors": errors,
                "warnings": warnings
            }
        )
    
    def explain_metric(self, metric_name: str, **kwargs) -> ToolResult:
        """Explique une métrique en langage naturel."""
        
        if metric_name not in self.metrics:
            return ToolResult(
                success=False,
                data=None,
                error=f"Métrique '{metric_name}' non trouvée"
            )
        
        m = self.metrics[metric_name]
        
        explanation = f"""
**{m['display_name']}** ({m['name']})

{m['description']}

**Comment c'est calculé :**
`{m['sql']}`
"""
        
        if 'filters' in m:
            explanation += f"\n**Filtres appliqués automatiquement :**\n"
            for f in m['filters']:
                explanation += f"- `{f}`\n"
        
        explanation += f"\n**Peut être découpé par :** {', '.join(m['dimensions'])}"
        
        return ToolResult(
            success=True,
            data={"explanation": explanation.strip()}
        )
    
    # ═══════════════════════════════════════════════════════════════
    # DISPATCHER
    # ═══════════════════════════════════════════════════════════════
    
    def execute(self, tool_name: str, inputs: dict) -> ToolResult:
        """Exécute un outil par son nom."""
        
        tool_map = {
            "list_metrics": self.list_metrics,
            "list_dimensions": self.list_dimensions,
            "get_metric_details": self.get_metric_details,
            "get_dimension_values": self.get_dimension_values,
            "get_date_range": self.get_date_range,
            "get_metric": self.get_metric,
            "get_multiple_metrics": self.get_multiple_metrics,
            "get_top_n": self.get_top_n,
            "compare_periods": self.compare_periods,
            "compare_segments": self.compare_segments,
            "calculate_share": self.calculate_share,
            "detect_anomalies": self.detect_anomalies,
            "get_trend": self.get_trend,
            "validate_query": self.validate_query,
            "explain_metric": self.explain_metric,
        }
        
        if tool_name not in tool_map:
            return ToolResult(
                success=False,
                data=None,
                error=f"Outil inconnu: {tool_name}"
            )
        
        return tool_map[tool_name](**inputs)