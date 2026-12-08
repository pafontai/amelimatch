# AmeliMatch

AmeliMatch rapproche automatiquement les **décomptes de remboursement ameli.fr** (régime obligatoire) et les **décomptes de la complémentaire Vivinter** afin d'identifier les **frais de santé non remboursés par la complémentaire**, avec conservation de l'historique mois par mois.

## Fonctionnalités

- **Connexion autonome** aux portails ameli.fr et Vivinter (Playwright, navigateur Chromium) avec export PDF des décomptes du mois choisi.
- **Mode « autonome + relais »** : les identifiants sont saisis automatiquement ; en cas de CAPTCHA ou de validation d'appareil, le navigateur (mode visible) reste ouvert le temps d'une action manuelle ponctuelle, puis l'exécution reprend.
- **Extraction des lignes de remboursement** depuis les PDF (date de soins, bénéficiaire, acte, montant payé, base, versements).
- **Rapprochement ameli ↔ Vivinter** en trois passes : clé exacte (bénéficiaire + date + acte), puis date + montant facturé, puis date + libellé commun. Les lignes payées par la Sécu sans ligne Vivinter associée sont marquées **non remboursées par la complémentaire**.
- **Historique mensuel persistant** (SQLite) : décomptes téléchargés, lignes, statuts de rapprochement, journal des exécutions.
- **Tableau de bord web** : frais non couverts, historique par mois, détail ligne à ligne, déclenchement manuel.
- **Planificateur mensuel** autonome (jour configurable).

## Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
cp .env.example .env   # puis renseignez vos identifiants
```

Variables d'environnement (voir `.env.example`) :

| Variable | Rôle |
|---|---|
| `AMELI_USERNAME` / `AMELI_PASSWORD` | compte ameli.fr (NIR + mot de passe) |
| `VIVINTER_USERNAME` / `VIVINTER_PASSWORD` | espace adhérent Vivinter |
| `VIVINTER_LOGIN_URL` | URL de connexion Vivinter si différente du défaut |
| `SECRET_KEY` | clé de chiffrement des identifiants (`python -m amelimatch.crypto generate-key`) |
| `RUN_DAY` | jour du mois où l'export est déclenché |
| `HEADED` | `true` pour permettre le relais manuel (recommandé hors Docker) |
| `RELAY_TIMEOUT` | délai laissé à l'utilisateur pour une étape CAPTCHA/2FA |

## Utilisation

```bash
# Export + rapprochement d'un mois
amelimatch run --period 2024-03

# Application web (http://127.0.0.1:8000)
amelimatch serve

# Exécution mensuelle autonome (le RUN_DAY de chaque mois à 06:00)
amelimatch schedule
```

## Déploiement Docker (sans installation locale)

L'image intègre Chromium/Playwright : rien à installer sur le poste.

```bash
cp .env.example .env   # renseignez vos identifiants
docker compose up -d --build
```

- **Dashboard** : http://127.0.0.1:8000 (service `web`, redémarrage automatique)
- **Planificateur mensuel** : service `scheduler` (export autonome le `RUN_DAY` à 06:00)
- **Historique persistant** : volumes Docker `amelimatch-data` (base SQLite) et `amelimatch-downloads` (PDF)

Export/rapprochement ponctuel dans le même conteneur de données :

```bash
docker compose run --rm scheduler python -m amelimatch.cli run --period 2024-03
```

> Dans le conteneur le navigateur est headless (`HEADED=false`) : le relais manuel
> CAPTCHA/2FA n'y est pas possible. Pour une première connexion soumise à CAPTCHA,
> lancez l'export depuis le poste (mode headed) une fois, puis laissez Docker opérer ;
> ou montez l'affichage du poste dans le conteneur (X11/Wayland).

## Avertissements

- Les sélecteurs CSS des connecteurs (`amelimatch/connectors/ameli.py`, `amelimatch/connectors/vivinter.py`) sont centralisés en tête de fichier : les portails évoluent, un ajustement ponctuel peut être nécessaire.
- L'automatisation de la connexion à un portail tiers doit rester conforme à ses conditions d'utilisation ; l'application n'utilise que vos propres identifiants, localement, et ne transmet aucune donnée à un tiers.
- Les identifiants ne quittent jamais la machine (`.env` local, non versionné).

## Développement

```bash
pip install -e ".[dev]"
pytest
```

## Architecture

```
amelimatch/
  config.py               # .env et réglages
  crypto.py               # chiffrement Fernet des identifiants
  models.py               # lignes de décompte, statuts de rapprochement
  db.py                   # SQLite : statements, line_items, runs
  connectors/
    base.py               # contexte Playwright, relais manuel
    ameli.py              # connexion + export PDF ameli.fr
    vivinter.py            # connexion + export PDF Vivinter
  parsing/                # extraction PDF -> lignes de remboursement
  matcher.py              # rapprochement ameli <-> vivinter
  pipeline.py             # orchestration mensuelle complète
  scheduler.py            # planificateur cron mensuel
  web.py + templates/     # dashboard FastAPI
  cli.py                  # amelimatch run / serve / schedule
```
