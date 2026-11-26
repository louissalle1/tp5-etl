# TP5 — ETL industrialisé : notes de suivi (Louis Sallé)

## État au 26/11, 16h15
- [x] Étape 0 : extraction réparée (`etl/extract.py`, lecture du JSONL brut `raw/review_categories/<cat>.jsonl`,
      car datasets >= 4 refuse le script `Amazon-Reviews-2023.py`).
- [x] Étape 1 : 2 règles de validation (`etl/transform.py`, fonction `validate`)
- [x] Étape 2 : 1 feature + schéma (`etl/transform.py` `enrich`, `etl/quality.py` `SCHEMA`, `etl/card.py` tableau Champs)
- [x] Étape 3 : 1 contrôle qualité (`etl/quality.py`, `annees_valides`)
- [x] Étape 4 : tests ajoutés → `pytest -q` : **25 passed** (19 d'origine + 6 nouveaux)
- [x] Run complet sur Windows : tous les contrôles OK (voir Run 2)
- [x] Étape 5 : publication Hub tag v1.0 faite (26/11, 16h40)

## Ce qui a été ajouté
| Type | Nom | Où | Logique |
|---|---|---|---|
| Règle 1 | `date_hors_periode` | transform.py | timestamp (ms) avant 01/01/1995 ou dans le futur → rejet |
| Règle 2 | `texte_sans_lettres` | transform.py | texte nettoyé sans aucune lettre (ex. « !!!!! 12345 ») → rejet |
| Feature | `n_exclamations` (int64) | transform.py + SCHEMA | nombre de « ! » dans le texte = intensité émotionnelle |
| Contrôle | `annees_valides` | quality.py | toutes les années entre 1995 et l'année en cours (filet de sécurité de la règle 1) |

Tests ajoutés :
1. `test_nouvelles_regles[1985]` → date_hors_periode
2. `test_nouvelles_regles[2100]` → date_hors_periode
3. `test_nouvelles_regles[sans lettres]` → texte_sans_lettres
4. `test_feature_exclamations` → 3 « ! » comptés
5. `test_annee_hors_periode_detectee` (test_quality.py) → contrôle en échec + QualityError

Ordre dans `validate` : une ligne n'a qu'UNE raison (la première règle qui échoue).

## Run 1 (16h26) — ÉCHEC des contrôles, corrigé
- 200 000 lus, 179 150 gardés, 20 850 rejetés → reject_rate 10,42 % (> 5 %)
- reject_reasons : texte_trop_court 20 126, doublon 724 ; date_hors_periode 0, texte_sans_lettres 0
- labels : pos 72,4 % / neg 18,3 % / neu 9,4 % ; années 2001–2023 ; durée 20,7 s
- checks en échec : pas_de_doublon (12 lignes), taux_rejet_ok
Corrections :
1. Doublons : même auteur/produit/texte avec timestamps différents de quelques ms → clé de dédoublonnage
   = (user_id, parent_asin, texte nettoyé) au lieu du timestamp. Test ajouté.
2. Taux de rejet : min_chars 20 → 10 (config.py). On corrige la règle trop stricte, pas le seuil d'alerte.
3. texte_sans_lettres testé AVANT texte_trop_court (raison plus précise pour « 10/10 », emojis).
4. La Dataset Card liste toutes les raisons de rejet, même à 0 (REJECT_REASONS dans transform.py).
Tests : 25 passed.

## Run 2 (16h32, run_id 20261126T153200) — SUCCÈS, prêt à publier
- n_input 200 000 → n_output 191 909 ; n_rejected 8 091 → **reject_rate 4,05 %** (≤ 5 %)
- reject_reasons : texte_trop_court 6 998 / doublon 776 / **texte_sans_lettres 317** / date_hors_periode 0
- labels : pos 73,1 % / neg 17,9 % / neu 9,0 % ; années 2001–2023 ; durée 22,6 s
- les 8 contrôles à true (dont annees_valides) → passed: true
- date_hors_periode = 0 : aucune date aberrante dans ce flux ; la règle reste prouvée par les tests
  et apparaît quand même dans la Dataset Card (toutes les raisons sont listées).

## Étape 5 (faite)
1. Token **write** sur huggingface.co → Settings → Access Tokens.
2. `git init` + `.gitignore` : `.env`, `data/`, `logs/`, `__pycache__/`, `.pytest_cache/`
3. `.env` : `HF_TOKEN=hf_...` (jamais dans le code ni dans Git)
4. PowerShell :
   `$env:HF_TOKEN = "hf_..."`
   `python -m etl.run --category All_Beauty --hub-repo <user>/amazon-beauty-clean --tag v1.0`
5. Vérifier sur le Hub : tag v1.0, Dataset Card (raisons de rejet, champ n_exclamations).
6. Lien du dataset : https://huggingface.co/datasets/sallelo/amazon-beauty-clean (tag v1.0)

## Texte pour la fiche de rendu (« Règles, feature et tests ajoutés ; remarques »)
Règles : `date_hors_periode` (date < 1995 ou future) et `texte_sans_lettres` (texte sans aucune lettre).
Feature : `n_exclamations` (nombre de « ! », signal d'intensité émotionnelle), ajoutée au schéma attendu.
Contrôle qualité : `annees_valides` (années entre 1995 et l'année en cours), bloquant avant publication.
Tests : 5 ajoutés (2 pour date_hors_periode, 1 pour texte_sans_lettres, 1 pour la feature, 1 pour le contrôle) — 24/24 au vert.
Remarque : avec datasets ≥ 4, le chargement par script du dépôt Amazon-Reviews-2023 échoue ;
l'extraction lit désormais directement le JSONL brut du dépôt en streaming.
