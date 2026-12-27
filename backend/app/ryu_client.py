"""Cliente HTTP asíncrono para comunicarse con la API REST de Ryu."""

from typing import Any, Dict, List

import httpx


class ControllerUnavailableError(Exception):
    """Se lanza cuando no es posible conectar o recibir respuesta del controlador."""


class ControllerResponseError(Exception):
    """Se lanza cuando el controlador responde con un código HTTP o formato inválido."""


class RyuClient:
    """Adaptador de comunicación hacia Ryu (ofctl_rest y rest_topology)."""

    def __init__(self, base_url: str, timeout: float = 3.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def _get(self, path: str) -> Any:
        url = f"{self.base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url)
        except httpx.RequestError as exc:
            raise ControllerUnavailableError(
                f"No se pudo conectar con el controlador SDN en {self.base_url}: {exc}"
            ) from exc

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
        url = f"{self.base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload)
        except httpx.RequestError as exc:
            raise ControllerUnavailableError(
                f"No se pudo conectar con el controlador SDN en {self.base_url}: {exc}"
            ) from exc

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
