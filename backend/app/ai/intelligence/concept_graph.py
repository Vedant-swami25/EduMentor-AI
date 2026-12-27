"""Curriculum-backed Concept Graph Engine (CBSE, ICSE, State Board).

Reads directly from existing ``concepts``, ``topics``, ``chapters``, ``subjects``,
``concept_prerequisites``, and ``concept_relationships`` tables — zero duplication.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chapter, Concept, ConceptPrerequisite, Subject, Topic
from app.db.models.phase5 import ConceptRelationship


@dataclass
class ConceptNode:
    id: UUID
    code: str
    name: str
    description: str
    subject_code: str
    subject_name: str
    chapter_name: str
    topic_name: str
    order_idx: int
    difficulty: str = "medium"
    estimated_minutes: int = 20
    prerequisites: list[UUID] = field(default_factory=list)
    dependents: list[UUID] = field(default_factory=list)
    related: list[UUID] = field(default_factory=list)

    def to_dict(self, id_to_name: dict[UUID, str]) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "subject_code": self.subject_code,
            "subject_name": self.subject_name,
            "chapter_name": self.chapter_name,
            "topic_name": self.topic_name,
            "difficulty": self.difficulty,
            "estimated_minutes": self.estimated_minutes,
            "prerequisites": [
                {"id": str(pid), "name": id_to_name.get(pid, str(pid))}
                for pid in self.prerequisites
            ],
            "dependents": [
                {"id": str(did), "name": id_to_name.get(did, str(did))}
                for did in self.dependents
            ],
            "related": [
                {"id": str(rid), "name": id_to_name.get(rid, str(rid))}
                for rid in self.related
            ],
        }


class ConceptGraphService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def load_graph(
        self, subject_codes: list[str] | None = None
    ) -> dict[UUID, ConceptNode]:
        stmt = (
            select(Concept, Topic, Chapter, Subject)
            .join(Topic, Topic.id == Concept.topic_id)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .join(Subject, Subject.code == Chapter.subject_code)
        )
        if subject_codes:
            stmt = stmt.where(Subject.code.in_(subject_codes))
        stmt = stmt.order_by(Subject.code, Chapter.order_idx, Topic.order_idx, Concept.order_idx)

        rows = (await self.session.execute(stmt)).all()
        nodes: dict[UUID, ConceptNode] = {}
        for c, t, ch, subj in rows:
            nodes[c.id] = ConceptNode(
                id=c.id,
                code=c.code,
                name=c.name,
                description=c.description or "",
                subject_code=subj.code,
                subject_name=subj.name,
                chapter_name=ch.name,
                topic_name=t.name,
                order_idx=c.order_idx,
            )

        if not nodes:
            return nodes

        node_ids = set(nodes.keys())
        prereq_rows = (
            await self.session.execute(select(ConceptPrerequisite))
        ).scalars().all()
        for pr in prereq_rows:
            if pr.concept_id in node_ids and pr.prerequisite_concept_id in node_ids:
                if pr.prerequisite_concept_id not in nodes[pr.concept_id].prerequisites:
                    nodes[pr.concept_id].prerequisites.append(pr.prerequisite_concept_id)
                if pr.concept_id not in nodes[pr.prerequisite_concept_id].dependents:
                    nodes[pr.prerequisite_concept_id].dependents.append(pr.concept_id)

        rel_rows = (
            await self.session.execute(select(ConceptRelationship))
        ).scalars().all()
        for rel in rel_rows:
            if rel.source_concept_id in node_ids and rel.target_concept_id in node_ids:
                if rel.relation_type == "prerequisite":
                    if rel.source_concept_id not in nodes[rel.target_concept_id].prerequisites:
                        nodes[rel.target_concept_id].prerequisites.append(rel.source_concept_id)
                    if rel.target_concept_id not in nodes[rel.source_concept_id].dependents:
                        nodes[rel.source_concept_id].dependents.append(rel.target_concept_id)
                else:
                    if rel.target_concept_id not in nodes[rel.source_concept_id].related:
                        nodes[rel.source_concept_id].related.append(rel.target_concept_id)
                    if rel.source_concept_id not in nodes[rel.target_concept_id].related:
                        nodes[rel.target_concept_id].related.append(rel.source_concept_id)

        return nodes

    @staticmethod
    def get_all_prerequisites(
        nodes: dict[UUID, ConceptNode], concept_id: UUID
    ) -> list[UUID]:
        """BFS upstream traversal (cycle-safe) returning transitive prerequisites."""
        if concept_id not in nodes:
            return []
        visited: set[UUID] = set()
        queue = deque(nodes[concept_id].prerequisites)
        order: list[UUID] = []
        while queue:
            cur = queue.popleft()
            if cur in visited or cur == concept_id or cur not in nodes:
                continue
            visited.add(cur)
            order.append(cur)
            for up in nodes[cur].prerequisites:
                if up not in visited:
                    queue.append(up)
        return order

    @staticmethod
    def topological_order(nodes: dict[UUID, ConceptNode]) -> list[UUID]:
        """Kahn's algorithm ordering prerequisites before dependent concepts (cycle-safe)."""
        in_degree: dict[UUID, int] = {cid: 0 for cid in nodes}
        adj: dict[UUID, list[UUID]] = defaultdict(list)
        for cid, node in nodes.items():
            for pid in node.prerequisites:
                if pid in nodes:
                    adj[pid].append(cid)
                    in_degree[cid] += 1

        q = deque(
            sorted(
                [cid for cid, deg in in_degree.items() if deg == 0],
                key=lambda i: (nodes[i].subject_code, nodes[i].order_idx, nodes[i].name),
            )
        )
        result: list[UUID] = []
        while q:
            cur = q.popleft()
            result.append(cur)
            for nxt in adj[cur]:
                in_degree[nxt] -= 1
                if in_degree[nxt] == 0:
                    q.append(nxt)

        # Append any remaining nodes in case of legacy cycles
        for cid in nodes:
            if cid not in result:
                result.append(cid)
        return result

    async def serialize_graph(
        self, subject_codes: list[str] | None = None
    ) -> dict[str, Any]:
        nodes = await self.load_graph(subject_codes)
        id_to_name = {cid: n.name for cid, n in nodes.items()}
        edges: list[dict[str, str]] = []
        for cid, n in nodes.items():
            for pid in n.prerequisites:
                edges.append(
                    {
                        "source": str(pid),
                        "target": str(cid),
                        "type": "prerequisite",
                    }
                )
            for rid in n.related:
                if str(cid) < str(rid):
                    edges.append({"source": str(cid), "target": str(rid), "type": "related"})
        return {
            "nodes": [nodes[cid].to_dict(id_to_name) for cid in self.topological_order(nodes)],
            "edges": edges,
            "total_concepts": len(nodes),
            "total_edges": len(edges),
        }

    async def get_concept_detail(self, concept_id: UUID) -> dict[str, Any] | None:
        nodes = await self.load_graph()
        if concept_id not in nodes:
            return None
        id_to_name = {cid: n.name for cid, n in nodes.items()}
        detail = nodes[concept_id].to_dict(id_to_name)
        upstream = self.get_all_prerequisites(nodes, concept_id)
        detail["all_upstream_prerequisites"] = [
            {"id": str(u), "name": id_to_name.get(u, str(u))} for u in upstream
        ]
        return detail
