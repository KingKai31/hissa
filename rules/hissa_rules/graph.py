from .models import FamilyCase, Gender, Person


class Graph:
    def __init__(self, people, parents, children, spouses):
        self.people = people
        self.parents = parents
        self.children = children
        self.spouses = spouses


def build_graph(case: FamilyCase) -> Graph:
    d = case.deceased
    owner = Person(id=d.id, gender=d.gender, alive=False, death_date=d.death_date, parent_ids=d.parent_ids,
                   child_ids=d.child_ids, spouse_ids=d.spouse_ids, personal_law=d.personal_law)
    people: dict[str, Person] = {}
    for p in [owner, *case.persons]:
        if p.id in people:
            raise ValueError(f"duplicate person id {p.id}")
        people[p.id] = p
    parents = {i: set() for i in people}
    children = {i: set() for i in people}
    spouses = {i: set() for i in people}

    def need(i, ref):
        if ref not in people:
            raise ValueError(f"{i} references unknown person {ref}")
        if ref == i:
            raise ValueError(f"{i} references itself")

    for p in people.values():
        for x in p.parent_ids:
            need(p.id, x)
            parents[p.id].add(x)
            children[x].add(p.id)
        for x in p.child_ids:
            need(p.id, x)
            children[p.id].add(x)
            parents[x].add(p.id)
        for x in p.spouse_ids:
            need(p.id, x)
            spouses[p.id].add(x)
            spouses[x].add(p.id)
    for i, ps in parents.items():
        gs = [people[x].gender for x in ps]
        if len(ps) > 2 or gs.count(Gender.M) > 1 or gs.count(Gender.F) > 1:
            raise ValueError(f"{i}: at most one father and one mother")
    for i, ss in spouses.items():
        for s in ss:
            if people[s].gender == people[i].gender:
                raise ValueError(f"{i}/{s}: spouses must be of opposite gender")
            if s in parents[i] or s in children[i]:
                raise ValueError(f"{i}/{s}: spouse cannot also be parent/child")
    state: dict[str, int] = {}

    def visit(n):  # cycle check over parent->child edges
        state[n] = 1
        for c in children[n]:
            if state.get(c) == 1:
                raise ValueError("cycle in parent/child edges")
            if c not in state:
                visit(c)
        state[n] = 2

    for n in sorted(people):
        if n not in state:
            visit(n)
    return Graph(people, {k: frozenset(v) for k, v in parents.items()},
                 {k: frozenset(v) for k, v in children.items()}, {k: frozenset(v) for k, v in spouses.items()})
