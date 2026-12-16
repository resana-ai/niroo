import uvicorn


def main() -> None:
    uvicorn.run(
        "niroo_agent.app:app", host="0.0.0.0", port=8003, proxy_headers=True, access_log=False
    )


if __name__ == "__main__":
    main()
