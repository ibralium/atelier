# Sécurité / Security

## Signaler une faille

Ne la décris pas dans une « Issue » publique. Utilise l'onglet **Security**, puis **Report a vulnerability** : seul l'auteur la lit. Dis ce qui se passe, comment le refaire, et ta version d'Atelier. C'est un projet personnel : je réponds dès que je peux, sans délai garanti.

*Please do not open a public issue: use **Security › Report a vulnerability**.*

Seule la dernière version reçoit des corrections.

## Ce qui protège

- **Serveur local** : l'app écoute seulement sur `127.0.0.1`, avec une clé tirée au hasard à chaque lancement. Les autres sites et les autres PC sont refusés.
- **Scripts FreeCAD et Blender** : enfermés (flatpak ou bubblewrap), sans Internet, avec accès au projet ouvert seulement.
- **Projet reçu** : ses programmes sont bloqués et l'agent n'y travaille pas tant que tu ne cliques pas « Je fais confiance ». Les archives piégées (chemins interdits, liens, bombes) sont refusées.
- **Agent** : il ne peut lancer que la commande d'Atelier et écrire que dans certains dossiers du projet. Pour Codex et Gemini, cette limite dépend de leurs propres protections.
- **Calculs lourds** : mémoire limitée.

## Ce qui ne protège pas

- Les programmes de l'onglet Code tournent avec tous tes droits. Lis-les avant de les lancer, surtout dans un projet reçu.
- Un agent peut se tromper, ou suivre une consigne cachée dans un fichier. Vérifie ce qu'il fait.
- `SHA256SUMS` montre qu'un fichier est intact, pas qui l'a fabriqué. Les fichiers ne sont pas signés : télécharge-les seulement depuis ce dépôt.
- Installer un agent lance la commande officielle de son éditeur. Elle est affichée avant.
