# Changelog du schéma de données et du contrat d'API

Toute modification du schéma (modèles et migrations Alembic) ou du contrat d'API passe par une ligne ici. Sert à tracer la coopération (métrique M10 : délai de validation, taux d'acceptation).

- **Statut** : `proposé`, `accepté`, `refusé`
- **Portée** : `groupe 3` (notre fork uniquement), `projet B` (avec le groupe 2), `commun` (les 4 groupes)
- **Délai** : jours entre la proposition et la décision

| Date proposition | Proposé par | Portée | Type | Changement | Raison | Validé par | Date décision | Statut |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 2026-11-05 | Thomas | groupe 3 | schéma | `db/init.sql` remplacé par des modèles SQLAlchemy et des migrations Alembic (`0001` schéma, `0002` rôles et types de séance). Schéma identique (`pg_dump` comparé). Le compte admin de démo passe dans `backend/seed.py`, en local seulement | Faire évoluer le schéma sans recréer la base, et ne pas créer d'admin `admin1234` en production | Daniel | 2026-11-13 | accepté |
| 2026-11-05 | Thomas | groupe 3 | API | `GET /roles` accepte `limit` (1 à 200, défaut 50) et `offset` (défaut 0). Réponse inchangée | Convention de pagination des routes de liste | Daniel | 2026-11-13 | accepté |
| 2026-12-05 | Thomas | groupe 3 | schéma | Nouvelle table `calendar_periods` (`academic_year_id`, `period_type` : `PUBLIC_HOLIDAY` ou `BREAK`, `label`, `start_date`, `end_date` incluse), migration `0003` | La génération ne doit placer aucune séance un jour férié ou pendant les vacances, et la base ne connaissait que les dates des semestres | | | proposé |
| 2026-12-05 | Thomas | groupe 3 | schéma | Nouvelle table `teaching_assignments` (`teacher_id`, `subject_id`, `session_type_id`, `group_id`, `planned_hours` > 0, `room_type` facultatif), un seul enseignant par (matière, type de séance, groupe), migration `0004` | Entrée principale de la génération : sans elle, la base ne dit pas qui enseigne quoi à quel groupe | | | proposé |

## Écarts connus à arbitrer

Écarts entre le schéma (`backend/models/`) et le plan du groupe 3, à passer en ligne `proposé` ci-dessus quand on les traite :
- `calendar_syncs` : le plan prévoit `external_calendar_id` et `sync_token`.
- `semesters` : le plan n'a pas de dates.
- `audit_logs` : absent du plan.
