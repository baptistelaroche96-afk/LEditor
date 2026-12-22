<img src="icone.png" width="96" alt="">

# L Editor

Petite app **Mac et Windows** pour voir et modifier, sous forme de tableau, les sauvegardes (`.cdb`) de Pro Cycling Manager 2025.

## Fonctionnalités

- Tous les coureurs dans un tableau : nom, équipe, pays, type, année de naissance et 14 stats
- Saisie directe des chiffres au clavier, sans jauge
- Recherche, filtre par équipe et tri par colonne
- Modification groupée des lignes affichées (ex. : +2 en montagne pour toute une équipe)
- Plafond d'une stat relevé automatiquement si la nouvelle valeur le dépasse (option)
- Accès aux autres tables du jeu (équipes, contrats…)
- Tout se passe sur l'ordinateur : l'app n'envoie rien sur Internet

## Installation

Les fichiers `.zip` sont dans les [Releases](../../releases). Il n'y a rien d'autre à installer, ni Python ni Anaconda.

### Mac

Il faut un Mac avec puce Apple (M1 ou plus récent) et macOS 12.1 minimum.

1. Télécharger `L-Editor-Mac.zip`.
2. Double-cliquer sur le `.zip` pour le décompresser.
3. Glisser **L Editor** dans le dossier **Applications**.
4. Ouvrir L Editor. Au premier lancement, macOS le bloque car l'app n'est pas signée par un développeur Apple : fermer le message.
5. Aller dans **Réglages Système > Confidentialité et sécurité**, descendre jusqu'au message sur L Editor, puis cliquer sur **Ouvrir quand même** et confirmer.

L'étape 5 n'est à faire qu'une fois.

### Windows

1. Télécharger `L-Editor-Windows.zip`.
2. Faire un clic droit sur le `.zip`, puis **Extraire tout**.
3. Double-cliquer sur **L Editor.exe**.
4. Si Windows affiche un avertissement (le `.exe` n'est pas signé), cliquer sur **Informations complémentaires**, puis sur **Exécuter quand même**.

L'app s'ouvre dans une fenêtre Edge ou Chrome sans onglets, ou à défaut dans le navigateur. Elle s'arrête quelques secondes après la fermeture de la fenêtre.

### Mettre à jour

Fermer L Editor, puis remplacer l'ancienne app par la nouvelle. Les réglages et les copies de sauvegarde sont conservés.

### Depuis le code source

- **Mac** : `bash mac/build_app.sh` crée l'app et son `.zip` dans `dist/` (Anaconda ou Miniconda nécessaire).
- **Windows** : `windows/build_exe.bat` crée le `.exe` dans `dist/` (Python 3.9 ou plus récent nécessaire). On peut aussi lancer l'app sans la fabriquer, en double-cliquant sur `windows/L Editor.pyw`.
- GitHub fabrique aussi `L-Editor-Windows.zip` à chaque mise à jour du code : onglet **Actions**, dernière exécution de « Version Windows », en bas de la page.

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
  - Windows : `%APPDATA%\L Editor\backups`       **JE CONSEILLE DE VERIFIER LES CHEMINS SUR WINDOWS**
  - Mac : `~/Library/Application Support/PCMEditor/backups`

Tant qu'on n'enregistre pas, aucun fichier de sauvegarde n'est modifié ni supprimé.

## Contenu du dépôt

| Dossier | Rôle |
|---|---|
| `src/` | Le code commun : lecture des `.cdb`, serveur local, interface |
| `mac/` | Fenêtre native et fabrication de l'app Mac |
| `windows/` | Lanceur et fabrication du `.exe` |
| `tests/` | Test complet sur une fausse sauvegarde (`python tests/test_app.py`) |
| `.github/` | Test et fabrication automatiques de la version Windows |

## Remerciements

Le format `.cdb` a été compris grâce à la [documentation de pcmdbedit](https://github.com/agfor/pcmdbedit/blob/HEAD/CDB_FORMAT.md) d'Adam Forsyth (licence MIT). L Editor a son propre code. L'app Mac embarque Python et zlib, dont les licences sont dans `mac/LICENCES-python.txt`.

## Avertissement

Projet non officiel, sans lien avec l'éditeur du jeu. Essayez d'abord sur une partie dont la perte ne serait pas grave.
