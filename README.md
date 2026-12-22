<img src="icone.png" width="96" alt="">

# L Editor

Petite app **Mac et Windows** pour voir et modifier, sous forme de tableau, les sauvegardes (`.cdb`) de Pro Cycling Manager, ca marche avec toutes les versions de PCM que j'ai : 21,23,24,25.

## Fonctionnalités

- Tous les coureurs dans un tableau : nom, équipe, pays, type, année de naissance et 14 stats
- Saisie directe des chiffres au clavier, sans jauge
- Recherche, filtre par équipe et tri par colonne
- Modification groupée des lignes affichées (ex. : +2 en montagne pour toute une équipe)
- Plafond d'une stat relevé automatiquement si la nouvelle valeur le dépasse (option)
- Accès aux autres tables du jeu (équipes, contrats…)
- Tout se passe sur l'ordinateur : l'app n'envoie rien sur Internet

## Installation sur Windows

**Avec le `.exe` (sans Python).** Il est fabriqué automatiquement par GitHub : onglet **Actions**, dernière exécution de « Version Windows », puis `L-Editor-Windows` en bas de la page (il faut être connecté à GitHub). Le `.exe` n'est pas signé, donc Windows peut afficher un avertissement au premier lancement.

**Avec Python.** Installer Python 3.9 ou plus récent depuis [python.org](https://www.python.org/downloads/), télécharger ce dépôt, puis double-cliquer sur `windows/L Editor.pyw`.

Pour fabriquer le `.exe` soi-même : lancer `windows/build_exe.bat`.

L'app s'ouvre dans une fenêtre Edge ou Chrome sans onglets, ou à défaut dans le navigateur. Elle s'arrête quelques secondes après la fermeture de la fenêtre.

## Installation sur Mac

Il faut Python 3.9 ou plus récent (Anaconda, Homebrew ou python.org). Xcode n'est pas nécessaire. Dans le Terminal, depuis le dossier du projet :

```bash
bash mac/build_app.sh
```

L'app est créée dans `dist/L Editor.app` ; il reste à la glisser dans Applications.

## Utilisation

1. Fermer la partie dans le jeu.
2. Vérifier le dossier de sauvegardes. L'app propose celui de PCM si elle le trouve :
   - Windows : `%APPDATA%\Pro Cycling Manager 2025\Cloud\<identifiant Steam>`
   - Mac avec CrossOver : le même dossier, à l'intérieur de la bouteille
3. Choisir une sauvegarde, cliquer sur **Ouvrir**, modifier, puis **Enregistrer le .cdb**.

## Ce que fait l'enregistrement

- Le `.cdb` est remplacé dans le même dossier.
- Les fichiers `.cdi` et `.bkp` du même nom sont supprimés, pour que le jeu les recrée.
- L'original est copié avant chaque enregistrement dans :
  - Windows : `%APPDATA%\L Editor\backups`
  - Mac : `~/Library/Application Support/PCMEditor/backups`

Tant qu'on n'enregistre pas, aucun fichier de sauvegarde n'est modifié ni supprimé, **DONC vous pouvez naviguer dans les stats sans les modifier**.

## Contenu du dépôt

| Dossier | Rôle |
|---|---|
| `src/` | Le code commun : lecture des `.cdb`, serveur local, interface |
| `mac/` | Fenêtre native et fabrication de l'app Mac |
| `windows/` | Lanceur et fabrication du `.exe` |
| `tests/` | Test complet sur une fausse sauvegarde (`python tests/test_app.py`) |
| `.github/` | Test et fabrication automatiques de la version Windows |

## Remerciements

Le format `.cdb` a été compris grâce à la [documentation de pcmdbedit](https://github.com/agfor/pcmdbedit/blob/HEAD/CDB_FORMAT.md) d'Adam Forsyth (licence MIT). L Editor a son propre code.

## Avertissement

Projet non officiel, sans lien avec l'éditeur du jeu. Essayez d'abord sur une partie dont la perte ne serait pas grave.
