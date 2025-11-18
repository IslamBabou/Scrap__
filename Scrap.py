"""
Projet: Web Scraping Amazon et Stockage MongoDB
Description: Scraper des produits Amazon, nettoyer les données et les stocker dans MongoDB
"""

import requests
from bs4 import BeautifulSoup
import pymongo
from pymongo import MongoClient
import re
from datetime import datetime
import time
import random

class AmazonScraper:
    def __init__(self, mongo_uri="mongodb://localhost:27017/", db_name="amazon_db"):
        """Initialisation du scraper et connexion MongoDB"""

        # Connexion MongoDB
        self.client = MongoClient(mongo_uri)
        self.db = self.client[db_name]
        self.collection = self.db['produits']

        # Rotation User Agents
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/109.0",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
        ]

        # Headers de base (User-Agent mis à jour à chaque requête)
        self.headers = {
            "User-Agent": random.choice(self.user_agents),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://www.google.com/",
            "Connection": "keep-alive",
            "DNT": "1",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        }


        print(f"✓ Connexion à MongoDB établie: {db_name}")

    def nettoyer_prix(self, prix_text):
        """Nettoyer et extraire le prix"""
        if not prix_text:
            return None
        prix = re.findall(r'\d+[.,]?\d*', prix_text.replace(',', '.'))
        return float(prix[0]) if prix else None

    def nettoyer_note(self, note_text):
        """Extraire la note numérique"""
        if not note_text:
            return None
        note = re.findall(r'\d+[.,]?\d*', note_text.replace(',', '.'))
        return float(note[0]) if note else None

    def nettoyer_texte(self, text):
        """Nettoyer le texte (espaces, caractères spéciaux)"""
        if not text:
            return ""
        return ' '.join(text.split()).strip()

    def scraper_page_recherche(self, url, max_retries=4):
        """Scraper une page Amazon avec rotation User-Agent et retry"""

        for attempt in range(1, max_retries + 1):
            try:
                # Delay réaliste entre 1.5 et 4 secondes
                time.sleep(random.uniform(1.5, 4.0))

                # Rotate user agent
                self.headers["User-Agent"] = random.choice(self.user_agents)

                response = requests.get(url, headers=self.headers, timeout=10)
                response.raise_for_status()

                soup = BeautifulSoup(response.content, 'html.parser')
                produits = []

                items = soup.find_all('div', {'data-component-type': 's-search-result'})

                for item in items:
                    try:
                        produit = self.extraire_infos_produit(item)
                        if produit:
                            produits.append(produit)
                    except Exception as e:
                        print(f"⚠ Erreur extraction produit: {e}")
                        continue

                return produits

            except Exception as e:
                print(f"⚠ Erreur tentative {attempt}/{max_retries}: {e}")
                time.sleep(random.uniform(2, 6))

        print("✗ Échec: Impossible de scraper la page après plusieurs tentatives.")
        return []

    def extraire_infos_produit(self, item):
        """Extraire les informations d'un produit"""
        produit = {}

        # Nom du produit
        titre = item.select_one("h2 span")
        nom = titre.get_text(strip=True) if titre else "non disponible"



        if titre:
            produit['nom'] = self.nettoyer_texte(titre.get_text())
        else:
            produit['nom'] = "Non disponible"


        # Prix
        prix_entier = item.find('span', class_='a-price-whole')
        prix_decimal = item.find('span', class_='a-price-fraction')

        if prix_entier:
            prix_text = prix_entier.get_text()
            if prix_decimal:
                prix_text += prix_decimal.get_text()
            produit['prix'] = self.nettoyer_prix(prix_text)
        else:
            produit['prix'] = None

        # Note
        note = item.find('span', class_='a-icon-alt')
        produit['note'] = self.nettoyer_note(note.get_text()) if note else None

        # Nombre d'avis
        avis_tag = item.select_one("a[href*='#customerReviews'] span")
        if avis_tag:
            nb_avis = re.findall(r'\d+', avis_tag.get_text().replace(' ', ''))
            produit['nombre_avis'] = int(nb_avis[0]) if nb_avis else 0
        else:
            produit['nombre_avis'] = 0

        # Lien
        lien = item.find('a', class_='a-link-normal')
        produit['url'] = 'https://amazon.fr' + lien['href'] if lien else None

        # ASIN unique
        produit['asin'] = item.get('data-asin', None)

        # Métadonnées
        produit['date_scraping'] = datetime.now()
        produit['devise'] = 'EUR'

        return produit

    def inserer_produits(self, produits, categorie=None):
        """Insérer les produits dans MongoDB"""

        if not produits:
            print("⚠ Aucun produit à insérer")
            return 0

        for p in produits:
            p['categorie'] = categorie if categorie else "Non catégorisé"

        try:
            result = self.collection.insert_many(produits)
            print(f"✓ {len(result.inserted_ids)} produits insérés dans MongoDB")
            return len(result.inserted_ids)
        except Exception as e:
            print(f"✗ Erreur insertion MongoDB: {e}")
            return 0

    def creer_index(self):
        """Créer des index"""
        self.collection.create_index([("prix", pymongo.ASCENDING)])
        self.collection.create_index([("categorie", pymongo.ASCENDING)])
        self.collection.create_index([("asin", pymongo.ASCENDING)], unique=False)
        print("✓ Index créés sur prix, catégorie et ASIN")

    def nettoyer_doublons(self):
        """Supprimer les doublons basés sur ASIN"""
        pipeline = [
            {"$group": {
                "_id": "$asin",
                "count": {"$sum": 1},
                "docs": {"$push": "$_id"}
            }},
            {"$match": {"count": {"$gt": 1}}}
        ]

        doublons = list(self.collection.aggregate(pipeline))
        total_supprimes = 0

        for doublon in doublons:
            ids_a_supprimer = doublon['docs'][1:]
            self.collection.delete_many({"_id": {"$in": ids_a_supprimer}})
            total_supprimes += len(ids_a_supprimer)

        if total_supprimes > 0:
            print(f"✓ {total_supprimes} doublons supprimés")
        else:
            print("✓ Aucun doublon trouvé")

    def fermer_connexion(self):
        """Fermer la connexion MongoDB"""
        self.client.close()
        print("✓ Connexion MongoDB fermée")


# ============= EXECUTION =============
if __name__ == "__main__":

    scraper = AmazonScraper()

    scraper.creer_index()

    url_laptops = "https://www.amazon.fr/s?k=laptop"
    categorie = "Laptops"

    print("\n" + "="*60)
    print("DÉMARRAGE DU SCRAPING AMAZON - LAPTOPS")
    print("="*60 + "\n")

    produits = scraper.scraper_page_recherche(url_laptops)

    if produits:
        print(f"✓ {len(produits)} produits extraits")
        scraper.inserer_produits(produits, categorie)
    else:
        print("⚠ Aucun produit trouvé")

    print("\n--- NETTOYAGE DES DOUBLONS ---")
    scraper.nettoyer_doublons()

    total = scraper.collection.count_documents({})
    print(f"✓ Total produits dans la base: {total}")

    scraper.fermer_connexion()

    print("\n✓ Scraping terminé avec succès!")
