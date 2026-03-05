# src/denue/client.py
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any, Dict, List

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type,
)


class DenueError(RuntimeError):
    pass


def _build_session() -> requests.Session:
    s = requests.Session()

    # IMPORTANT: disable urllib3 retries here; tenacity will handle retries
    adapter = HTTPAdapter(max_retries=Retry(total=0), pool_connections=20, pool_maxsize=20)
    s.mount("https://", adapter)
    s.mount("http://", adapter)

    s.headers.update(
        {
            "User-Agent": "bd-dev-simi-clinics/0.1 (contact: jmcarias; purpose: academic research)",
            "Accept": "application/json,text/plain,*/*",
            "Connection": "keep-alive",
        }
    )
    return s


@dataclass
class DenueClient:
    token: str
    base_url: str = "https://www.inegi.org.mx/app/api/denue/v1/consulta"
    sleep_seconds: float = 0.6          # be gentler by default
    jitter_seconds: float = 0.4         # random jitter
    timeout: int = 20

    def __post_init__(self) -> None:
        self.session = _build_session()

    def _sleep(self) -> None:
        # small random jitter prevents thundering herd patterns
        time.sleep(max(0.0, self.sleep_seconds + random.uniform(0, self.jitter_seconds)))

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=1, max=30),
        retry=retry_if_exception_type((requests.RequestException, DenueError)),
    )
    def get_json(self, url: str) -> Any:
        self._sleep()
        try:
            resp = self.session.get(url, timeout=(10, self.timeout))  # 10s connect, 20s read
        except requests.RequestException as e:
            # includes ProtocolError/BadStatusLine under the hood
            raise e

        if resp.status_code != 200:
            # sometimes DENUE returns HTML on error; keep it short
            raise DenueError(f"DENUE HTTP {resp.status_code}: {resp.text[:200]}")

        try:
            return resp.json()
        except Exception as e:
            raise DenueError(f"Failed to parse JSON (maybe HTML response). {e}. Snip={resp.text[:200]}")

    def buscar_area_act_estr(
        self,
        entidad: str,
        nombre_establecimiento: str,
        reg_ini: int,
        reg_fin: int,
        municipio: str = "0",
        localidad: str = "0",
        ageb: str = "0",
        manzana: str = "0",
        sector: str = "0",
        subsector: str = "0",
        rama: str = "0",
        clase: str = "0",
        id_establecimiento: str = "0",
        estrato: int = 0,
    ) -> List[Dict[str, Any]]:
        nombre = requests.utils.quote(nombre_establecimiento, safe="")
        url = (
            f"{self.base_url}/BuscarAreaActEstr/"
            f"{entidad}/{municipio}/{localidad}/{ageb}/{manzana}/"
            f"{sector}/{subsector}/{rama}/{clase}/"
            f"{nombre}/{reg_ini}/{reg_fin}/{id_establecimiento}/{estrato}/"
            f"{self.token}"
        )
        data = self.get_json(url)

        if data is None:
            return []
        if isinstance(data, dict) and "error" in data:
            raise DenueError(f"DENUE error: {data}")
        if isinstance(data, list):
            return data

        raise DenueError(f"Unexpected response type: {type(data)}")