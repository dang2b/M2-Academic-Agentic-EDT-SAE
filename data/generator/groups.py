"""PROMO, TD, TP and OPTION groups of each promotion, and the fictitious students who fill them."""
import math
import random
from dataclasses import dataclass, field

from generator.catalogue import Catalogue, Promo, Subject
from generator.names import person

TD_MAX = 35  # students per TD group
TP_MAX = 18  # students per TP group (computer rooms and labs seat 20)
STUDENT_DOMAIN = "etu.exemple.test"
STUDENT_ID_START = 100_000


@dataclass
class Group:
    id: int
    name: str
    group_type: str
    promo: Promo
    size: int
    parent: "Group | None" = None


@dataclass
class PromoGroups:
    promo: Group
    td: list[Group] = field(default_factory=list)
    tp: list[Group] = field(default_factory=list)
    # One OPTION group per alternative of a "1 among N" choice: its students follow it instead of the others.
    options: dict[int, Group] = field(default_factory=dict)  # subject id -> group
    choices: dict[str, list[Group]] = field(default_factory=dict)  # choice key -> its option groups

    def targets(self, subject: Subject, session_type: str) -> list[Group]:
        """Groups that each receive the full hours of a session type of a subject."""
        if subject.id in self.options:
            return [self.options[subject.id]]
        if session_type == "CM":
            return [self.promo]
        if session_type == "TD":
            return self.td or [self.promo]
        return self.tp or self.td or [self.promo]

    def all(self) -> list[Group]:
        return [self.promo, *self.td, *self.tp, *(g for gs in self.choices.values() for g in gs)]


def split(size: int, parts: int) -> list[int]:
    return [size // parts + (1 if i < size % parts else 0) for i in range(parts)]


class _Ids:
    def __init__(self) -> None:
        self.next = 1

    def take(self) -> int:
        self.next += 1
        return self.next - 1


def _td_groups(root: Group, ids: _Ids) -> list[Group]:
    if root.size <= TD_MAX:
        return []
    sizes = split(root.size, math.ceil(root.size / TD_MAX))
    return [Group(ids.take(), f"{root.name} - TD{i}", "TD", root.promo, s, root) for i, s in enumerate(sizes, start=1)]


def _tp_groups(root: Group, parents: list[Group], ids: _Ids) -> list[Group]:
    groups = []
    for parent in parents:
        if parent.size <= TP_MAX:
            continue
        prefix = f"{parent.name.rsplit(' - ', 1)[-1]}-" if parent is not root else ""
        for j, size in enumerate(split(parent.size, math.ceil(parent.size / TP_MAX)), start=1):
            groups.append(Group(ids.take(), f"{root.name} - {prefix}TP{j}", "TP", root.promo, size, parent))
    return groups


def _option_groups(pg: PromoGroups, subjects: list[Subject], ids: _Ids) -> None:
    by_choice: dict[str, list[Subject]] = {}
    for subject in subjects:
        if subject.choice:
            by_choice.setdefault(subject.choice, []).append(subject)
    root = pg.promo
    for c, (key, alternatives) in enumerate(by_choice.items(), start=1):
        sizes = split(root.size, len(alternatives))
        pg.choices[key] = []
        for i, (subject, size) in enumerate(zip(alternatives, sizes), start=1):
            group = Group(ids.take(), f"{root.name} - Option {c}.{i}", "OPTION", root.promo, max(size, 1), root)
            pg.options[subject.id] = group
            pg.choices[key].append(group)


def build_groups(catalogue: Catalogue) -> dict[int, PromoGroups]:
    by_promo: dict[int, list[Subject]] = {}
    for subject in catalogue.subjects:
        by_promo.setdefault(subject.promo.id, []).append(subject)
    ids, groups = _Ids(), {}
    for promo in catalogue.promos:
        subjects = by_promo[promo.id]
        root = Group(ids.take(), f"{promo.program.level} {promo.year} - {promo.program.name}"[:80], "PROMO", promo, promo.size)
        pg = PromoGroups(root)
        types = {t for s in subjects if not s.choice for t in s.hours}
        if "TD" in types:
            pg.td = _td_groups(root, ids)
        if "TP" in types:
            pg.tp = _tp_groups(root, pg.td or [root], ids)
        _option_groups(pg, subjects, ids)
        groups[promo.id] = pg
    return groups


def _leaves(pg: PromoGroups) -> list[tuple[Group, Group | None]]:
    """(TD-level group, TP group or None) pairs: each student sits in exactly one of them."""
    return [(td, tp) for td in pg.td or [pg.promo] for tp in [g for g in pg.tp if g.parent is td] or [None]]


def build_students(rng: random.Random, groups: dict[int, PromoGroups]) -> tuple[list[dict], list[dict]]:
    """Fictitious students: each joins its PROMO, one TD and one TP group when they exist, one option per choice."""
    users, memberships = [], []
    next_id = STUDENT_ID_START
    for pg in groups.values():
        rank = 0
        for td, tp in _leaves(pg):
            for _ in range((tp or td).size):
                users.append(person(rng, next_id, STUDENT_DOMAIN))
                own = {pg.promo.id, td.id, tp.id if tp else td.id}
                own |= {_option_for(options, rank).id for options in pg.choices.values()}
                memberships += [{"user_id": next_id, "group_id": g} for g in sorted(own)]
                next_id += 1
                rank += 1
    return users, memberships


def _option_for(options: list[Group], rank: int) -> Group:
    """The option of the student of this rank, filling the option groups in order."""
    bound = 0
    for group in options:
        bound += group.size
        if rank < bound:
            return group
    return options[-1]
