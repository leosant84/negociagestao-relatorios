"""Publicação do relatório HTML em URL web (GitHub Pages, URL própria ou servidor local)."""

from __future__ import annotations

import base64
import shutil
from dataclasses import dataclass
from pathlib import Path

import requests

from config import AppConfig


@dataclass(frozen=True)
class PublishResult:
    """Resultado da publicação do relatório HTML."""

    mode: str
    public_url: str
    dated_url: str
    details: str


def publish_report(
    config: AppConfig,
    dated_path: Path,
    latest_path: Path,
) -> PublishResult:
    """Publica o relatório HTML conforme REPORT_PUBLISH_MODE e retorna a URL pública."""
    mode = (config.report_publish_mode or "local").strip().lower()

    if mode == "github_pages":
        return _publish_github_pages(config, dated_path, latest_path)

    if mode == "custom_url":
        return _publish_custom_url(config, dated_path, latest_path)

    return _publish_local(config, dated_path, latest_path)


def _publish_local(
    config: AppConfig,
    dated_path: Path,
    latest_path: Path,
) -> PublishResult:
    base_url = (config.report_public_base_url or "http://localhost:8088").rstrip("/")
    rel_dated = dated_path.relative_to(config.output_dir).as_posix()
    return PublishResult(
        mode="local",
        public_url=f"{base_url}/",
        dated_url=f"{base_url}/{rel_dated}",
        details="Servido localmente pelo container Nginx (porta 8088) via relatorios/index.html.",
    )


def _publish_custom_url(
    config: AppConfig,
    dated_path: Path,
    latest_path: Path,
) -> PublishResult:
    base_url = config.report_public_base_url.rstrip("/")
    if not base_url:
        raise ValueError(
            "REPORT_PUBLIC_BASE_URL precisa estar preenchido no .env quando "
            "REPORT_PUBLISH_MODE=custom_url."
        )

    # Se o usuário configurar uma pasta destino montada/sincronizada (ex: pasta web do servidor)
    if config.report_publish_dir:
        target_dir = config.report_publish_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(latest_path, target_dir / "index.html")
        shutil.copyfile(latest_path, target_dir / latest_path.name)

        hist_dir = target_dir / "historico"
        hist_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(dated_path, hist_dir / dated_path.name)

        return PublishResult(
            mode="custom_url",
            public_url=f"{base_url}/",
            dated_url=f"{base_url}/historico/{dated_path.name}",
            details=f"Arquivos copiados para {target_dir} e vinculados a {base_url}.",
        )

    rel_dated = dated_path.relative_to(config.output_dir).as_posix()
    return PublishResult(
        mode="custom_url",
        public_url=f"{base_url}/{latest_path.name}",
        dated_url=f"{base_url}/{rel_dated}",
        details=f"URL montada a partir de REPORT_PUBLIC_BASE_URL={base_url}.",
    )


def _github_upsert_file(
    owner_repo: str,
    branch: str,
    token: str,
    repo_path: str,
    content_bytes: bytes,
    commit_message: str,
) -> None:
    """Cria ou atualiza um arquivo em um repositório GitHub via Contents API."""
    api_url = f"https://api.github.com/repos/{owner_repo}/contents/{repo_path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    existing_sha = None
    get_resp = requests.get(api_url, headers=headers, params={"ref": branch}, timeout=20)
    if get_resp.status_code == 200:
        existing_sha = get_resp.json().get("sha")
    elif get_resp.status_code != 404:
        raise RuntimeError(
            f"Erro ao consultar GitHub ({get_resp.status_code}): {get_resp.text[:300]}"
        )

    payload: dict[str, str] = {
        "message": commit_message,
        "content": base64.b64encode(content_bytes).decode("ascii"),
        "branch": branch,
    }
    if existing_sha:
        payload["sha"] = existing_sha

    put_resp = requests.put(api_url, headers=headers, json=payload, timeout=30)
    if put_resp.status_code not in (200, 201):
        raise RuntimeError(
            f"Erro ao publicar '{repo_path}' no GitHub ({put_resp.status_code}): "
            f"{put_resp.text[:300]}"
        )


def _publish_github_pages(
    config: AppConfig,
    dated_path: Path,
    latest_path: Path,
) -> PublishResult:
    """Publica index.html e historico/<arquivo>.html diretamente em um repo GitHub Pages."""
    repo = config.github_pages_repo.strip()
    token = config.github_token.strip()
    branch = config.github_pages_branch.strip() or "main"

    if not repo or "/" not in repo:
        raise ValueError(
            "GITHUB_PAGES_REPO deve estar no formato 'usuario/repositorio' no arquivo .env."
        )
    if not token:
        raise ValueError(
            "GITHUB_TOKEN precisa estar preenchido no .env para publicar no GitHub Pages."
        )

    html_bytes = dated_path.read_bytes()
    commit_msg = f"Atualiza relatorio GA4 NegocIA Gestao ({dated_path.stem})"

    # 1. Atualiza index.html (sempre aponta para o relatório mais recente)
    _github_upsert_file(
        owner_repo=repo,
        branch=branch,
        token=token,
        repo_path="index.html",
        content_bytes=html_bytes,
        commit_message=commit_msg,
    )

    # 2. Salva cópia permanente em historico/<arquivo>.html
    dated_repo_path = f"historico/{dated_path.name}"
    _github_upsert_file(
        owner_repo=repo,
        branch=branch,
        token=token,
        repo_path=dated_repo_path,
        content_bytes=html_bytes,
        commit_message=commit_msg,
    )

    if config.report_public_base_url:
        base_url = config.report_public_base_url.rstrip("/")
    else:
        owner, repo_name = repo.split("/", 1)
        if repo_name.lower() == f"{owner.lower()}.github.io":
            base_url = f"https://{owner}.github.io"
        else:
            base_url = f"https://{owner}.github.io/{repo_name}"

    return PublishResult(
        mode="github_pages",
        public_url=f"{base_url}/",
        dated_url=f"{base_url}/{dated_repo_path}",
        details=f"Publicado em {repo} (branch {branch}) via GitHub Pages.",
    )
