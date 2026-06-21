# orchestrator/llm_orchestrator.py
import json
from anthropic import Anthropic
from api.metrics_api import MetricsAPI, MetricRequest, create_metrics_tools, TimeGrain


class MetricsOrchestrator:
    """Orchestre les appels entre le LLM et l'API de métriques."""
    
    def __init__(self, api: MetricsAPI):
        self.api = api
        self.client = Anthropic()
        self.tools = create_metrics_tools(api)
        
        self.system_prompt = """Tu es un assistant analytique qui aide les utilisateurs à explorer leurs données commerciales.

Tu as accès à une API de métriques qui te permet de récupérer des indicateurs business pré-calculés.

IMPORTANT :
- Tu ne génères JAMAIS de SQL toi-même
- Tu utilises UNIQUEMENT les outils fournis pour récupérer les données
- Si une métrique n'existe pas, dis-le clairement
- Commence toujours par lister les métriques disponibles si tu n'es pas sûr

Quand tu réponds :
1. Explique brièvement ce que tu vas chercher
2. Appelle les outils nécessaires
3. Présente les résultats de manière claire et concise
4. Propose des analyses complémentaires si pertinent"""

    def ask(self, question: str) -> str:
        """Pose une question et obtient une réponse basée sur les métriques."""
        
        messages = [{"role": "user", "content": question}]
        
        # Boucle d'orchestration (le LLM peut appeler plusieurs outils)
        while True:
            response = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=4096,
                system=self.system_prompt,
                tools=self.tools,
                messages=messages
            )
            
            # Si le LLM a fini (pas d'appel d'outil)
            if response.stop_reason == "end_turn":
                # Extraire le texte de la réponse
                return self._extract_text(response.content)
            
            # Sinon, traiter les appels d'outils
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = self._execute_tool(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result, ensure_ascii=False, default=str)
                    })
            
            # Ajouter la réponse du LLM et les résultats d'outils
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
    
    def _execute_tool(self, tool_name: str, inputs: dict) -> dict:
        """Exécute un outil et retourne le résultat."""
        
        if tool_name == "list_available_metrics":
            return {"metrics": self.api.list_metrics()}
        
        elif tool_name == "list_available_dimensions":
            return {"dimensions": self.api.list_dimensions()}
        
        elif tool_name == "list_time_filters":
            return {"time_filters": self.api.list_time_filters()}
        
        elif tool_name == "get_dimension_values":
            values = self.api.get_dimension_values(inputs["dimension_name"])
            return {"dimension": inputs["dimension_name"], "values": values}
        
        elif tool_name == "get_metric":
            request = MetricRequest(
                metric_name=inputs["metric_name"],
                group_by=inputs.get("group_by"),
                filters=inputs.get("filters"),
                time_filter=inputs.get("time_filter"),
                time_grain=TimeGrain(inputs["time_grain"]) if inputs.get("time_grain") else None
            )
            response = self.api.get_metric(request)
            
            return {
                "success": response.success,
                "metric": response.metric_display_name,
                "data": response.data,
                "error": response.error
            }
        
        return {"error": f"Outil inconnu : {tool_name}"}
    
    def _extract_text(self, content: list) -> str:
        """Extrait le texte de la réponse."""
        return "\n".join(
            block.text for block in content 
            if hasattr(block, 'text')
        )