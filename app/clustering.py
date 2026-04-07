from typing import Set, Dict
from .graph_manager import GraphManager

def compute_cluster_risk(graph_manager: GraphManager, user_ids: Set[str]) -> Dict:
    """
    Compute risk score for a cluster of users.
    Returns dict with cluster_id, cluster_size, banned_count, risk_score.
    """
    banned_count = 0
    total_weight = 0.0
    edge_count = 0

    # Count banned users
    for uid in user_ids:
        if graph_manager.graph.nodes[uid].get("banned", False):
            banned_count += 1

    # Sum edge weights from all users in the cluster
    for uid in user_ids:
        for neighbor in graph_manager.graph.neighbors(uid):
            edge_data = graph_manager.graph.get_edge_data(uid, neighbor)
            if edge_data:
                total_weight += edge_data.get("weight", 1.0)
                edge_count += 1

    avg_weight = total_weight / max(edge_count, 1)
    # Risk score: weighted combination of banned proportion and average link strength
    banned_ratio = banned_count / max(len(user_ids), 1)
    risk_score = min(1.0, banned_ratio * 0.7 + avg_weight * 0.3)

    # Create a stable cluster ID from the set of user IDs
    cluster_id = abs(hash(frozenset(user_ids))) % 1000000

    return {
        "cluster_id": str(cluster_id),
        "cluster_size": len(user_ids),
        "banned_users_in_cluster": banned_count,
        "risk_score": round(risk_score, 2)
    }