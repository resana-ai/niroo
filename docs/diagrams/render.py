from pathlib import Path

from diagrams import Cluster, Diagram, Edge
from diagrams.generic.storage import Storage
from diagrams.k8s.compute import Cronjob, Deployment, Job
from diagrams.k8s.network import NetworkPolicy, Service
from diagrams.onprem.client import Users
from diagrams.onprem.database import PostgreSQL
from diagrams.onprem.inmemory import Redis
from diagrams.onprem.monitoring import Grafana, Prometheus
from diagrams.onprem.network import Caddy, Envoy, Internet
from diagrams.onprem.queue import Kafka
from diagrams.onprem.security import Vault
from diagrams.programming.framework import FastAPI, Nextjs
from diagrams.saas.chat import Telegram

MEDIA = Path(__file__).resolve().parents[1] / "media"
GRAPH = {
    "fontname": "Helvetica",
    "fontsize": "22",
    "bgcolor": "white",
    "pad": "0.6",
    "nodesep": "0.7",
    "ranksep": "1.0",
    "splines": "ortho",
    "concentrate": "false",
}
NODE = {"fontname": "Helvetica", "fontsize": "13"}
EDGE = {"fontname": "Helvetica", "fontsize": "11", "color": "#5B6275"}
CLUSTER = {"fontname": "Helvetica", "fontsize": "15", "bgcolor": "#F6F4EF", "pencolor": "#D6D2C8"}


def architecture() -> None:
    with Diagram(
        "Niroo — an AI recruiter for small businesses",
        filename=str(MEDIA / "architecture"),
        outformat="png",
        show=False,
        direction="LR",
        graph_attr=GRAPH,
        node_attr=NODE,
        edge_attr=EDGE,
    ):
        owners = Users("Business owners")
        candidates = Users("Candidates")
        messengers = Telegram("Telegram · Bale")
        gateway = Caddy("Gateway\n/ /api /identity /chat")

        with Cluster("Niroo services", graph_attr=CLUSTER):
            web = Nextjs("niroo-web\nNext.js 16")
            identity = FastAPI("niroo-identity\nOIDC · phone sign-in")
            api = FastAPI("niroo-api\nhires · candidates · MCP")
            chat = FastAPI("niroo-chat\nbots · web chat · voice")
            agent = FastAPI("niroo-agent\nowner agent · screener")
            sourcing = FastAPI("niroo-sourcing\npublishing · CVs · posters")

        with Cluster("Data", graph_attr=CLUSTER):
            postgres = PostgreSQL("PostgreSQL\nrow-level security")
            valkey = Redis("Valkey\nsessions · streams")
            kafka = Kafka("Kafka\nniroo.* events")
            files = Storage("S3\nCVs · posters")

        with Cluster("Outside services", graph_attr=CLUSTER):
            models = Internet("OpenRouter\nfree models")
            sms = Internet("Kavenegar SMS")
            payments = Internet("Zarinpal")
            speech = Internet("Whisper ASR")

        owners >> gateway
        candidates >> gateway
        owners >> messengers
        candidates >> messengers
        messengers >> chat
        gateway >> [web, api, identity, chat]
        web >> api
        chat >> agent
        agent >> api
        api >> Edge(style="dashed") >> sourcing
        api >> postgres
        identity >> postgres
        [api, agent, sourcing] >> kafka
        [chat, agent, api] >> valkey
        sourcing >> files
        [api, agent, sourcing] >> Edge(style="dashed") >> models
        chat >> Edge(style="dashed") >> speech
        [identity, chat] >> Edge(style="dashed") >> sms
        api >> Edge(style="dashed") >> payments


def deployment() -> None:
    with Diagram(
        "Niroo on Kubernetes",
        filename=str(MEDIA / "deployment"),
        outformat="png",
        show=False,
        direction="TB",
        graph_attr={**GRAPH, "ranksep": "1.2"},
        node_attr=NODE,
        edge_attr=EDGE,
    ):
        internet = Internet("niroo.resana.ai")
        with Cluster("envoy-gateway-system", graph_attr=CLUSTER):
            gateway = Envoy("Gateway API · HTTPRoute")
        with Cluster(
            "niroo namespace · Pod Security restricted · default-deny", graph_attr=CLUSTER
        ):
            services = Service("Services")
            policies = NetworkPolicy("NetworkPolicies")
            with Cluster("Deployments · HPA · PDB", graph_attr={**CLUSTER, "bgcolor": "#FFFFFF"}):
                web = Deployment("web")
                api = Deployment("api")
                identity = Deployment("identity")
                chat = Deployment("chat")
                agent = Deployment("agent")
                sourcing = Deployment("sourcing")
            migrations = Job("migrations")
            jobs = Cronjob("CronJobs")
            database = PostgreSQL("CloudNativePG\n3 instances + pooler")
        with Cluster("platform", graph_attr=CLUSTER):
            kafka = Kafka("Kafka")
            valkey = Redis("Valkey")
            files = Storage("S3")
            vault = Vault("Vault")
            prometheus = Prometheus("Prometheus")
            grafana = Grafana("Grafana")

        internet >> gateway >> services
        services >> [web, api, identity, chat]
        policies - Edge(style="dotted") - services
        chat >> agent >> api
        api >> sourcing
        [api, identity, migrations, jobs] >> database
        [agent, sourcing] >> Edge(style="dashed") >> kafka
        chat >> Edge(style="dashed") >> valkey
        sourcing >> Edge(style="dashed") >> files
        vault >> Edge(style="dashed") >> services
        prometheus >> Edge(style="dashed") >> services
        grafana >> prometheus


if __name__ == "__main__":
    MEDIA.mkdir(parents=True, exist_ok=True)
    architecture()
    deployment()
