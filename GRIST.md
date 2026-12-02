# Version Grist

`grist-widget.html` est la même page que `index.html`, mais les données sont stockées dans un document Grist au lieu de Supabase. Elle s'utilise comme **widget personnalisé** dans Grist.

Différences avec la version Supabase :

- plus de jeton dans le lien ni de mot de passe : l'accès est celui du document Grist ;
- la page est en **consultation seule** : bureaux et personnes s'ajoutent et se modifient directement dans les tables Grist, qui gardent l'historique des modifications ;
- la page relit le document toutes les 3 secondes et se met à jour toute seule ;
- les places vides ne sont pas stockées : la page les déduit de la capacité de chaque bureau.

## Tables

Elles doivent exister dans le document : la page ne crée aucune table. Le script de copie depuis Supabase (plus bas) les crée. Les anciens noms anglais `Offices` et `People` sont encore acceptés.

| Table | Colonnes |
|---|---|
| `Bureaux` | `Name` (texte), `Places` (entier), `Keys` « Clés » (entier : clés du bureau, par défaut le nombre de places) |
| `Personnes` | `Office` (référence vers `Bureaux`), `Name`, `Position` (choix : Internship, PhD, PostDoc, E/C, C, ITA, Associed, Invited), `Start`, `End` (dates), `Days` (nombre de jours par semaine), `Keys` « Clés » (entier : clés détenues, 1 par défaut) |

Une date de fin au 1ᵉʳ du mois compte comme le jour du départ (la place est libre ce jour-là).

## Développer en local, sans Grist

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

puis ouvrir :

- http://127.0.0.1:8000/grist-widget.html?mock : simulateur de Grist, données gardées dans le navigateur ;
- `?mock=reset` : efface les modifications et repart de la copie des données.

Le simulateur est dans `mock-grist.js`. Il n'est chargé qu'avec `?mock`. Au premier lancement, il se remplit avec `mock-data.json`, une copie locale des vraies données. Ce fichier n'est pas commité (voir `.gitignore`) car il contient des noms de personnes. Sans ce fichier, le simulateur démarre vide.

## Tester dans Grist

1. Créer un document vide sur https://grist.numerique.gouv.fr.
2. *Ajouter une vue* → widget *Personnalisé* → *URL personnalisée* : `http://127.0.0.1:8000/grist-widget.html` (le serveur local doit tourner ; ne marche que sur ta machine).
3. Dans le panneau du widget, accorder l'accès **« Accès complet au document »**.

## Copier les données de Supabase

```sh
# Aperçu, n'écrit rien
python3 tools/supabase_to_grist.py --token JETON_SUPABASE --dry-run

# Copie (clé API : menu du profil Grist > Paramètres du profil > API)
export GRIST_API_KEY=...
python3 tools/supabase_to_grist.py --token JETON_SUPABASE --doc ID_DU_DOCUMENT
```

L'identifiant du document est dans son URL. Le script refuse de copier si les tables `Bureaux` ou `Personnes` contiennent déjà des lignes, pour éviter les doublons. Les dates sont copiées, les places vides ne le sont pas.

## Mise en service pour l'équipe

L'URL `127.0.0.1` ne marche que sur ta machine. Pour les collègues, le widget doit être servi depuis une adresse accessible :

- coller le contenu de `grist-widget.html` dans le widget *Custom Widget Builder*, s'il est proposé par l'instance (le code est alors stocké dans le document) ;
- ou héberger le fichier sur un serveur interne de l'IPGP, et mettre cette URL dans le widget.
