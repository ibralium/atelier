# Atelier

Dessiner une idée, la construire en 3D, la programmer, la filmer et la monter, avec un agent qui travaille à côté de toi. Une application pour Linux, créée par **Ibralium**.

*[English below](#english)*

![Montage vidéo : la timeline et une question épinglée](images/montage.png)

## Ce qu'on peut faire

- **Croquis** : dessin coté avec contraintes, textes, photos à décalquer.
- **Pièces 3D** avec FreeCAD, plans techniques, contrôle avant impression, préparation pour Bambu Studio.
- **Électronique** : schéma, carte KiCad, simulation de programmes Arduino.
- **Code, sites web, découpe laser, affiches, meubles.**
- **Scènes et petits films** avec Blender, **montage vidéo** avec Kdenlive.
- L'agent pose ses questions d'abord, à l'endroit concerné. Tu commentes directement sur le dessin, la pièce ou la timeline.

![Une question épinglée sur une pièce 3D](images/piece.png)

## Installer

Il faut Linux et Python 3.12 ou plus récent.

1. Télécharge `Atelier-6.0.run` et `SHA256SUMS` dans les [versions](../../releases/latest).
2. Vérifie le fichier, puis installe-le :

```sh
sha256sum -c SHA256SUMS
sh Atelier-6.0.run
```

Rien n'est installé hors de ton dossier personnel et aucun mot de passe n'est demandé. L'app propose ensuite d'installer les logiciels qui manquent (FreeCAD, Blender…). Chacun est facultatif.

Pour l'enlever : clic droit sur Atelier dans le menu, « Désinstaller ». Tes projets restent.

## Les agents

Atelier marche avec Claude, Codex, Gemini ou un modèle local (Ollama). Chaque personne installe l'agent et utilise **son propre compte ou sa propre clé**, selon les conditions de son éditeur. Seul Claude a été essayé pour de vrai jusqu'ici.

## Vie privée et sécurité

- Pas de compte Atelier, pas de publicité, pas de mesure d'audience.
- L'app n'envoie rien à son auteur. Ce que reçoit l'agent est expliqué dans [CONFIDENTIALITE.md](CONFIDENTIALITE.md).
- Les scripts FreeCAD et Blender tournent enfermés, et un projet reçu est bloqué jusqu'à ton accord. Les détails, les limites, et comment signaler une faille : [SECURITY.md](SECURITY.md).

## Limites connues

- Essayée sur un seul PC (Fedora, KDE). Pas de version Windows ou Mac.
- Les programmes de l'onglet Code ne sont pas enfermés.
- En anglais, quelques messages restent en français.

Le reste est dans le [mode d'emploi](application/LISEZMOI.md).

## Droits

Copyright © 2026 Ibralium. **Tous droits réservés.** Le code est visible pour que chacun puisse le vérifier, mais ce n'est pas un logiciel libre : usage personnel et non commercial, sans redistribution ni version modifiée publiée. Voir la [licence](LICENSE) et les [mentions](MENTIONS.md).

Atelier est un projet indépendant. Il n'est ni fait ni approuvé par Anthropic, OpenAI, Google, Ollama, FreeCAD, Blender, KiCad, Bambu Lab ou Kdenlive. Leurs noms appartiennent à leurs propriétaires.

---

## English

Atelier is a Linux app to sketch an idea, build it in 3D, program it, film it and edit the video, with an AI agent working beside you. The interface is available in French and English (Settings › General).

**Install:** Linux and Python 3.12+ are required. Download `Atelier-6.0.run` and `SHA256SUMS` from the [releases](../../releases/latest), run `sha256sum -c SHA256SUMS`, then `sh Atelier-6.0.run`.

**Privacy:** no account, no tracking, nothing sent to the author. The agent you choose receives what it needs from your project, under your own account.

**Licence:** Copyright © 2026 Ibralium, all rights reserved. The source is visible for review, but this is not open source: personal, non-commercial use only, no redistribution. See [LICENSE](LICENSE).
