# Identity Resolution & Device Fingerprinting for FanDuel

Detects multi‑accounting when a banned problem gambler uses a relative’s identity (different name, SSN, address but the same device, browser, IP subnet, or behavioural patterns).  
This engine builds a **graph of digital fingerprints and weak identifiers** to link seemingly unrelated accounts.

## How It Works

1. **Browser fingerprinting** – captures canvas hash, WebGL renderer, installed fonts, audio fingerprint.
2. **Graph storage** – users, fingerprints, and identifiers (IP /24 subnet, phone prefix, normalised address) are stored as nodes in a graph (NetworkX + JSON).
3. **Real‑time alert** – when a new account registers, the engine checks if any of its fingerprints already belong to another user. If yes → immediate fraud alert.
4. **Batch clustering** – every hour (or on demand) the engine runs connected components to find clusters of users linked indirectly (e.g., User A shares fingerprint X with User B, User B shares IP subnet with User C → all three are linked).
5. **Risk scoring** – each cluster gets a risk score based on number of banned users and strength of shared identifiers.

## Project Structure

```text
identity_resolution/
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI app, endpoints
│   ├── graph_manager.py # Graph storage (NetworkX + JSON)
│   ├── proxy_manager.py # Proxy rotator (supports ip:port:user:pass)
│   ├── models.py        # Pydantic schemas
│   ├── clustering.py    # Connected components, risk scoring
│   ├── static/
│   │   └── index.html   # Frontend with FingerprintJS
│   └── data/            # Persisted graph (created automatically)
│       └── graph.json
├── proxies.txt          # Your proxy list (one per line)
├── requirements.txt
├── .env                 # (optional) for future config
└── README.md
```

## Prerequisites

*   **Python 3.9+**
*   Modern web browser (for fingerprinting)
*   (Optional) proxies in format `ip:port:username:password` or `http://user:pass@host:port`

## Installation

1. **Clone or create the project folder**
   ```bash
   mkdir identity_resolution
   cd identity_resolution
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   # Activate on Windows:
   venv\Scripts\activate
   # On Mac/Linux:
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Create empty data folder and `graph.json`**
   ```bash
   mkdir app\data
   echo {} > app\data\graph.json
   # On Linux/Mac: mkdir -p app/data && echo {} > app/data/graph.json
   ```

5. **Add your proxies to `proxies.txt` (one per line)**
   Example:
   ```text
   31.58.9.4:6077:akctymmk:43bg3pqxzjq1
   http://user:pass@proxy.example.com:8080
   192.168.1.1:3128
   ```

## Running the Engine

1. **Start the FastAPI server:**
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
2. **Open your browser at** `http://localhost:8000`

## Usage Guide

### 1. Register a new user (frontend)
*   Fill in a User ID (e.g., `john_doe_123`) and Full Name.
*   Optionally provide an IP /24 subnet (e.g., `192.168.1.0/24`) or phone prefix (e.g., `+1212555`).
*   Check “Banned user?” if this account is already banned (for testing).
*   Click **Register**.

The frontend automatically captures:
*   Canvas fingerprint
*   WebGL fingerprint
*   Installed fonts (hash)
*   Audio fingerprint (if available)

### 2. Test multi‑account detection
*   Register `john_doe` as a banned user from your laptop.
*   Register `jane_smith` (relative) from the same laptop (do not check banned).
*   You will see an alert:
    > ⚠️ Potential multi-account: user 'jane_smith' shares fingerprint 'canvas:abc123...' with existing user(s): ['john_doe']

Check the risk for `jane_smith` using the “Check Risk” button or the API:  
`GET /identity-risk/jane_smith`

Response:
```json
{
  "user_id": "jane_smith",
  "cluster_id": "482910",
  "cluster_size": 2,
  "banned_users_in_cluster": 1,
  "risk_score": 0.85
}
```

### 3. Using the API directly

| Endpoint | Method | Description |
| :--- | :---: | :--- |
| `/register` | POST | Register a new user (expects JSON body, see schema below) |
| `/identity-risk/{user_id}` | GET | Get cluster risk for a specific user |
| `/clusters?min_risk=0.7` | GET | List all clusters with risk score ≥ threshold |
| `/check-ip/{ip}` | GET | Example of using a proxy from `proxies.txt` to check IP reputation |

`POST /register` JSON body example:
```json
{
  "user_id": "alice_wonder",
  "name": "Alice Wonder",
  "fingerprints": [
    {"type": "canvas", "hash": "abc123"},
    {"type": "webgl", "hash": "def456"}
  ],
  "identifiers": [
    {"type": "ip_subnet", "value": "192.168.1.0/24"},
    {"type": "phone_prefix", "value": "+1212555"}
  ],
  "banned": false
}
```

## Graph & Risk Scoring

*   **Nodes:** Users (`type: "user"`), Fingerprints (`type: "fingerprint"`), Identifiers (`type: "identifier"`).
*   **Edges:** `USED_DEVICE` (weight 1.0) connects a user to a fingerprint; `SHARED_IDENTIFIER` (weight 0.6 for IP subnet, 0.3 for phone prefix).
*   **Connected components = clusters of users linked through any shared nodes.**
*   **Risk score formula:**
    ```text
    risk = (banned_users / total_users) * 0.7 + (average_edge_weight) * 0.3
    # Clamped to [0, 1]
    ```

## Proxy Support

The `ProxyManager` (in `proxy_manager.py`) loads proxies from `proxies.txt` and can be used for any outbound request.

Example usage inside an endpoint:
```python
proxy = proxy_mgr.get_random_proxy()
response = requests.get("https://ipinfo.io/ip", proxies=proxy)
```

The endpoint `/check-ip/{ip}` demonstrates this – it rotates through your proxies and fetches IP geolocation data.

## Testing & Examples

### Test case 1 – Direct fingerprint match
| Step | Action |
| ---: | :--- |
| 1 | Register `user_a` (banned) from Chrome on Windows laptop. |
| 2 | Register `user_b` (clean) from same Chrome on same laptop. |
| 3 | Alert triggers instantly; risk score for `user_b > 0.8`. |

### Test case 2 – Indirect link via IP subnet
| Step | Action |
| ---: | :--- |
| 1 | Register `user_a` (banned) from IP 192.168.1.10 (subnet `192.168.1.0/24`). |
| 2 | Register `user_b` (clean) from IP 192.168.1.20 (same subnet) but different device. |
| 3 | Register `user_c` (clean) from a completely different IP but shares a phone prefix with `user_b`. |
| 4 | Batch clustering (hourly) links all three; risk score for `user_c` becomes medium. |

## Troubleshooting

| Problem | Solution |
| :--- | :--- |
| **ModuleNotFoundError** | Activate virtual environment and run `pip install -r requirements.txt` |
| **Graph not saving** | Ensure `app/data/` folder exists and is writable. |
| **FingerprintJS not loading** | Check internet connection (CDN is external). Or download the library locally. |
| **Proxy not working** | Test proxy with `curl -x http://user:pass@ip:port https://api.ipify.org` |
| **Banned checkbox disappears after registration** | It only applies to the current registration; you can manually edit `graph.json` to set `"banned": true` on any user node. |

## Customisation & Extensions

*   **Add more weak identifiers** – edit `models.py` and `static/index.html` (e.g., email domain, address normalisation).
*   **Behavioural similarity** – add a `BehaviouralProfile` class that compares betting patterns, then create edges when similarity > threshold.
*   **Real‑time streaming** – replace the in‑memory graph with Redis Graph or Neo4j (the code is structured to allow swapping `graph_manager.py`).
*   **Dashboard** – build a simple React/Vue frontend that calls `/clusters` and visualises the graph with `vis‑network`.

## Files Description

| File | Purpose |
| :--- | :--- |
| `main.py` | FastAPI routes, registration logic, risk endpoints |
| `graph_manager.py` | NetworkX graph with JSON persistence |
| `proxy_manager.py` | Loads proxies, supports `ip:port:user:pass` format |
| `models.py` | Pydantic schemas for request/response validation |
| `clustering.py` | Connected components and risk scoring |
| `index.html` | Frontend with FingerprintJS, sends data to backend |
| `proxies.txt` | Your proxy list (not committed to git) |
| `graph.json` | Persistent graph storage (auto‑created) |

## License

This project is for educational/demo purposes. For production use, add authentication, rate limiting, and consider a scalable graph database.
