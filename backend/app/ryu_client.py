"""Cliente HTTP asíncrono con failover multi-controlador hacia Ryu."""

from typing import Any, Dict, List, Optional

import httpx


class ControllerUnavailableError(Exception):
    """Se lanza cuando no es posible conectar o recibir respuesta del controlador."""


class ControllerResponseError(Exception):
    """Se lanza cuando el controlador responde con un código HTTP o formato inválido."""


class RyuClient:
    """Adaptador de comunicación hacia Ryu (ofctl_rest, rest_topology y failover)."""

    def __init__(
        self,
        base_url: str,
        timeout: float = 3.0,
        urls: Optional[List[str]] = None,
    ) -> None:
        self.urls = [u.rstrip("/") for u in (urls or [base_url]) if u]
        self.base_url = self.urls[0]
        self.timeout = timeout

    async def _promote_if_possible(self, client: httpx.AsyncClient, url: str) -> None:
        try:
            await client.post(f"{url}/netcontrol/role", json={"role": "master"})
        except httpx.RequestError:
            pass

    async def _request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> httpx.Response:
        last_exc: Optional[Exception] = None
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for idx, candidate in enumerate(self.urls):
                url = f"{candidate}{path}"
                try:
                    if method == "GET":
                        response = await client.get(url)
                    else:
                        response = await client.post(url, json=payload)
                    if idx > 0:
                        self.base_url = candidate
                        await self._promote_if_possible(client, candidate)
                    return response
                except httpx.RequestError as exc:
                    last_exc = exc
                    continue

        raise ControllerUnavailableError(
            f"No se pudo conectar con ningún controlador SDN ({', '.join(self.urls)}): {last_exc}"
        ) from last_exc

    async def _get(self, path: str) -> Any:
        response = await self._request("GET", path)
        if response.status_code >= 400:
            raise ControllerResponseError(
                f"El controlador respondió con HTTP {response.status_code} en {path}"
            )
        try:
            return response.json()
        except ValueError as exc:
            raise ControllerResponseError(
                f"Respuesta JSON inválida del controlador en {path}"
            ) from exc

    async def _post(self, path: str, payload: Dict[str, Any]) -> Any:
        response = await self._request("POST", path, payload=payload)
        if response.status_code >= 400:
            raise ControllerResponseError(
                f"El controlador respondió con HTTP {response.status_code} en {path}: {response.text}"
            )
        return response.text

    async def get_switches(self) -> List[int]:
        data = await self._get("/stats/switches")
        return list(data) if isinstance(data, list) else []

    async def get_flows(self, dpid: int) -> List[Dict[str, Any]]:
        data = await self._get(f"/stats/flow/{dpid}")
        if isinstance(data, dict):
            return list(data.get(str(dpid), []))
        return []

    async def get_ports(self, dpid: int) -> List[Dict[str, Any]]:
        data = await self._get(f"/stats/port/{dpid}")
        if isinstance(data, dict):
            return list(data.get(str(dpid), []))
        return []

    async def get_topology_switches(self) -> List[Dict[str, Any]]:
        data = await self._get("/v1.0/topology/switches")
        return list(data) if isinstance(data, list) else []

    async def get_topology_links(self) -> List[Dict[str, Any]]:
        data = await self._get("/v1.0/topology/links")
        return list(data) if isinstance(data, list) else []

    async def get_topology_hosts(self) -> List[Dict[str, Any]]:
        try:
            data = await self._get("/v1.0/topology/hosts")
            return list(data) if isinstance(data, list) else []
        except ControllerResponseError:
            return []

    async def add_flow_entry(self, payload: Dict[str, Any]) -> None:
        await self._post("/stats/flowentry/add", payload)

    async def delete_flow_entries(self, payload: Dict[str, Any]) -> None:
        await self._post("/stats/flowentry/delete", payload)

    async def get_controller_stats(self) -> Dict[str, Any]:
        try:
            data = await self._get("/netcontrol/stats")
            return dict(data) if isinstance(data, dict) else {}
        except ControllerResponseError:
            return {}

    async def get_cluster_status(self) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for candidate in self.urls:
                entry: Dict[str, Any] = {
                    "url": candidate,
                    "status": "disconnected",
                    "role": "unknown",
                    "switches": [],
                }
                try:
                    sw_res = await client.get(f"{candidate}/stats/switches")
                    if sw_res.status_code == 200:
                        entry["status"] = "connected"
                        entry["switches"] = sw_res.json()
                    st_res = await client.get(f"{candidate}/netcontrol/stats")
                    if st_res.status_code == 200:
                        st_data = st_res.json()
                        roles = st_data.get("negotiated_roles", {})
                        entry["role"] = (
                            next(iter(roles.values()), st_data.get("configured_role", "unknown"))
                            if isinstance(roles, dict)
                            else st_data.get("configured_role", "unknown")
                        )
                except httpx.RequestError:
                    pass
                results.append(entry)
        return results
