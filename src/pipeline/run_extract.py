# src/pipeline/run_extract.py
from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

from src.denue.client import DenueClient
from src.denue.schema import normalize_record
from src.utils.constants import STATE_CODES
from src.utils.io import read_yaml, write_json
from src.utils.paths import ProjectPaths
from src.utils.checkpoint import load_checkpoint, save_checkpoint, key as ck_key


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Extract DENUE establishments (by state, by term) and save raw JSON + parquet."
    )
    p.add_argument("--config", type=str, default="configs/config.yaml", help="Path to config.yaml")
    p.add_argument("--page-size", type=int, default=None, help="Override page size (reg_fin - reg_ini + 1)")
    p.add_argument("--max-pages", type=int, default=None, help="Optional safety cap on pages per (state, term)")
    p.add_argument("--dry-run", action="store_true", help="Do not write outputs; just print planned calls.")
    return p.parse_args()


def resolve_states(states_cfg: Any) -> List[str]:
    if isinstance(states_cfg, str) and states_cfg.lower() == "all":
        return STATE_CODES
    if isinstance(states_cfg, list):
        # normalize like "9" -> "09"
        return [str(s).zfill(2) for s in states_cfg]
    raise ValueError('config project.states must be "all" or a list like ["09","14"]')


def slugify_term(term: str) -> str:
    return (
        term.lower()
        .replace("á", "a")
        .replace("é", "e")
        .replace("í", "i")
        .replace("ó", "o")
        .replace("ú", "u")
        .replace("ñ", "n")
        .replace(" ", "_")
        .replace("/", "_")
    )


def extract_state_term(
    client: DenueClient,
    paths: ProjectPaths,
    entidad: str,
    term: str,
    estrato: int,
    page_size: int,
    max_pages: int | None,
    start_reg_ini: int,
    run_date: str,
    dry_run: bool,
    ckpt: Dict[str, int],
    ckpt_path: Path,
) -> Tuple[List[Dict[str, Any]], List[Path]]:

    all_norm: List[Dict[str, Any]] = []
    written_files: List[Path] = []

    reg_ini = int(start_reg_ini)
    page = 0

    while True:
        page += 1
        if max_pages is not None and page > max_pages:
            break

        reg_fin = reg_ini + page_size - 1

        if dry_run:
            print(f"[DRY] entidad={entidad} term='{term}' reg_ini={reg_ini} reg_fin={reg_fin} estrato={estrato}")
            break

        print(f"[INFO] Request entidad={entidad} term='{term}' reg_ini={reg_ini} reg_fin={reg_fin}", flush=True)

        try:
            raw = client.buscar_area_act_estr(
                entidad=entidad,
                nombre_establecimiento=term,
                reg_ini=reg_ini,
                reg_fin=reg_fin,
                estrato=estrato,
            )
        except Exception as e:
            err_path = paths.logs / "failed_requests.tsv"
            with err_path.open("a", encoding="utf-8") as f:
                f.write(f"{run_date}\t{entidad}\t{term}\t{reg_ini}\t{reg_fin}\t{repr(e)}\n")
            print(f"[WARN] Failed request entidad={entidad} term='{term}' {reg_ini}-{reg_fin}: {e}", flush=True)

            # Stop this (entidad, term) for now so we don't skip data.
            # Leave checkpoint as-is (reg_ini unchanged) so rerun will resume here.
            ckpt[ck_key(entidad, term)] = reg_ini
            save_checkpoint(ckpt_path, ckpt)
            print(f"[WARN] Pausing entidad={entidad} term='{term}' at reg_ini={reg_ini} due to repeated failures.", flush=True)
            time.sleep(5)
            break

        # End condition: empty page => done for this (state, term)
        if not raw:
            ckpt[ck_key(entidad, term)] = -1
            save_checkpoint(ckpt_path, ckpt)
            break

        # NEW: if we got fewer than page_size, this is the last page
        is_last_page = len(raw) < page_size  # NEW

        term_slug = slugify_term(term)
        out_path = paths.raw_denue / f"denue_{term_slug}_{entidad}_{reg_ini:06d}_{reg_fin:06d}_{run_date}.json"
        write_json(out_path, raw)
        written_files.append(out_path)

        # ✅ checkpoint AFTER a successful page write
        ckpt[ck_key(entidad, term)] = reg_fin + 1
        save_checkpoint(ckpt_path, ckpt)

        # attach metadata + normalize
        for rec in raw:
            if isinstance(rec, dict):
                rec["_meta_entidad"] = entidad
                rec["_meta_term"] = term
                rec["_meta_reg_ini"] = reg_ini
                rec["_meta_reg_fin"] = reg_fin
                rec["_meta_run_date"] = run_date

            norm = normalize_record(rec)
            norm["entidad"] = entidad
            norm["term"] = term
            norm["run_date"] = run_date
            all_norm.append(norm)

        # NEW: stop after writing the final (partial) page
        if is_last_page:
            # mark as DONE so future runs skip this pair entirely
            ckpt[ck_key(entidad, term)] = -1
            save_checkpoint(ckpt_path, ckpt)
            break

        reg_ini = reg_fin + 1

    return all_norm, written_files


def main() -> None:
    args = parse_args()
    root = Path(".").resolve()
    paths = ProjectPaths(root=root)

    cfg = read_yaml(Path(args.config))
    denue_cfg = cfg.get("denue", {})
    proj_cfg = cfg.get("project", {})

    token = denue_cfg["token"]
    base_url = denue_cfg.get("base_url", "https://www.inegi.org.mx/app/api/denue/v1/consulta")
    sleep_seconds = float(denue_cfg.get("sleep_seconds", 0.15))
    default_page_size = int(denue_cfg.get("page_size", 500))

    page_size = args.page_size if args.page_size is not None else default_page_size

    terms = proj_cfg.get("terms", [])
    if not terms:
        raise ValueError("config project.terms is empty")

    estrato = int(proj_cfg.get("estrato", 0))
    states = resolve_states(proj_cfg.get("states", "all"))

    run_date = datetime.now().strftime("%Y%m%d")

    # Ensure output dirs exist
    paths.raw_denue.mkdir(parents=True, exist_ok=True)
    paths.processed_denue.mkdir(parents=True, exist_ok=True)
    paths.logs.mkdir(parents=True, exist_ok=True)

    # Checkpoint
    ckpt_path = paths.logs / "extract_checkpoint.json"
    ckpt: Dict[str, int] = load_checkpoint(ckpt_path)

    client = DenueClient(token=token, base_url=base_url, sleep_seconds=sleep_seconds)

    all_norm: List[Dict[str, Any]] = []
    all_files: List[Path] = []

    for entidad in states:
        for term in terms:
            k = ck_key(entidad, term)
            start_reg = ckpt.get(k, 1)

            if start_reg == -1:
                print(f"[INFO] Skipping DONE entidad={entidad} term='{term}'", flush=True)
                continue
            print(f"[INFO] Starting entidad={entidad} term='{term}' from reg_ini={start_reg}", flush=True)

            norm, files = extract_state_term(
                client=client,
                paths=paths,
                entidad=entidad,
                term=term,
                estrato=estrato,
                page_size=page_size,
                max_pages=args.max_pages,
                start_reg_ini=start_reg,
                run_date=run_date,
                dry_run=args.dry_run,
                ckpt=ckpt,
                ckpt_path=ckpt_path,
            )
            print(f"[INFO] Finished entidad={entidad} term='{term}' pages_saved={len(files)} new_rows={len(norm)}", flush=True)

            all_norm.extend(norm)
            all_files.extend(files)

    if args.dry_run:
        print("[DRY] done.")
        return

    if not all_norm:
        print("No records returned. Check token/terms (or you resumed past the end).")
        return

    df = pd.DataFrame(all_norm)

    # Clean types (best-effort)
    for c in ["latitud", "longitud"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    # Deduplicate by establishment id if available
    if "id" in df.columns:
        df = df.sort_values(["id", "run_date"], na_position="last").drop_duplicates(subset=["id"], keep="last")

    out_parquet = paths.processed_denue / f"denue_terms_states_{run_date}.parquet"
    df.to_parquet(out_parquet, index=False)

    print(f"Saved {len(all_files)} raw JSON files to {paths.raw_denue}")
    print(f"Saved parquet with {len(df):,} rows to {out_parquet}")
    print(f"Checkpoint file: {ckpt_path}")


if __name__ == "__main__":
    main()