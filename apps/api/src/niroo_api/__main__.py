import uvicorn

from niroo_api.settings import get_settings


def main() -> None:
    uvicorn.run(
        "niroo_api.app:app",
        host="0.0.0.0",
        port=8000,
        # Caddy strips this prefix. Uvicorn restores it for mounted ASGI routes such as MCP.
        root_path=get_settings().root_path,
        proxy_headers=True,
        forwarded_allow_ips="*",
        log_config=None,
        access_log=False,
        timeout_graceful_shutdown=20,
    )


if __name__ == "__main__":
    main()
