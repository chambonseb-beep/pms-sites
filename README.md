# PMS Sites

App web (iPhone et Android, à ajouter à l'écran d'accueil) qui affiche tous les sites EMS / PMS : vue par site et totaux.

- Lecture seule : elle lit `<adresse du site>/api/public` de chaque EMS (version 1.56 ou plus récente).
- Aucune adresse de site ni mot de passe dans ce dépôt : la liste des sites reste dans le téléphone.

`maj/` : mises à jour de l'EMS (depuis la 1.58). `derniere.json` = manifeste signé, `ems-X.Y.bin` = fichier chiffré et signé.
Sans la clé (jamais dans ce dépôt), ils ne sont ni lisibles ni falsifiables.
