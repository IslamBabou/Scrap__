"""
Requêtes MongoDB pour analyser les données scrapées
"""

from pymongo import MongoClient
import pandas as pd
from datetime import datetime

class AnalyseurProduits:
    def __init__(self, mongo_uri="mongodb://localhost:27017/", db_name="amazon_db"):
        """Connexion à la base de données"""
        self.client = MongoClient(mongo_uri)
        self.db = self.client[db_name]
        self.collection = self.db['produits']
        print(f"✓ Connexion établie à {db_name}")
    
    def afficher_resultat(self, titre, resultat):
        """Afficher proprement les résultats"""
        print("\n" + "="*70)
        print(f"📊 {titre}")
        print("="*70)
        
        if isinstance(resultat, list):
            for i, item in enumerate(resultat, 1):
                print(f"\n{i}. {item}")
        else:
            print(f"\n{resultat}")
        print("-"*70)
    
    # ============= REQUÊTE 1: Produits > 50€ =============
    def produits_prix_superieur(self, seuil=50):
        """Trouver tous les produits dont le prix est supérieur à un seuil"""
        query = {"prix": {"$gt": seuil}}
        projection = {"nom": 1, "prix": 1, "categorie": 1, "note": 1, "_id": 0}
        
        resultats = list(self.collection.find(query, projection).sort("prix", -1))
        
        self.afficher_resultat(
            f"Produits avec prix > {seuil}€",
            [f"{p['nom'][:50]}... - {p['prix']}€ - {p['categorie']}" for p in resultats]
        )
        
        return resultats
    
    # ============= REQUÊTE 2: Comptage par catégorie =============
    def compter_par_categorie(self):
        """Compter le nombre de produits par catégorie"""
        pipeline = [
            {"$group": {
                "_id": "$categorie",
                "nombre_produits": {"$sum": 1},
                "prix_moyen": {"$avg": "$prix"},
                "note_moyenne": {"$avg": "$note"}
            }},
            {"$sort": {"nombre_produits": -1}}
        ]
        
        resultats = list(self.collection.aggregate(pipeline))
        
        affichage = []
        for r in resultats:
            cat = r['_id']
            nb = r['nombre_produits']
            prix_moy = round(r['prix_moyen'], 2) if r['prix_moyen'] else 'N/A'
            note_moy = round(r['note_moyenne'], 2) if r['note_moyenne'] else 'N/A'
            affichage.append(
                f"{cat}: {nb} produits | Prix moyen: {prix_moy}€ | Note: {note_moy}/5"
            )
        
        self.afficher_resultat("Statistiques par catégorie", affichage)
        return resultats
    
    # ============= REQUÊTE 3: Top produits par note =============
    def top_produits_notes(self, limite=10):
        """Trouver les produits les mieux notés"""
        query = {"note": {"$ne": None}}
        projection = {"nom": 1, "prix": 1, "note": 1, "nombre_avis": 1, "categorie": 1, "_id": 0}
        
        resultats = list(self.collection.find(query, projection)
                        .sort([("note", -1), ("nombre_avis", -1)])
                        .limit(limite))
        
        affichage = []
        for p in resultats:
            affichage.append(
                f"{p['nom'][:50]}... | Note: {p['note']}/5 "
                f"({p['nombre_avis']} avis) | Prix: {p['prix']}€"
            )
        
        self.afficher_resultat(f"Top {limite} produits les mieux notés", affichage)
        return resultats
    
    # ============= REQUÊTE 4: Fourchette de prix =============
    def produits_fourchette_prix(self, prix_min, prix_max):
        """Produits dans une fourchette de prix"""
        query = {"prix": {"$gte": prix_min, "$lte": prix_max}}
        projection = {"nom": 1, "prix": 1, "categorie": 1, "_id": 0}
        
        resultats = list(self.collection.find(query, projection).sort("prix", 1))
        
        affichage = [f"{p['nom'][:50]}... - {p['prix']}€ ({p['categorie']})" for p in resultats]
        
        self.afficher_resultat(
            f"Produits entre {prix_min}€ et {prix_max}€",
            affichage
        )
        
        return resultats
    
    # ============= REQUÊTE 5: Recherche par mot-clé =============
    def rechercher_par_nom(self, mot_cle):
        """Rechercher des produits par mot-clé dans le nom"""
        query = {"nom": {"$regex": mot_cle, "$options": "i"}}
        projection = {"nom": 1, "prix": 1, "note": 1, "categorie": 1, "_id": 0}
        
        resultats = list(self.collection.find(query, projection))
        
        affichage = [
            f"{p['nom'][:60]}... | {p['prix']}€ | Note: {p.get('note', 'N/A')}"
            for p in resultats
        ]
        
        self.afficher_resultat(
            f"Recherche: '{mot_cle}' ({len(resultats)} résultats)",
            affichage
        )
        
        return resultats
    
    # ============= REQUÊTE 6: Produits sans avis =============
    def produits_sans_avis(self):
        """Produits sans avis ou avec peu d'avis"""
        query = {"$or": [{"nombre_avis": 0}, {"nombre_avis": None}]}
        projection = {"nom": 1, "prix": 1, "categorie": 1, "_id": 0}
        
        resultats = list(self.collection.find(query, projection))
        
        self.afficher_resultat(
            f"Produits sans avis ({len(resultats)} produits)",
            [f"{p['nom'][:60]}... - {p['prix']}€" for p in resultats]
        )
        
        return resultats
    
    # ============= REQUÊTE 7: Statistiques globales =============
    def statistiques_globales(self):
        """Calculer des statistiques globales"""
        pipeline = [
            {"$group": {
                "_id": None,
                "total_produits": {"$sum": 1},
                "prix_moyen": {"$avg": "$prix"},
                "prix_min": {"$min": "$prix"},
                "prix_max": {"$max": "$prix"},
                "note_moyenne": {"$avg": "$note"},
                "total_avis": {"$sum": "$nombre_avis"}
            }}
        ]
        
        resultat = list(self.collection.aggregate(pipeline))
        
        if resultat:
            stats = resultat[0]
            affichage = [
                f"Total produits: {stats['total_produits']}",
                f"Prix moyen: {round(stats['prix_moyen'], 2) if stats['prix_moyen'] else 'N/A'}€",
                f"Prix minimum: {stats['prix_min']}€",
                f"Prix maximum: {stats['prix_max']}€",
                f"Note moyenne: {round(stats['note_moyenne'], 2) if stats['note_moyenne'] else 'N/A'}/5",
                f"Total avis: {stats['total_avis']}"
            ]
            
            self.afficher_resultat("Statistiques globales", affichage)
            return stats
    
    # ============= REQUÊTE 8: Meilleurs rapports qualité/prix =============
    def meilleur_rapport_qualite_prix(self, limite=10):
        """Produits avec le meilleur rapport qualité/prix (note/prix)"""
        pipeline = [
            {"$match": {"note": {"$ne": None}, "prix": {"$gt": 0}}},
            {"$addFields": {
                "rapport_qualite_prix": {"$divide": ["$note", "$prix"]}
            }},
            {"$sort": {"rapport_qualite_prix": -1}},
            {"$limit": limite},
            {"$project": {
                "nom": 1,
                "prix": 1,
                "note": 1,
                "rapport_qualite_prix": 1,
                "_id": 0
            }}
        ]
        
        resultats = list(self.collection.aggregate(pipeline))
        
        affichage = [
            f"{p['nom'][:50]}... | Prix: {p['prix']}€ | Note: {p['note']}/5 | "
            f"Ratio: {round(p['rapport_qualite_prix'], 3)}"
            for p in resultats
        ]
        
        self.afficher_resultat(
            f"Top {limite} meilleurs rapports qualité/prix",
            affichage
        )
        
        return resultats
    
    # ============= REQUÊTE 9: Exporter vers CSV =============
    def exporter_vers_csv(self, filename="produits_amazon.csv"):
        """Exporter tous les produits vers un fichier CSV"""
        projection = {
            "nom": 1, "prix": 1, "note": 1, "nombre_avis": 1,
            "categorie": 1, "asin": 1, "_id": 0
        }
        
        produits = list(self.collection.find({}, projection))
        
        if produits:
            df = pd.DataFrame(produits)
            df.to_csv(filename, index=False, encoding='utf-8')
            print(f"\n✓ {len(produits)} produits exportés vers '{filename}'")
            return filename
        else:
            print("\n⚠ Aucun produit à exporter")
    
    def fermer_connexion(self):
        """Fermer la connexion"""
        self.client.close()
        print("\n✓ Connexion fermée")


# ============= EXEMPLE D'UTILISATION =============
if __name__ == "__main__":
    # Initialisation
    analyseur = AnalyseurProduits()
    
    print("\n" + "="*70)
    print("🔍 ANALYSE DES DONNÉES AMAZON - MONGODB")
    print("="*70)
    
    # Exécuter toutes les requêtes
    print("\n1️⃣  REQUÊTE 1: Produits > 50€")
    analyseur.produits_prix_superieur(50)
    
    print("\n2️⃣  REQUÊTE 2: Comptage par catégorie")
    analyseur.compter_par_categorie()
    
    print("\n3️⃣  REQUÊTE 3: Top 10 produits les mieux notés")
    analyseur.top_produits_notes(10)
    
    print("\n4️⃣  REQUÊTE 4: Produits entre 20€ et 50€")
    analyseur.produits_fourchette_prix(20, 50)
    
    print("\n5️⃣  REQUÊTE 5: Recherche 'gaming'")
    analyseur.rechercher_par_nom("gaming")
    
    print("\n6️⃣  REQUÊTE 6: Produits sans avis")
    analyseur.produits_sans_avis()
    
    print("\n7️⃣  REQUÊTE 7: Statistiques globales")
    analyseur.statistiques_globales()
    
    print("\n8️⃣  REQUÊTE 8: Meilleur rapport qualité/prix")
    analyseur.meilleur_rapport_qualite_prix(10)
    
    print("\n9️⃣  REQUÊTE 9: Export CSV")
    analyseur.exporter_vers_csv()
    
    # Fermer connexion
    analyseur.fermer_connexion()
    
    print("\n✅ Analyse terminée!")