import requests
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import os
from .models import UserRegistration, RiskResponse
from .graph_manager import GraphManager
from .clustering import compute_cluster_risk
from .proxy_manager import ProxyManager

app = FastAPI(title="Identity Resolution Engine")

# Initialize managers
graph = GraphManager()
proxy_mgr = ProxyManager()

# Serve static files (the frontend HTML)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def root():
    with open("app/static/index.html", "r") as f:
        return f.read()

@app.post("/register")
async def register_user(reg: UserRegistration):
    """
    Register a new user with their fingerprints and weak identifiers.
    Returns an alert if an existing user shares the same fingerprint.
    """
    alert = None

    # Real‑time check: does any fingerprint already belong to another user?
    for fp in reg.fingerprints:
        existing_users = graph.find_users_by_fingerprint(fp.hash, fp.type)
        if existing_users:
            alert = f"⚠️ Potential multi-account: user '{reg.user_id}' shares fingerprint '{fp.type}:{fp.hash}' with existing user(s): {existing_users}"
            break  # first match is enough for alert

    # Add user to graph
    graph.add_user(reg)

    # Add fingerprints and edges
    for fp in reg.fingerprints:
        fp_node = graph.add_fingerprint(fp)
        graph.add_edge(reg.user_id, fp_node, "USED_DEVICE", weight=1.0)

    # Add weak identifiers and edges with appropriate weights
    for ident in reg.identifiers:
        ident_node = graph.add_identifier(ident.value, ident.type)
        weight = 0.6 if ident.type == "ip_subnet" else 0.3
        graph.add_edge(reg.user_id, ident_node, "SHARED_IDENTIFIER", weight=weight)

    return {"status": "ok", "alert": alert}

@app.get("/identity-risk/{user_id}", response_model=RiskResponse)
async def identity_risk(user_id: str):
    """
    Get risk information for a user: cluster ID, size, banned count, risk score.
    """
    if user_id not in graph.graph:
        raise HTTPException(404, "User not found")

    cluster_users = graph.get_connected_users(user_id)

    if len(cluster_users) <= 1:
        # No cluster – just this user
        banned = graph.graph.nodes[user_id].get("banned", False)
        return RiskResponse(
            user_id=user_id,
            cluster_id=None,
            cluster_size=1,
            banned_users_in_cluster=1 if banned else 0,
            risk_score=0.0
        )

    risk_info = compute_cluster_risk(graph, cluster_users)
    return RiskResponse(
        user_id=user_id,
        cluster_id=risk_info["cluster_id"],
        cluster_size=risk_info["cluster_size"],
        banned_users_in_cluster=risk_info["banned_users_in_cluster"],
        risk_score=risk_info["risk_score"]
    )

@app.get("/clusters")
async def list_clusters(min_risk: float = 0.7):
    """
    List all clusters with risk score above threshold.
    Useful for fraud dashboard.
    """
    clusters = graph.get_all_clusters()
    result = []
    for cl in clusters:
        risk_info = compute_cluster_risk(graph, cl)
        if risk_info["risk_score"] >= min_risk:
            result.append(risk_info)
    return result

# Optional: example endpoint that uses a proxy to check IP reputation
@app.get("/check-ip/{ip}")
async def check_ip_reputation(ip: str):
    """
    Example of using a proxy from proxies.txt to call an external API.
    """
    proxy = proxy_mgr.get_random_proxy()
    if not proxy:
        return {"error": "No proxy available"}
    try:
        # Example: using ipinfo.io (free tier)
        response = requests.get(f"https://ipinfo.io/{ip}/json", proxies=proxy, timeout=5)
        return response.json()
    except Exception as e:
        return {"error": str(e)}