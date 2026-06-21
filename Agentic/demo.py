# demos/demo_pattern3_agent.py
"""
Démo du Pattern 3 : Agent avec outils
L'agent orchestre plusieurs outils pour répondre à des questions complexes.
"""

from semantic_agent import SemanticAgent
from dotenv import load_dotenv

load_dotenv()

def main():
    print("=" * 70)
    print("DÉMO Agent avec outils")
    print("L'agent orchestre plusieurs appels pour des analyses complexes")
    print("=" * 70)
    
    agent = SemanticAgent(
        db_path="data/ecommerce.duckdb",
        semantic_model_path="metrics_catalog.yaml"
    )
    
    # Questions de complexité croissante
    questions = [
        # Niveau 1 : Question simple
        "Quel est le chiffre d'affaires ce trimestre ?",
        
        # Niveau 2 : Question avec découpage
        "Montre-moi le CA par pays, et dis-moi quel pays a la plus grosse part",
        
        # Niveau 3 : Comparaison temporelle
        "Compare le CA de ce trimestre vs le trimestre précédent. Quels pays progressent le plus ?",
        
        # Niveau 4 : Analyse multi-métriques
        "Donne-moi un tableau de bord avec le CA, le nombre de commandes et le panier moyen par segment client",
        
        # Niveau 5 : Question exploratoire
        "Y a-t-il des anomalies dans mes données de marge ? Si oui, lesquelles ?",
        
        # Niveau 6 : Question hors périmètre
        "Quel est le taux de satisfaction client ?",
    ]
    
    for i, question in enumerate(questions, 1):
        print(f"\n{'─' * 70}")
        print(f"❓ Question {i} : {question}")
        print('─' * 70)
        
        response = agent.ask(question, verbose=True)
        print(f"\n💬 Réponse :\n{response}")
        
        # Reset entre chaque question pour la démo
        agent.reset()
        
        input("\n[Appuyez sur Entrée pour la question suivante...]")
    
    print("\n" + "=" * 70)
    print("Fin de la démo")
    print("=" * 70)


def interactive_mode():
    """Mode interactif pour tester l'agent."""
    
    print("=" * 70)
    print("MODE INTERACTIF - Agent Semantic Layer")
    print("Tapez 'quit' pour quitter, 'reset' pour réinitialiser")
    print("=" * 70)
    
    agent = SemanticAgent(
        db_path="data/ecommerce.duckdb",
        semantic_model_path="metrics_catalog.yaml"
    )
    
    while True:
        question = input("\n❓ Votre question : ").strip()
        
        if question.lower() == 'quit':
            print("Au revoir !")
            break
        
        if question.lower() == 'reset':
            agent.reset()
            print("Conversation réinitialisée.")
            continue
        
        if not question:
            continue
        
        response = agent.ask(question, verbose=True)
        print(f"\n💬 {response}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--interactive":
        interactive_mode()
    else:
        main()