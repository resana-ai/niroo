import uvicorn


def main() -> None:
    uvicorn.run(
        "niroo_identity.app:app",
        host="0.0.0.0",
        port=8091,
        proxy_headers=True,
        forwarded_allow_ips="*",
        log_config=None,
        timeout_graceful_shutdown=10,
    )


if __name__ == "__main__":
    main()
