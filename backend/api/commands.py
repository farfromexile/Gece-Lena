"""Komut uçları: launch, terminal, light, spotify, blog, adb."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from backend.models.schemas import (
    AdbCommandRequest,
    BlogCommandRequest,
    LaunchCommandRequest,
    LightCommandRequest,
    SpotifyCommandRequest,
    TerminalCommandRequest,
)
from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["commands"])


@router.post("/launch")
async def launch_app_endpoint(
    payload: LaunchCommandRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    return await state.router.execute_launch(
        app_name=payload.app_name,
        query=payload.query,
        dry_run=payload.dry_run,
        source="api",
    )


@router.post("/terminal")
async def terminal_endpoint(
    payload: TerminalCommandRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    return await state.router.execute_terminal(
        command=payload.command,
        timeout=payload.timeout,
        dry_run=payload.dry_run,
        source="api",
    )


@router.post("/light")
async def light_endpoint(
    payload: LightCommandRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    return await state.router.execute_light(
        action=payload.action,
        on=payload.on,
        level=payload.level,
        r=payload.r,
        g=payload.g,
        b=payload.b,
        source="api",
    )


@router.post("/spotify")
async def spotify_endpoint(
    payload: SpotifyCommandRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    return await state.router.execute_spotify(
        action=payload.action,
        query=payload.query,
        volume=payload.volume,
        source="api",
    )


@router.post("/blog")
async def blog_endpoint(
    payload: BlogCommandRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    return await state.router.execute_blog(
        action=payload.action,
        repo_path=payload.repo_path,
        title=payload.title,
        body=payload.body,
        category=payload.category,
        publish=payload.publish,
        source="api",
    )


@router.post("/adb")
async def adb_endpoint(
    payload: AdbCommandRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    return await state.router.execute_adb(
        action=payload.action,
        package=payload.package,
        text=payload.text,
        serial=payload.serial,
        source="api",
    )
