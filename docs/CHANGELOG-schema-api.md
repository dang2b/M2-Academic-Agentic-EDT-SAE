# Changelog du schéma de données et du contrat d'API

Toute modification du schéma (modèles et migrations Alembic) ou du contrat d'API passe par une ligne ici. Sert à tracer la coopération (métrique M10 : délai de validation, taux d'acceptation).

- **Statut** : `proposé`, `accepté`, `refusé`
- **Portée** : `groupe 3` (notre fork uniquement), `projet B` (avec le groupe 2), `commun` (les 4 groupes)
- **Délai** : jours entre la proposition et la décision

| Date proposition | Proposé par | Portée | Type | Changement | Raison | Validé par | Date décision | Statut |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 2026-11-05 | Thomas | groupe 3 | schéma | `db/init.sql` remplacé par des modèles SQLAlchemy et des migrations Alembic (`0001` schéma, `0002` rôles et types de séance). Schéma identique (`pg_dump` comparé). Le compte admin de démo passe dans `backend/seed.py`, en local seulement | Faire évoluer le schéma sans recréer la base, et ne pas créer d'admin `admin1234` en production | Daniel | 2026-11-13 | accepté |
| 2026-11-05 | Thomas | groupe 3 | API | `GET /roles` accepte `limit` (1 à 200, défaut 50) et `offset` (défaut 0). Réponse inchangée | Convention de pagination des routes de liste | Daniel | 2026-11-13 | accepté |
| 2026-12-04 | Clément | commun | API | Authentification : `POST /auth/login`, `/auth/refresh` (refresh à usage unique), `/auth/logout`. JWT HS256, access 30 min, refresh 7 jours, rôles vérifiés à chaque requête. Révocation des tokens en mémoire (perdue au redémarrage, un seul worker). Variable `JWT_SECRET` obligatoire (32 caractères au moins) | MVP : authentification JWT et rôles |  |  | proposé |
| 2026-12-04 | Clément | commun | API | `GET /roles` exige désormais un token (401 sinon) | Chaque route vérifie le JWT |  |  | proposé |
| 2026-12-04 | Clément | commun | API | Routes du socle de `docs/infos.md` : users, années, semestres, filières, matières, volumes, groupes, inscriptions, plus `GET /session-types`. Ajouts tirés du cadrage : `GET /programs?level=`, `children` dans `GET /groups/{id}`, `DELETE /groups/{id}/students/{user_id}`. `GET /groups/{id}/students` est réservé à ADMIN, MANAGER et TEACHER. E-mails enregistrés en minuscules. Listes paginées (`limit` 50 par défaut, 200 au plus) | Couvrir le socle, ne pas exposer les e-mails des étudiants à tous |  |  | proposé |
| 2026-12-04 | Clément | groupe 3 | API | Routes EDT : salles, équipements, indisponibilités, préférences, séances avec détection de conflits (409), créneaux disponibles (heures lues dans `APP_TIMEZONE`, Europe/Paris par défaut), notes personnelles, export iCal, notifications, historique d'audit. La note, la notification ou la disponibilité d'autrui répond 404. Dates sans fuseau refusées | Couvrir le cahier des charges du groupe 3 |  |  | proposé |
| 2026-12-04 | Clément | projet B | API | `POST /schedules/generate` : contrat (`greedy`, `dsatur`, `simulated_annealing`) validé, répond `501` tant qu'aucun algorithme n'est branché sur la base | Fixer le contrat avant de brancher `scheduling/` |  |  | proposé |

## Écarts connus à arbitrer

Écarts entre le schéma (`backend/models/`) et le plan du groupe 3, à passer en ligne `proposé` ci-dessus quand on les traite :
- `calendar_syncs` : le plan prévoit `external_calendar_id` et `sync_token`.
- `semesters` : le plan n'a pas de dates.
- `audit_logs` : absent du plan.
