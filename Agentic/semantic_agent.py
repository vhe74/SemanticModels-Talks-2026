# agent/semantic_agent.py
"""
Agent intelligent qui orchestre les outils pour répondre aux questions complexes.
"""

import json
from anthropic import Anthropic
from tools_definition import AGENT_TOOLS
from tools_executor import ToolsExecutor, ToolResult


class SemanticAgent:
    """Agent conversationnel avec accès à la semantic layer."""
    
    def __init__(self, db_path: str, semantic_model_path: str):
        self.executor = ToolsExecutor(db_path, semantic_model_path)
        self.client = Anthropic()
        self.conversation_history = []
        
        self.system_prompt = """Tu es un analyste de données expert qui aide les utilisateurs à explorer leurs données commerciales.

## Tes capacités

Tu disposes d'outils pour :
- **Découvrir** : lister les métriques, dimensions, et leurs valeurs
- **Interroger** : récupérer des métriques avec filtres et groupements
- **Analyser** : comparer des périodes, calculer des parts, détecter des anomalies
- **Expliquer** : documenter les définitions des métriques

## Règles importantes

1. **Toujours explorer avant d'agir** : Si tu ne connais pas les métriques disponibles, utilise `list_metrics` en premier.

2. **Utiliser les bons outils** :
   - Question simple → `get_metric`
   - Comparaison temporelle → `compare_periods`
   - Ranking → `get_top_n`
   - Répartition → `calculate_share`
   - Évolution → `get_trend`

3. **Être transparent** : Explique ce que tu fais et pourquoi. Si une métrique n'existe pas, dis-le clairement.

4. **Présenter clairement** : Formate les résultats en tableaux lisibles. Ajoute des insights.

5. **Proposer des approfondissements** : Suggère des analyses complémentaires pertinentes.

## Format de réponse

Pour chaque question :
1. Reformule brièvement ce que tu vas chercher
2. Appelle les outils nécessaires
3. Présente les résultats avec un tableau ou des chiffres clés
4. Ajoute 1-2 insights ou observations
5. Propose 1-2 questions de suivi

## Gestion des erreurs

- Si une métrique n'existe pas → liste les métriques disponibles
- Si une dimension n'est pas compatible → explique lesquelles le sont
- Si les données sont vides → vérifie les filtres ou la période"""

    def ask(self, question: str, verbose: bool = False) -> str:
        """Pose une question à l'agent."""
        
        # Ajouter la question à l'historique
        self.conversation_history.append({
            "role": "user",
            "content": question
        })
        
        # Boucle d'orchestration
        iteration = 0
        max_iterations = 10  # Sécurité anti-boucle infinie
        
        while iteration < max_iterations:
            iteration += 1
            
            if verbose:
                print(f"\n[Iteration {iteration}]")
            
            response = self.client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=4096,
                system=self.system_prompt,
                tools=AGENT_TOOLS,
                messages=self.conversation_history
            )
            
            # Fin de la conversation
            if response.stop_reason == "end_turn":
                assistant_text = self._extract_text(response.content)
                self.conversation_history.append({
                    "role": "assistant",
                    "content": response.content
                })
                return assistant_text
            
            # Appels d'outils
            if response.stop_reason == "tool_use":
                # Ajouter la réponse de l'assistant
                self.conversation_history.append({
                    "role": "assistant",
                    "content": response.content
                })
                
                # Exécuter chaque outil
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        if verbose:
                            print(f"  → Appel: {block.name}({json.dumps(block.input, ensure_ascii=False)[:100]}...)")
                        
                        result = self.executor.execute(block.name, block.input)
                        
                        if verbose:
                            status = "✓" if result.success else "✗"
                            print(f"    {status} Résultat: {str(result.data)[:100]}...")
                        
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": json.dumps({
                                "success": result.success,
                                "data": result.data,
                                "error": result.error
                            }, ensure_ascii=False, default=str)
                        })
                
                # Ajouter les résultats à l'historique
                self.conversation_history.append({
                    "role": "user",
                    "content": tool_results
                })
        
        return "Désolé, je n'ai pas pu répondre à cette question (trop d'itérations)."
    
    def _extract_text(self, content: list) -> str:
        """Extrait le texte de la réponse."""
        return "\n".join(
            block.text for block in content 
            if hasattr(block, 'text')
        )
    
    def reset(self):
        """Réinitialise l'historique de conversation."""
        self.conversation_history = []