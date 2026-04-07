import random
from typing import Optional, Dict

class ProxyManager:
    def __init__(self, proxy_file: str = "proxies.txt"):
        self.proxies = self._load_proxies(proxy_file)

    def _load_proxies(self, filepath: str) -> list:
        proxies = []
        try:
            with open(filepath, "r") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    # Check if already in http:// format
                    if line.startswith("http://") or line.startswith("https://"):
                        proxies.append({"http": line, "https": line})
                    else:
                        # Assume format: ip:port:username:password or ip:port
                        parts = line.split(":")
                        if len(parts) == 4:
                            ip, port, user, pwd = parts
                            proxy_url = f"http://{user}:{pwd}@{ip}:{port}"
                            proxies.append({"http": proxy_url, "https": proxy_url})
                        elif len(parts) == 2:
                            proxy_url = f"http://{ip}:{port}"
                            proxies.append({"http": proxy_url, "https": proxy_url})
                        else:
                            print(f"Skipping invalid proxy line: {line}")
        except FileNotFoundError:
            print("No proxies.txt found – running without proxies")
        return proxies

    def get_random_proxy(self) -> Optional[Dict[str, str]]:
        if not self.proxies:
            return None
        return random.choice(self.proxies)