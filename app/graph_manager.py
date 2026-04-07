import json
import networkx as nx
from typing import Set, Dict, List, Optional
from .models import UserRegistration, Fingerprint, Identifier

class GraphManager:
    def __init__(self, storage_path: str = "app/data/graph.json"):
        self.storage_path = storage_path
        self.graph = nx.Graph()
        self._load()

    def _load(self):
        """Load graph from JSON file if exists."""
        try:
            with open(self.storage_path, "r") as f:
                data = json.load(f)
            self.graph = nx.node_link_graph(data)
        except (FileNotFoundError, json.JSONDecodeError):
            self.graph = nx.Graph()

    def _save(self):
        """Save graph to JSON file."""
        data = nx.node_link_data(self.graph)
        with open(self.storage_path, "w") as f:
            json.dump(data, f, indent=2)

    def add_user(self, user: UserRegistration):
        """Add user node."""
        self.graph.add_node(
            user.user_id,
            type="user",
            name=user.name,
            banned=user.banned
        )
        self._save()

    def add_fingerprint(self, fp: Fingerprint) -> str:
        """Add fingerprint node and return its ID."""
        node_id = f"fp_{fp.type}_{fp.hash}"
        self.graph.add_node(
            node_id,
            type="fingerprint",
            fp_type=fp.type,
            hash=fp.hash
        )
        self._save()
        return node_id

    def add_identifier(self, id_val: str, id_type: str) -> str:
        """Add identifier node (IP subnet, phone prefix, etc.) and return its ID."""
        node_id = f"{id_type}_{id_val}"
        self.graph.add_node(
            node_id,
            type="identifier",
            id_type=id_type,
            value=id_val
        )
        self._save()
        return node_id

    def add_edge(self, user_id: str, target_node: str, edge_type: str, weight: float = 1.0):
        """Add edge between user and fingerprint/identifier."""
        self.graph.add_edge(user_id, target_node, type=edge_type, weight=weight)
        self._save()

    def get_connected_users(self, user_id: str) -> Set[str]:
        """Return all user IDs in the same connected component."""
        if user_id not in self.graph:
            return set()
        # Find the component containing user_id
        for comp in nx.connected_components(self.graph):
            if user_id in comp:
                return {n for n in comp if self.graph.nodes[n].get("type") == "user"}
        return set()

    def get_all_clusters(self) -> List[Set[str]]:
        """Return list of user clusters (connected components with >1 user)."""
        clusters = []
        for comp in nx.connected_components(self.graph):
            users = {n for n in comp if self.graph.nodes[n].get("type") == "user"}
            if len(users) > 1:
                clusters.append(users)
        return clusters

    def find_users_by_fingerprint(self, fp_hash: str, fp_type: str) -> List[str]:
        """Real‑time check: find users that share a given fingerprint."""
        fp_node = f"fp_{fp_type}_{fp_hash}"
        if fp_node not in self.graph:
            return []
        users = []
        for neighbor in self.graph.neighbors(fp_node):
            if self.graph.nodes[neighbor].get("type") == "user":
                users.append(neighbor)
        return users